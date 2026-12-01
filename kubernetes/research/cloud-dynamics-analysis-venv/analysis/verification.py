"""Fase 4: verifikasi penyebab bottleneck currencyservice.

Membandingkan run fase 4 dengan baseline fase 2 (burst 4x yang sama):
  - kontrol S1 vs p2-S1-4x        apakah environment masih sama
  - S1 + limit currency 1000m      uji kausal: kejenuhan currency penyebab kegagalan?
  - S3 + snapshot conntrack        uji mekanisme: pod tanpa koneksi frontend = pod menganggur?
  - events.json                    penyebab restart currencyservice

Keluaran (outputs/verification/):
  runs.csv           satu baris per run (fase 4 + baseline)
  connections.csv    per pod currencyservice pada run S3: koneksi frontend vs CPU
  events.csv         event kubelet currencyservice
  fig-limit.png      gagal dan p95 saat burst: baseline S1, kontrol, limit 1000m
  fig-timeline.png   CPU currency (core) dan gagal per detik: S1 baseline vs limit 1000m
  fig-conn.png       koneksi frontend per pod vs CPU pod (S3)
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saturation import RESULTS, load_series, service_of  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "cloud-dynamics-analysis-venv" / "outputs" / "verification"
OUT.mkdir(parents=True, exist_ok=True)

GREY, BLUE, ORANGE, RED = "#8a8984", "#2a78d6", "#eb6834", "#c0392b"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e5e1", "grid.linewidth": 0.6})


def group_of(c):
    if c["phase"] == 4:
        return {"control": "S1 kontrol", "cur1000m": "S1 + limit 1000m", "conn": "S3 (fase 4)"}[c["variant"]]
    return {"S1": "S1 baseline", "S3": "S3 baseline"}.get(c["setting"])


def load_cells():
    summary = pd.read_csv(RESULTS / "_plan" / "summary.csv")
    cells = []
    for _, r in summary.iterrows():
        cj = RESULTS / r["experiment_id"] / "cell.json"
        c = {**json.loads(cj.read_text()), "cell": r["cell"], "experiment_id": r["experiment_id"],
             "fail_burst_pct": r["fail_burst_pct"], "p95_median_burst": r["p95_median_burst"]}
        if c["phase"] == 4 or (c["phase"] == 2 and not c.get("cold") and c["setting"] in ("S1", "S3")):
            c["group"] = group_of(c)
            cells.append(c)
    return cells


def run_frame(c):
    run = RESULTS / c["experiment_id"]
    wl = pd.read_csv(run / "workload.csv")
    t0 = wl["timestamp_epoch"].iloc[0] - wl["elapsed_s"].iloc[0] + 1
    wl["t"] = wl["elapsed_s"].round().astype(int)
    wl = wl.drop_duplicates("t").set_index("t")
    cpu = load_series(run / "metrics" / "cpu_usage.csv", t0)
    rst = load_series(run / "metrics" / "restarts.csv", t0)
    return run, t0, wl, cpu, rst


def summarise(c):
    run, t0, wl, cpu, rst = run_frame(c)
    bs, bl = int(c["burst_start"]), int(c["burst_s"])
    lim = 1.0 if c.get("currency_cpu_limit") == "1000m" else 0.2
    cur = [p for p in cpu.columns if service_of(p) == "currencyservice"]
    win = cpu[cur].loc[bs - 5: bs + bl + 60]
    busy = win.mean() > 0.1 * lim
    rcur = [p for p in rst.columns if service_of(p) == "currencyservice"]
    w = rst[rcur].loc[bs - 5:]
    restarts = int((w.max() - w.iloc[0]).clip(lower=0).sum()) if len(w) else 0
    return {"cell": c["cell"], "group": c["group"], "experiment_id": c["experiment_id"],
            "currency_cpu_limit": c.get("currency_cpu_limit", "200m"),
            "fail_burst_pct": round(c["fail_burst_pct"], 2), "p95_median_burst": round(c["p95_median_burst"]),
            "currency_core_peak": round(win.sum(axis=1).max(), 3),
            "currency_peak_pod_util": round(win.max().max() / lim, 3),
            "currency_pods_seen": len(cur), "currency_pods_busy": int(busy.sum()),
            "currency_restarts": restarts}


def connections(c):
    run = RESULTS / c["experiment_id"]
    f = run / "currency-connections.csv"
    if not f.exists():
        return None
    con = pd.read_csv(f)
    pods = json.loads((run / "pods-end.json").read_text())["items"]
    ip2pod = {p["status"].get("podIP"): p["metadata"]["name"] for p in pods}
    _, t0, _, cpu, _ = run_frame(c)
    bs, bl = int(c["burst_start"]), int(c["burst_s"])
    con["t"] = (con["epoch"] - t0 + 1).round().astype(int)
    con = con[(con["t"] >= bs - 5) & (con["t"] <= bs + bl + 60)]
    snaps = con["epoch"].nunique()
    per = (con.groupby("dst_pod_ip")["src_ip"].nunique()).rename("frontends")
    stable = con.groupby(["src_ip", "src_port"])["epoch"].nunique().eq(snaps).mean()
    cur = [p for p in cpu.columns if service_of(p) == "currencyservice"]
    load = cpu[cur].loc[bs - 5: bs + bl + 60].mean()
    rows = []
    for p in cur:
        ip = next((i for i, n in ip2pod.items() if n == p), None)
        rows.append({"cell": c["cell"], "pod": p, "pod_ip": ip, "frontends": int(per.get(ip, 0)),
                     "cpu_core_mean": round(load[p], 4), "cpu_util_mean": round(load[p] / 0.2, 3)})
    n_front = con["src_ip"].nunique()
    return pd.DataFrame(rows), {"cell": c["cell"], "frontends": n_front, "currency_pods": len(cur),
                                "pods_with_conn": int((per > 0).sum()), "snapshots": snaps,
                                "conn_stable_frac": round(float(stable), 3),
                                "expected_pods_if_random": round(len(cur) * (1 - (1 - 1 / len(cur)) ** n_front), 1)}


def events(c):
    """Event currencyservice di dalam window pengukuran run ini (event namespace bertahan ~1 jam)."""
    run = RESULTS / c["experiment_id"]
    f = run / "events.json"
    if not f.exists():
        return []
    w = dict(l.split("=", 1) for l in (run / "measurement-window.env").read_text().split())
    lo, hi = int(w["MEASUREMENT_START_EPOCH"]), int(w["MEASUREMENT_END_EPOCH"])
    out = []
    for e in json.loads(f.read_text())["items"]:
        name = e["involvedObject"].get("name", "")
        ts = pd.Timestamp(e.get("lastTimestamp") or e.get("eventTime")).timestamp()
        if not name.startswith("currencyservice") or not lo <= ts <= hi:
            continue
        out.append({"cell": c["cell"], "pod": name, "reason": e.get("reason"), "count": e.get("count"),
                    "t_rel_burst": round(ts - lo - int(c["burst_start"])),
                    "message": (e.get("message") or "")[:160]})
    return out


def main():
    cells = load_cells()
    runs = pd.DataFrame([summarise(c) for c in cells]).sort_values(["group", "cell"])
    runs.to_csv(OUT / "runs.csv", index=False)
    print(runs.to_string(index=False))

    conn_rows, conn_sum, ev = [], [], []
    for c in cells:
        ev += events(c)
        if c["phase"] == 4 and c["variant"] == "conn":
            r = connections(c)
            if r:
                conn_rows.append(r[0])
                conn_sum.append(r[1])
    ev = pd.DataFrame(ev)
    ev.to_csv(OUT / "events.csv", index=False)
    if len(ev):
        print("\nEvent currencyservice per run/reason:")
        print(ev.groupby(["cell", "reason"])["count"].sum().to_string())
        print(ev.drop_duplicates("reason")[["reason", "message"]].to_string(index=False))
    if conn_rows:
        conn = pd.concat(conn_rows)
        conn.to_csv(OUT / "connections.csv", index=False)
        print("\nKoneksi:")
        print(pd.DataFrame(conn_sum).to_string(index=False))
        idle = conn[conn["frontends"] == 0]["cpu_util_mean"]
        act = conn[conn["frontends"] > 0]["cpu_util_mean"]
        print(f"CPU/limit rata-rata pod tanpa koneksi: median {idle.median():.3f} max {idle.max():.3f} (n={len(idle)})")
        print(f"CPU/limit rata-rata pod dengan koneksi: median {act.median():.3f} min {act.min():.3f} (n={len(act)})")
        print("Korelasi jumlah frontend vs CPU:", round(conn[["frontends", "cpu_util_mean"]].corr().iloc[0, 1], 3))

    # Gambar: gagal dan p95 saat burst per kelompok S1
    groups = ["S1 baseline", "S1 kontrol", "S1 + limit 1000m"]
    colors = {"S1 baseline": GREY, "S1 kontrol": GREY, "S1 + limit 1000m": BLUE}
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.2))
    for ax, col, lab, slo in ((axes[0], "fail_burst_pct", "Request gagal saat burst (%)", 1),
                              (axes[1], "p95_median_burst", "p95 median saat burst (ms)", 300)):
        for i, g in enumerate(groups):
            v = runs[runs["group"] == g][col]
            ax.scatter([i] * len(v), v, s=40, color=colors[g], edgecolor="white", linewidth=1.5, zorder=3,
                       marker="o" if g != "S1 kontrol" else "D")
            if len(v):
                ax.hlines(v.median(), i - 0.25, i + 0.25, color="#0b0b0b", linewidth=2, zorder=4)
                ax.annotate(f"{v.median():.0f}", (i + 0.28, v.median()), va="center", fontsize=8)
        ax.axhline(slo, ls="--", color="#52514e", linewidth=1)
        ax.set_xticks(range(len(groups)), groups)
        ax.set_xlim(-0.5, len(groups) - 0.3)
        ax.set_ylabel(lab)
        ax.set_ylim(bottom=0)
    axes[1].set_yscale("symlog", linthresh=500)
    fig.suptitle("Burst 4x (50 -> 200 RPS, 60 detik) dari S1. Titik = run, garis = median, putus-putus = SLO", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "fig-limit.png", dpi=160)
    plt.close(fig)

    # Gambar: timeline CPU currency (core) dan gagal per detik
    pick = {g: next((c for c in cells if c["group"] == g), None) for g in ("S1 baseline", "S1 + limit 1000m")}
    fig, (a, b) = plt.subplots(2, 1, figsize=(8, 4.6), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    for g, c in pick.items():
        if not c:
            continue
        _, _, wl, cpu, _ = run_frame(c)
        bs, bl = int(c["burst_start"]), int(c["burst_s"])
        cur = [p for p in cpu.columns if service_of(p) == "currencyservice"]
        col = GREY if "baseline" in g else BLUE
        a.plot(cpu.index - bs, cpu[cur].sum(axis=1), color=col, linewidth=2, label=f"{g} ({c['cell']})")
        b.plot(wl.index - bs, wl["failed"], color=col, linewidth=2)
    for ax in (a, b):
        ax.axvspan(0, 60, color="#0b0b0b", alpha=0.06)
    a.axhline(0.2, ls="--", color=GREY, linewidth=1)
    a.annotate("limit 200m", (-55, 0.21), fontsize=8, color="#52514e")
    a.set_ylabel("CPU currencyservice (core)")
    a.legend(fontsize=8, loc="lower right", frameon=False)
    b.set_ylabel("Request gagal / detik")
    b.set_xlabel("Detik relatif terhadap burst mulai (area abu-abu: burst)")
    b.set_xlim(-60, 180)
    fig.tight_layout()
    fig.savefig(OUT / "fig-timeline.png", dpi=160)
    plt.close(fig)

    # Gambar: koneksi frontend vs CPU per pod currency (S3)
    if conn_rows:
        conn = pd.concat(conn_rows)
        fig, ax = plt.subplots(figsize=(6, 3.4))
        jitter = np.random.default_rng(0).uniform(-0.12, 0.12, len(conn))
        for k, (cell, d) in enumerate(conn.groupby("cell")):
            m = "o" if k == 0 else "s"
            idx = conn["cell"] == cell
            ax.scatter(d["frontends"] + jitter[idx.values], d["cpu_util_mean"], s=40, marker=m, color=ORANGE,
                       edgecolor="white", linewidth=1.5, label=cell, zorder=3)
        ax.axhline(1.0, ls="--", color="#52514e", linewidth=1)
        ax.set_xlabel("Jumlah pod frontend yang terhubung ke pod ini")
        ax.set_ylabel("CPU rata-rata saat burst / limit")
        ax.set_title("S3: 20 pod currencyservice, 16 pod frontend", fontsize=9)
        ax.legend(fontsize=8, frameon=False)
        ax.set_ylim(bottom=0)
        fig.tight_layout()
        fig.savefig(OUT / "fig-conn.png", dpi=160)
        plt.close(fig)
    print(f"selesai -> {OUT}")


if __name__ == "__main__":
    main()
