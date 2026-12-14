"""Semua tabel metrik untuk laporan lengkap Tugas 1, dihitung dari 35 run.

Keluaran (outputs/report/):
  runs.csv              satu baris per run (35)
  burst_user.csv        gejala sisi pengguna per run burst
  burst_platform.csv    ingress dan cluster per run burst
  burst_service.csv     metrik per (run burst, service)
  step_levels.csv       step load per (run, tahap): p95, gagal, CPU pod tersibuk per service
  hpa_timeline.csv      tahap scale-out per run HPA
  report.json           ringkasan per kelompok yang dipakai generator laporan
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saturation import LIMITS, RESULTS, load_series, service_of  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
# REPORT_WORKLOAD=full membaca plan results/_plan_full dan menulis ke outputs/report_full.
WORKLOAD = os.environ.get("REPORT_WORKLOAD", "homepage")
PLAN_DIR = {"homepage": "_plan", "full": "_plan_full"}[WORKLOAD]
OUT = ROOT / "cloud-dynamics-analysis-venv" / "outputs" / ("report" if WORKLOAD == "homepage" else "report_full")
OUT.mkdir(parents=True, exist_ok=True)

SERVICES = ["currencyservice", "frontend", "cartservice", "productcatalogservice", "adservice", "redis-cart",
            "recommendationservice", "checkoutservice", "paymentservice", "shippingservice", "emailservice"]
# Nama konfigurasi dipakai sama di teks, tabel dan gambar laporan.
GROUPS = [("S1", "Static S1"), ("S2", "Static S2"), ("S2c", "Static S2 cold"), ("S3", "Static S3"),
          ("HPA", "HPA CPU"), ("PS60", "Pre-scale 60 s"), ("PS180", "Pre-scale 180 s"),
          ("S1k", "Control S1"), ("S1L", "Intervention currency 1000m"), ("S3c", "Static S3 + conntrack")]
SLA_MS = {"homepage": 300, "full": 1000}   # p95: satu halaman ringan vs sesi transaksi beberapa langkah
SAT, SAT_SECONDS, BUSY = 0.85, 3, 0.10
SCALARS = ("ready_pods", "desired_replicas", "ingress_cpu", "ingress_p95_ms", "ingress_5xx_rate",
           "ingress_4xx_rate", "ingress_request_rate")


def group_of(m):
    if m["phase"] == 2:
        return "S2c" if m.get("cold") else m["setting"]
    if m["phase"] == 3:
        return {"hpa-cpu": "HPA", "prescale": "PS60", "prescale-warm": "PS180"}[m["strategy"]]
    if m["phase"] == 4:
        return {"control": "S1k", "cur1000m": "S1L", "conn": "S3c"}[m["variant"]]
    return None


def load_cells():
    s = pd.read_csv(RESULTS / PLAN_DIR / "summary.csv")
    cells = []
    for _, r in s.iterrows():
        m = json.loads((RESULTS / r["experiment_id"] / "cell.json").read_text())
        m.update(cell=r["cell"], experiment_id=r["experiment_id"], lead_time_s=r.get("lead_time_s"))
        m["group"] = group_of(m)
        cells.append(m)
    return cells


def load_run(eid):
    run = RESULTS / eid
    wl = pd.read_csv(run / "workload.csv")
    t0 = wl["timestamp_epoch"].iloc[0] - wl["elapsed_s"].iloc[0] + 1
    wl["t"] = wl["elapsed_s"].round().astype(int)
    wl = wl.drop_duplicates("t").set_index("t")
    pods = {k: load_series(run / "metrics" / f"{k}.csv", t0)
            for k in ("cpu_usage", "memory_working_set", "network_rx", "network_tx", "restarts")}
    sc = {}
    for k in SCALARS:
        df = pd.read_csv(run / "metrics" / f"{k}.csv")
        if df.empty:
            sc[k] = pd.Series(dtype=float)
            continue
        df["t"] = (df["timestamp_epoch"] - t0 + 1).round().astype(int)
        sc[k] = df.drop_duplicates("t").set_index("t")["value"]
    return wl, pods, sc


def limits_for(m):
    lim = {s: (c / 1000, mi * 1024 * 1024) for s, (c, mi) in LIMITS.items()}
    if m.get("currency_cpu_limit") == "1000m":
        lim["currencyservice"] = (1.0, lim["currencyservice"][1])
    return lim


def first_sustained(mask, start):
    s = mask[mask.index >= start]
    hit = s.astype(int).rolling(SAT_SECONDS).sum() >= SAT_SECONDS
    hit = hit[hit]
    return int(hit.index[0] - SAT_SECONDS + 1) if len(hit) else np.nan


def burst(m):
    wl, pods, sc = load_run(m["experiment_id"])
    bs, bl = int(m["burst_start"]), int(m["burst_s"])
    lo, hi = bs - 5, bs + bl + 60
    b = wl.loc[bs: bs + bl - 1]
    n = b["success"].sum() + b["failed"].sum()
    fails = wl.index[(wl["failed"] > 0) & (wl.index >= bs)]
    ok_sec = ((b["p95_latency_ms"] < SLA_MS[WORKLOAD]) & (b["failed"] < 0.01 * (b["success"] + b["failed"]).clip(lower=1))).sum()
    user = {"cell": m["cell"], "group": m["group"], "fail_pct": 100 * b["failed"].sum() / n,
            "p95_med": b["p95_latency_ms"].median(), "p95_max": wl["p95_latency_ms"].max(),
            "ok_rps_med": b["success"].median(), "failed_total": int(wl["failed"].sum()),
            "fail_onset": (fails[0] - bs) if len(fails) else np.nan,
            "fail_end": (fails[fails <= bs + 300][-1] - bs) if len(fails[fails <= bs + 300]) else np.nan,
            "slo_seconds": int(ok_sec), "lead_time_s": m.get("lead_time_s")}
    cpu = pods["cpu_usage"]
    w = lambda s: s.loc[lo:hi]
    plat = {"cell": m["cell"], "group": m["group"],
            "ingress_cpu_peak": w(sc["ingress_cpu"]).max(), "ingress_p95_peak": w(sc["ingress_p95_ms"]).max(),
            "ingress_rps_peak": w(sc["ingress_request_rate"]).max(), "ingress_5xx_peak": w(sc["ingress_5xx_rate"]).max(),
            "ingress_4xx_peak": w(sc["ingress_4xx_rate"]).max(), "pods_cpu_total_peak": w(cpu.sum(axis=1)).max(),
            "ready_start": sc["ready_pods"].loc[:lo].iloc[-1] if len(sc["ready_pods"].loc[:lo]) else np.nan,
            "ready_max": sc["ready_pods"].max(), "desired_max": sc["desired_replicas"].max()}
    lim = limits_for(m)
    rows = []
    for svc in SERVICES:
        cols = [p for p in cpu.columns if service_of(p) == svc]
        if not cols:
            continue
        lc, lm = lim[svc]
        u = w(cpu[cols]) / lc
        busy = u.mean() > BUSY
        mean_busy = u.mean()[busy]
        mem = pods["memory_working_set"]
        mcols = [p for p in mem.columns if service_of(p) == svc]
        rst = pods["restarts"]
        rcols = [p for p in rst.columns if service_of(p) == svc]
        rr = rst[rcols].loc[lo:]
        rx = pods["network_rx"][[p for p in pods["network_rx"].columns if service_of(p) == svc]]
        tx = pods["network_tx"][[p for p in pods["network_tx"].columns if service_of(p) == svc]]
        onset = first_sustained((u >= SAT).any(axis=1), lo)
        rows.append({"cell": m["cell"], "group": m["group"], "service": svc, "cpu_limit_core": lc,
                     "cpu_peak_pod_util": u.max().max(), "cpu_mean_busy_util": mean_busy.mean() if len(mean_busy) else 0.0,
                     "cpu_total_peak_core": w(cpu[cols].sum(axis=1)).max(),
                     "pods_seen": len(cols), "pods_busy": int(busy.sum()),
                     "imbalance": (mean_busy.max() / mean_busy.mean()) if len(mean_busy) else np.nan,
                     "mem_peak_util": (w(mem[mcols]) / lm).max().max() if mcols else np.nan,
                     "rx_peak_kbs": w(rx.sum(axis=1)).max() / 1024, "tx_peak_kbs": w(tx.sum(axis=1)).max() / 1024,
                     "restarts": int((rr.max() - rr.iloc[0]).clip(lower=0).sum()) if len(rr) else 0,
                     "sat_onset": onset - bs if not np.isnan(onset) else np.nan,
                     "sat_seconds": int((u >= SAT).any(axis=1).sum())})
    return user, plat, rows


def step(m):
    wl, pods, _ = load_run(m["experiment_id"])
    tier, levels = int(m["tier_s"]), m["levels"]
    cpu = pods["cpu_usage"]
    out = []
    for i, lvl in enumerate(levels):
        lo, hi = i * tier + int(0.6 * tier), (i + 1) * tier - 1
        b = wl.loc[lo:hi]
        n = b["success"].sum() + b["failed"].sum()
        row = {"cell": m["cell"], "setting": m["setting"], "idx": i, "direction": "naik" if i <= levels.index(max(levels)) else "turun",
               "rps": lvl, "p95_med": b["p95_latency_ms"].median(), "fail_pct": 100 * b["failed"].sum() / max(n, 1),
               "ok_rps": b["success"].median()}
        for svc in SERVICES:
            cols = [p for p in cpu.columns if service_of(p) == svc]
            u = cpu[cols].loc[lo:hi] / (LIMITS[svc][0] / 1000)
            row[f"util_{svc}"] = u.mean().max() if len(cols) else np.nan
            row[f"core_{svc}"] = cpu[cols].loc[lo:hi].sum(axis=1).mean() if len(cols) else np.nan
        out.append(row)
    return out


def load_endpoint(eid):
    f = RESULTS / eid / "workload_endpoint.csv"
    if not f.exists():
        return None
    run = RESULTS / eid
    wl = pd.read_csv(run / "workload.csv")
    t0 = wl["timestamp_epoch"].iloc[0] - wl["elapsed_s"].iloc[0] + 1
    e = pd.read_csv(f)
    e["t"] = (e["timestamp_epoch"] - t0 + 1).round().astype(int)
    return e


def endpoint_burst(m):
    """Per langkah sesi: gagal dan p95 saat burst (workload full)."""
    e = load_endpoint(m["experiment_id"])
    if e is None:
        return []
    bs, bl = int(m["burst_start"]), int(m["burst_s"])
    b = e[(e.t >= bs) & (e.t < bs + bl)]
    out = []
    for ep, d in b.groupby("endpoint"):
        out.append({"cell": m["cell"], "group": m["group"], "endpoint": ep, "completed": int(d.completed.sum()),
                    "fail_pct": 100 * d.failed.sum() / max(d.completed.sum(), 1), "p95_med": d.p95_latency_ms.median(),
                    "p95_max": d.p95_latency_ms.max()})
    return out


def endpoint_step(m):
    e = load_endpoint(m["experiment_id"])
    if e is None:
        return []
    tier, levels = int(m["tier_s"]), m["levels"]
    out = []
    for i, lvl in enumerate(levels):
        lo, hi = i * tier + int(0.6 * tier), (i + 1) * tier - 1
        for ep, d in e[(e.t >= lo) & (e.t <= hi)].groupby("endpoint"):
            out.append({"cell": m["cell"], "setting": m["setting"], "idx": i, "rps": lvl,
                        "direction": "naik" if i <= levels.index(max(levels)) else "turun", "endpoint": ep,
                        "fail_pct": 100 * d.failed.sum() / max(d.completed.sum(), 1), "p95_med": d.p95_latency_ms.median()})
    return out


def hpa_timeline(m):
    wl, _, sc = load_run(m["experiment_id"])
    bs = int(m["burst_start"])
    d, r = sc["desired_replicas"], sc["ready_pods"]
    d0, r0 = d.loc[:bs - 5].iloc[-1], r.loc[:bs - 5].iloc[-1]
    up_d = d[(d.index >= bs - 30) & (d > d0)]
    up_r = r[(r.index >= bs - 30) & (r > r0)]
    rmax = r.loc[bs:].max()
    half = r0 + (rmax - r0) / 2
    fails = wl.index[(wl["failed"] > 0) & (wl.index >= bs) & (wl.index <= bs + 300)]
    return {"cell": m["cell"], "pods_start": r0, "desired_first_up": up_d.index[0] - bs if len(up_d) else np.nan,
            "fail_start": fails[0] - bs if len(fails) else np.nan, "ready_first_up": up_r.index[0] - bs if len(up_r) else np.nan,
            "fail_end": fails[-1] - bs if len(fails) else np.nan,
            "ready_half": r[(r.index >= bs) & (r >= half)].index[0] - bs,
            "ready_max_t": r[(r.index >= bs) & (r >= rmax)].index[0] - bs, "pods_max": rmax}


def main():
    cells = load_cells()
    pd.DataFrame([{k: c.get(k) for k in ("cell", "experiment_id", "phase", "group", "setting", "strategy", "variant",
                                         "rep", "burst_start", "burst_s", "currency_cpu_limit", "profile")} for c in cells]) \
        .to_csv(OUT / "runs.csv", index=False)
    users, plats, svcs, steps, hpas, eb, es = [], [], [], [], [], [], []
    for c in cells:
        if c["phase"] in (2, 3, 4):
            u, p, s = burst(c)
            users.append(u), plats.append(p), svcs.extend(s)
            eb.extend(endpoint_burst(c))
            if c["group"] == "HPA":
                hpas.append(hpa_timeline(c))
        elif c["phase"] == 1:
            steps.extend(step(c))
            es.extend(endpoint_step(c))
        print("ok", c["cell"], file=sys.stderr)
    U, P, S, T, H = map(pd.DataFrame, (users, plats, svcs, steps, hpas))
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(eb).to_csv(OUT / "burst_endpoint.csv", index=False)
    pd.DataFrame(es).to_csv(OUT / "step_endpoint.csv", index=False)
    for df, name in ((U, "burst_user"), (P, "burst_platform"), (S, "burst_service"), (T, "step_levels"), (H, "hpa_timeline")):
        df.to_csv(OUT / f"{name}.csv", index=False)
    print(U.groupby("group")[["fail_pct", "p95_med", "slo_seconds", "fail_onset"]].median().round(1))
    print(P.groupby("group")[["ingress_cpu_peak", "ingress_p95_peak", "ingress_5xx_peak", "pods_cpu_total_peak", "ready_max"]].median().round(2))
    if len(H):
        print(H.round(0).to_string(index=False))


if __name__ == "__main__":
    main()
