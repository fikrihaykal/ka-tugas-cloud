"""Evaluasi ECA-Scaler: membandingkan sel fase e dengan baseline lama pada kedua skenario.

Menulis outputs/eca_eval/{runs,summary,endpoint}.csv dan mencetak ringkasan per kelompok.

  .venv/bin/python analysis/eca_eval.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from saturation import RESULTS, load_series, service_of  # noqa: E402

OUT = HERE.parent / "outputs" / "eca_eval"
LIMIT = {"adservice": 0.3, "cartservice": 0.3, "redis-cart": 0.125}   # others 0.2
BASELINE = {"p2-S1-4x": "S1", "p2-S3-4x": "S3", "p3-hpa-cpu": "HPA", "p3-prescale-r": "PS60", "p3-prescale-warm": "PS180"}
EVAL = {"control": "S1 kontrol", "eca": "ECA", "eca-horizontal": "ECA horizontal", "eca-noverify": "ECA tanpa verifikasi",
        "hpa-all": "HPA semua", "static-1000m": "Statis 1000m"}
SLA_MS = {"homepage": 300, "full": 1000}   # p95 target: single light page vs multi-step checkout session
ORDER = ["S1", "S1 kontrol", "S3", "HPA", "HPA semua", "PS60", "PS180", "Statis 1000m", "ECA horizontal",
         "ECA tanpa verifikasi", "ECA"]


def group(cell):
    if cell.startswith("e-"):
        return EVAL.get(cell[2:].rsplit("-r", 1)[0])
    for k, g in BASELINE.items():
        if cell.startswith(k):
            return g
    return None


def run_metrics(eid, m, sla_ms):
    run = RESULTS / eid
    wl = pd.read_csv(run / "workload.csv")
    t0 = wl.timestamp_epoch.iloc[0] - wl.elapsed_s.iloc[0] + 1
    wl["t"] = wl.elapsed_s.round().astype(int)
    wl = wl.drop_duplicates("t").set_index("t")
    bs, bl = int(m["burst_start"]), int(m["burst_s"])
    b = wl.loc[bs:bs + bl - 1]
    n = b.success.sum() + b.failed.sum()
    ok = (b.p95_latency_ms < sla_ms) & (b.failed < 0.01 * (b.success + b.failed).clip(lower=1))
    fails = wl.index[(wl.failed > 0) & (wl.index >= bs)]
    # biaya: core-detik limit CPU selama burst sampai 60 s setelahnya
    lo, hi = bs - 5, bs + bl + 60
    eca = run / "eca" / "state.csv"
    if eca.exists():
        st = pd.read_csv(eca)
        st["tt"] = (st.t - t0 + 1).round().astype(int)
        st = st[(st.tt >= lo) & (st.tt <= hi)]
        per_t = st.assign(c=st.replicas * st.limit).groupby("tt").c.sum()
        cost = per_t.mean() * (hi - lo) + 0.125 * (hi - lo)          # + redis-cart
    else:
        cpu = load_series(run / "metrics" / "cpu_usage.csv", t0).loc[lo:hi]
        lim = {p: (1.0 if m.get("variant") == "static-1000m" and service_of(p) != "redis-cart"
                   else LIMITS_PER_POD(p, m)) for p in cpu.columns}
        alive = cpu.notna()
        cost = sum(alive[p].sum() * lim[p] for p in cpu.columns)
    rst = load_series(run / "metrics" / "restarts.csv", t0)
    rr = rst.loc[lo:]
    restarts = int((rr.max() - rr.iloc[0]).clip(lower=0).sum()) if len(rr) else 0
    return {"fail_pct": 100 * b.failed.sum() / max(n, 1), "p95_med": b.p95_latency_ms.median(),
            "p95_max": wl.p95_latency_ms.max(), "ok_rps": b.success.median(), "slo_seconds": int(ok.sum()),
            "fail_onset": (fails[0] - bs) if len(fails) else np.nan, "cost_core_s": cost, "restarts": restarts}


def LIMITS_PER_POD(pod, m):
    s = service_of(pod)
    if s == "currencyservice" and m.get("currency_cpu_limit") == "1000m":
        return 1.0
    return LIMIT.get(s, 0.2)


def endpoint_metrics(eid, m):
    f = RESULTS / eid / "workload_endpoint.csv"
    if not f.exists():
        return []
    e = pd.read_csv(f)
    wl = pd.read_csv(RESULTS / eid / "workload.csv")
    t0 = wl.timestamp_epoch.iloc[0] - wl.elapsed_s.iloc[0] + 1
    e["t"] = (e.timestamp_epoch - t0 + 1).round().astype(int)
    bs, bl = int(m["burst_start"]), int(m["burst_s"])
    b = e[(e.t >= bs) & (e.t < bs + bl)]
    return [{"endpoint": ep, "fail_pct": 100 * d.failed.sum() / max(d.completed.sum(), 1),
             "p95_med": d.p95_latency_ms.median()} for ep, d in b.groupby("endpoint")]


def main():
    rows, eps = [], []
    for plan, wl_name in (("_plan", "homepage"), ("_plan_full", "full")):
        s = pd.read_csv(RESULTS / plan / "summary.csv")
        for _, r in s.iterrows():
            g = group(r["cell"])
            if g is None:
                continue
            m = json.loads((RESULTS / r["experiment_id"] / "cell.json").read_text())
            if not m.get("burst_start"):
                continue
            row = {"workload": wl_name, "group": g, "cell": r["cell"], "experiment_id": r["experiment_id"],
                   **run_metrics(r["experiment_id"], m, SLA_MS[wl_name])}
            rows.append(row)
            for e in endpoint_metrics(r["experiment_id"], m):
                eps.append({"workload": wl_name, "group": g, "cell": r["cell"], **e})
    R = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    R.to_csv(OUT / "runs.csv", index=False)
    pd.DataFrame(eps).to_csv(OUT / "endpoint.csv", index=False)
    agg = R.groupby(["workload", "group"]).agg(
        runs=("cell", "size"), fail_med=("fail_pct", "median"), fail_min=("fail_pct", "min"), fail_max=("fail_pct", "max"),
        p95_med=("p95_med", "median"), p95_min=("p95_med", "min"), p95_max=("p95_med", "max"),
        ok_rps=("ok_rps", "median"), slo_s=("slo_seconds", "median"), cost=("cost_core_s", "median"),
        restarts=("restarts", "median")).reset_index()
    agg["order"] = agg.group.map({g: i for i, g in enumerate(ORDER)})
    agg = agg.sort_values(["workload", "order"]).drop(columns="order")
    agg.to_csv(OUT / "summary.csv", index=False)
    pd.set_option("display.width", 220)
    print(agg.round(1).to_string(index=False))
    # uji Mann-Whitney satu sisi: ECA lebih kecil gagal / p95 dibanding pembanding
    try:
        from scipy.stats import mannwhitneyu
        for w in ("homepage", "full"):
            e = R[(R.workload == w) & (R.group == "ECA")]
            for g in ("S1", "HPA", "HPA semua", "PS60", "Statis 1000m", "ECA horizontal", "ECA tanpa verifikasi"):
                o = R[(R.workload == w) & (R.group == g)]
                if len(e) and len(o):
                    pf = mannwhitneyu(e.fail_pct, o.fail_pct, alternative="less").pvalue
                    pp = mannwhitneyu(e.p95_med, o.p95_med, alternative="less").pvalue
                    pc = mannwhitneyu(e.cost_core_s, o.cost_core_s, alternative="less").pvalue
                    print(f"{w:9s} ECA vs {g:22s} p(gagal)={pf:.3f} p(p95)={pp:.3f} p(biaya)={pc:.3f} n={len(e)}/{len(o)}")
    except ImportError:
        print("scipy tidak tersedia, uji statistik dilewati")


if __name__ == "__main__":
    main()
