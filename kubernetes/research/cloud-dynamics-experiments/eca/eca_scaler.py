"""ECA-Scaler: effective-capacity-aware scaler for gRPC microservices (docs/tugas-2/rancangan-eca-scaler.md).

Every DT seconds:
  1. demand    D_s = c_s * lambda, c_s = CPU per ingress request learned online (EWMA) while s is not saturated
  2. capacity  E_s = L_s * U_STAR / share_s, share_s = busiest pod CPU / service CPU
     pressure  P_s = D_s / E_s, forced to >= 1 after a restart or a pod leaving Ready; B = {s : P_s > THETA}
  3. action    for each b in B, the cheapest of {raise CPU limit, add server pods, add client pods} whose predicted
               busiest-pod share q90(k, n) keeps D_b * q90 <= L * U_STAR (balls-into-bins model of pinned gRPC
               connections, k client pods each holding one connection to one of n server pods)
  4. verify    10 s after new pods are Ready, if share_b > 1.5 * q50(k, n) the hottest pod is deleted so its
               clients reconnect (at most 3 times, 15 s apart)

  python3 eca/eca_scaler.py --out run_dir/eca --until EPOCH [--mode full|horizontal|noverify] [--dry-run]

The original replicas and CPU limits are restored on exit.
"""
import argparse, csv, json, math, signal, subprocess, sys, time, urllib.parse, urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
KUBECTL = str(HERE.parent / "plan/bin/kubectl")
PROM = "http://prometheus.127.0.0.1.sslip.io"
NS = "cloud-dynamics"
CONTAINER = "server"

DT, U_STAR, THETA, P_TARGET, ALPHA = 2.0, 0.7, 0.85, 0.7, 0.2
H_LAG = 30              # rate[1m] with a 30 s scrape trails a step by ~45 s; project the slope over this many seconds
LAG_CAP = 1.6           # the projection never exceeds this multiple of the measured rate
L_MAX, N_MAX, K_MAX = 1.0, 20, 32
COOLDOWN, COOLDOWN_RESIZE, RESTART_WIN, VERIFY_DELAY, DRAIN_GAP, DRAIN_MAX = 30, 10, 30, 10, 60, 3
SCALE_DOWN_AFTER = 60   # seconds of low pressure before returning to the original spec
MIN_CORE = 0.005          # below this a service is idle and gets no pressure

# who calls whom over gRPC (Online Boutique, laporan v2 Tabel 1.3b); frontend is called by ingress-nginx over HTTP
CALLERS = {
    "currencyservice": ["frontend", "checkoutservice"],
    "productcatalogservice": ["frontend", "checkoutservice", "recommendationservice"],
    "cartservice": ["frontend", "checkoutservice"],
    "recommendationservice": ["frontend"],
    "adservice": ["frontend"],
    "shippingservice": ["frontend", "checkoutservice"],
    "checkoutservice": ["frontend"],
    "paymentservice": ["checkoutservice"],
    "emailservice": ["checkoutservice"],
    "frontend": [],
}
SERVICES = list(CALLERS)

Q = {
    "lam": 'sum(rate(nginx_ingress_controller_requests{ingress="online-boutique"}[1m]))',
    "cpu": f'sum by (pod) (rate(container_cpu_usage_seconds_total{{namespace="{NS}",container!="",container!="POD"}}[1m]))',
    "ready": f'sum by (pod) (kube_pod_status_ready{{namespace="{NS}",condition="true"}})',
    "restarts": f'sum by (pod) (kube_pod_container_status_restarts_total{{namespace="{NS}"}})',
}


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def prom(q):
    url = f"{PROM}/api/v1/query?" + urllib.parse.urlencode({"query": q})
    with urllib.request.urlopen(url, timeout=5) as r:
        res = json.load(r)["data"]["result"]
    return {x["metric"].get("pod", ""): float(x["value"][1]) for x in res}


def kubectl(*args, capture=True):
    r = subprocess.run([KUBECTL, "-n", NS, *args], capture_output=capture, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return r.stdout


def deploy_of(pod):
    return pod.rsplit("-", 2)[0]


def cpu_qty(s):
    return float(s[:-1]) / 1000 if s.endswith("m") else float(s)


# ---------------------------------------------------------------- connection model
@lru_cache(maxsize=None)
def q_share(k, n, pct, runs=2000):
    """Percentile of the busiest server pod's share when k client connections land uniformly on n pods."""
    if n <= 1 or k <= 1:
        return 1.0
    rng = np.random.default_rng(k * 1000 + n)
    counts = np.zeros((runs, n), dtype=np.int32)
    np.add.at(counts, (np.repeat(np.arange(runs), k), rng.integers(0, n, runs * k)), 1)
    return float(np.percentile(counts.max(axis=1) / k, pct))


def share_model(svc, k, n, pct):
    # frontend sits behind ingress-nginx, which spreads requests per request rather than per connection
    return 1.0 / n if not CALLERS[svc] else q_share(k, n, pct)


def choose_action(svc, D, k, n, L, mode):
    """Cheapest (cost in CPU-limit cores) change that brings the predicted pressure down to P_TARGET."""
    D = D / P_TARGET
    cands = []
    for n2 in range(n, N_MAX + 1):
        need = math.ceil(share_model(svc, k, n2, 90) * D / U_STAR * 10) / 10
        L2 = max(L, need) if mode != "horizontal" else L
        if need <= L2 <= L_MAX:
            cands.append((n2 * L2 - n * L, {"replicas": n2, "limit": L2}))
            if mode == "horizontal":
                break
    if mode != "horizontal" and CALLERS[svc]:
        client = CALLERS[svc][0]
        for k2 in range(k + 2, K_MAX + 1, 2):
            for n2 in range(n, N_MAX + 1):
                if share_model(svc, k2, n2, 90) * D <= L * U_STAR:
                    cands.append(((k2 - k) * 0.2 + (n2 - n) * L, {"replicas": n2, "limit": L, "client": (client, k2 - k)}))
                    break
    if not cands:   # nothing fits: largest allowed step
        return {"replicas": N_MAX if mode == "horizontal" else max(n, min(N_MAX, n * 2)),
                "limit": L if mode == "horizontal" else L_MAX}
    return min(cands, key=lambda c: c[0])[1]


# ---------------------------------------------------------------- controller
class ECA:
    def __init__(self, a):
        self.a = a
        self.c_hat = {}
        self.rst_hist = []            # (t, {svc: restarts})
        self.lam_hist = []            # (t, lambda)
        self.ready_seen = {}          # svc -> set of ready pods
        self.last_action = {}
        self.cooldown = {}
        self.rst_at_action = {}       # svc -> restart count when we last changed it
        self.drained = set()          # pods deleted by the verify step (still visible in rate[1m] for a while)
        self.low_since = {}
        self.pending_verify = {}      # svc -> (t_ready_since, drains_done, last_drain_t)
        self.limit = {}               # svc -> CPU limit applied in place to its pods
        self.spec = self.read_spec()
        self.orig = json.loads(json.dumps(self.spec))
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "original.json").write_text(json.dumps(self.orig, indent=2))
        self.f_state = open(a.out / "state.csv", "w", newline="")
        self.w_state = csv.writer(self.f_state)
        self.w_state.writerow(["t", "service", "lam", "c_hat", "D", "share", "E", "P", "restart", "replicas", "limit",
                               "pods_ready"])
        self.f_act = open(a.out / "actions.csv", "w", newline="")
        self.w_act = csv.writer(self.f_act)
        self.w_act.writerow(["t", "service", "kind", "detail", "P", "D", "dry_run"])

    def read_spec(self):
        d = json.loads(kubectl("get", "deploy", "-o", "json"))
        spec = {}
        for it in d["items"]:
            name = it["metadata"]["name"]
            c = next((c for c in it["spec"]["template"]["spec"]["containers"] if c["name"] == CONTAINER), None)
            if c is None:
                continue
            limit = cpu_qty(c["resources"]["limits"]["cpu"])
            spec[name] = {"replicas": it["spec"]["replicas"], "limit": getattr(self, "limit", {}).get(name, limit)}
        return spec

    def patch(self, svc, replicas, limit):
        """Replicas through the Deployment, CPU limit in place on the running pods (no rollout, no lost connections).
        Needs the InPlacePodVerticalScaling feature gate (Kubernetes 1.27+)."""
        if replicas != self.spec[svc]["replicas"]:
            kubectl("scale", f"deploy/{svc}", f"--replicas={replicas}")
        self.limit[svc] = limit
        self.sync_limits()

    def sync_limits(self):
        """Give every running pod the CPU limit chosen for its service, including pods created after the decision."""
        if not self.limit:
            return
        pods = json.loads(kubectl("get", "pods", "-o", "json"))["items"]
        for p in pods:
            svc = deploy_of(p["metadata"]["name"])
            if svc not in self.limit or p["metadata"].get("deletionTimestamp"):
                continue
            c = next((c for c in p["spec"]["containers"] if c["name"] == CONTAINER), None)
            want = f"{round(self.limit[svc] * 1000)}m"
            if c and abs(cpu_qty(c["resources"]["limits"]["cpu"]) - self.limit[svc]) > 1e-6:
                body = {"spec": {"containers": [{"name": CONTAINER, "resources": {"limits": {"cpu": want}}}]}}
                try:
                    kubectl("patch", "pod", p["metadata"]["name"], "-p", json.dumps(body))
                except Exception as e:
                    log(f"resize failed {p['metadata']['name']}: {e}")

    def act(self, t, svc, kind, detail, P, D, fn):
        self.w_act.writerow([round(t, 1), svc, kind, json.dumps(detail), round(P, 3), round(D, 4), self.a.dry_run])
        self.f_act.flush()
        log(f"{'[dry] ' if self.a.dry_run else ''}{kind} {svc} {detail} P={P:.2f} D={D:.3f}")
        if not self.a.dry_run:
            try:
                fn()
            except Exception as e:
                log(f"action failed: {e}")

    def restarted(self, t, svc):
        """A restart in the last RESTART_WIN seconds that happened after our last change to svc."""
        old = next((r for tt, r in self.rst_hist if tt >= t - RESTART_WIN), None)
        now = self.rst_hist[-1][1].get(svc, 0)
        return bool(old) and now > old.get(svc, 0) and now > self.rst_at_action.get(svc, -1)

    def step(self, t):
        lam_now = sum(prom(Q["lam"]).values())
        self.lam_hist = [x for x in self.lam_hist if x[0] >= t - 12] + [(t, lam_now)]
        t0, l0 = self.lam_hist[0]
        slope = (lam_now - l0) / (t - t0) if t - t0 >= 6 else 0.0
        lam = min(lam_now + H_LAG * max(0.0, slope), LAG_CAP * lam_now)
        cpu, ready, rst = prom(Q["cpu"]), prom(Q["ready"]), prom(Q["restarts"])
        per = {s: {} for s in SERVICES}
        for pod, v in cpu.items():
            s = deploy_of(pod)
            if s in per and ready.get(pod, 0) > 0 and pod not in self.drained:
                per[s][pod] = v
        rs = {}
        for pod, v in rst.items():
            rs[deploy_of(pod)] = rs.get(deploy_of(pod), 0) + v
        self.rst_hist = [x for x in self.rst_hist if x[0] >= t - RESTART_WIN - 5] + [(t, rs)]
        if not self.a.dry_run:
            self.spec = self.read_spec()
            self.sync_limits()

        P, D, share = {}, {}, {}
        for s in SERVICES:
            if s not in self.spec:
                continue
            L = self.spec[s]["limit"]
            pods = per[s]
            tot = sum(pods.values())
            own_rollout = t - self.last_action.get(s, -1e9) < 2 * self.cooldown.get(s, COOLDOWN)   # our own change
            unready = not own_rollout and any(deploy_of(p) == s and v == 0 for p, v in ready.items())
            rflag = self.restarted(t, s) or unready
            if tot < MIN_CORE or lam < 1:
                share[s] = 1.0
                D[s] = self.c_hat.get(s, 0.0) * lam
                P[s] = D[s] / (L * U_STAR)
                if rflag:
                    P[s] = max(P[s], 1.0)
                    D[s] = max(D[s], 1.25 * L * U_STAR)
            else:
                busiest = max(pods.values())
                if busiest / L < THETA and not rflag and not own_rollout:
                    obs = tot / lam
                    self.c_hat[s] = obs if s not in self.c_hat else (1 - ALPHA) * self.c_hat[s] + ALPHA * obs
                c = self.c_hat.get(s, tot / lam)
                share[s] = busiest / tot
                D[s] = c * lam
                E = L * U_STAR / share[s]
                P[s] = D[s] / E
                if rflag:
                    P[s] = max(P[s], 1.0)
                    D[s] = max(D[s], 1.25 * E)     # demand hidden behind the limit: ask for at least 25% more
            self.w_state.writerow([round(t, 1), s, round(lam, 2), round(self.c_hat.get(s, 0), 6), round(D[s], 4),
                                   round(share[s], 3), round(L * U_STAR / share[s], 4), round(P[s], 3), int(rflag),
                                   self.spec[s]["replicas"], L, len(pods)])
        self.f_state.flush()

        B = sorted((s for s in P if P[s] > THETA), key=lambda s: -P[s])
        for b in B:
            if t - self.last_action.get(b, -1e9) < self.cooldown.get(b, COOLDOWN):
                continue
            k = sum(self.spec[c]["replicas"] for c in CALLERS[b] if c in self.spec) or 1
            n, L = self.spec[b]["replicas"], self.spec[b]["limit"]
            a = choose_action(b, D[b], k, n, L, self.a.mode)
            if a["replicas"] == n and abs(a["limit"] - L) < 1e-6 and "client" not in a:
                continue
            self.last_action[b] = t
            self.rst_at_action[b] = rs.get(b, 0)
            self.cooldown[b] = COOLDOWN if a["replicas"] != n or "client" in a else COOLDOWN_RESIZE

            def apply(b=b, a=a):
                self.patch(b, a["replicas"], a["limit"])
                if "client" in a:
                    c, add = a["client"]
                    kubectl("scale", f"deploy/{c}", f"--replicas={self.spec[c]['replicas'] + add}")
            self.act(t, b, "scale", a, P[b], D[b], apply)
            if self.a.dry_run:
                self.spec[b] = {"replicas": a["replicas"], "limit": a["limit"]}
            if a["replicas"] > n and a["limit"] == L and self.a.mode != "noverify":
                self.pending_verify[b] = [None, 0, -1e9]

        # scale down: back to the original spec once the original capacity is predicted to be enough
        for s in list(P):
            o, cur = self.orig.get(s), self.spec.get(s)
            if not o or not cur or cur == o or s in B:
                self.low_since.pop(s, None)
                continue
            k = sum(self.orig[c]["replicas"] for c in CALLERS[s] if c in self.orig) or 1
            p_orig = D[s] * share_model(s, k, o["replicas"], 90) / (o["limit"] * U_STAR)
            if P[s] < 0.5 and p_orig <= P_TARGET:
                self.low_since.setdefault(s, t)
                if t - self.low_since[s] >= SCALE_DOWN_AFTER:
                    self.low_since.pop(s)
                    self.last_action[s] = t
                    self.cooldown[s] = COOLDOWN
                    self.act(t, s, "scale-down", o, P[s], D[s], lambda s=s, o=o: self.patch(s, o["replicas"], o["limit"]))
                    if self.a.dry_run:
                        self.spec[s] = dict(o)
            else:
                self.low_since.pop(s, None)

        for b, v in list(self.pending_verify.items()):
            want = self.spec[b]["replicas"]
            if len(per[b]) < want:
                continue
            if v[0] is None:
                v[0] = t
            if t - v[0] < VERIFY_DELAY or t - v[2] < DRAIN_GAP:
                continue
            k = sum(self.spec[c]["replicas"] for c in CALLERS[b] if c in self.spec) or 1
            limit_share = 1.5 * share_model(b, k, want, 50)
            if share.get(b, 0) <= limit_share or v[1] >= DRAIN_MAX:
                self.pending_verify.pop(b)
                continue
            hot = max(per[b], key=per[b].get)
            self.drained.add(hot)
            self.act(t, b, "drain", {"pod": hot, "share": round(share[b], 3), "model": round(limit_share, 3)},
                     P.get(b, 0), D.get(b, 0), lambda hot=hot: kubectl("delete", "pod", hot, "--wait=false"))
            v[1] += 1
            v[2] = t

    def restore(self):
        if self.a.dry_run:
            return
        self.spec = self.read_spec()
        for s, o in self.orig.items():
            if self.spec.get(s) != o:
                try:
                    self.patch(s, o["replicas"], o["limit"])
                    log(f"restore {s} -> {o}")
                except Exception as e:
                    log(f"restore failed {s}: {e}")

    def run(self):
        log(f"ECA start mode={self.a.mode} dry_run={self.a.dry_run} until={self.a.until}")
        try:
            while time.time() < self.a.until:
                t0 = time.time()
                try:
                    self.step(t0)
                except Exception as e:
                    log(f"step error: {e}")
                time.sleep(max(0.0, DT - (time.time() - t0)))
        finally:
            self.f_state.close()
            self.f_act.close()
            if not self.a.keep:
                self.restore()
            log("ECA stop")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--until", type=float, required=True, help="epoch at which the controller stops")
    ap.add_argument("--mode", choices=["full", "horizontal", "noverify"], default="full")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep", action="store_true", help="do not restore the original spec on exit")
    a = ap.parse_args()
    eca = ECA(a)
    signal.signal(signal.SIGTERM, lambda *_: setattr(a, "until", 0))
    eca.run()


if __name__ == "__main__":
    main()
