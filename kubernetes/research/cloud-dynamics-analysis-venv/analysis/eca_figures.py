"""Gambar hasil evaluasi ECA-Scaler untuk laporan v2 (Bagian 3.6).

Membaca outputs/eca_eval/runs.csv (hasil eca_eval.py) dan folder run ECA, menulis 08-eca-*.png
ke docs/analisis/<versi>/figures/ dengan gaya yang sama dengan report_figures.py.

  REPORT_VERSION=v2 .venv/bin/python analysis/eca_figures.py
"""
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

import report_figures as F
from report_figures import C, INK, INK2, MUTED, title, ref_line, burst_span
from saturation import RESULTS
from eca_eval import OUT as EVAL, SLA_MS

# urutan kategori: baseline, solusi, ablasi
GROUPS = ["S1", "HPA", "HPA semua", "S3", "PS60", "Statis 1000m", "ECA", "ECA horizontal", "ECA tanpa verifikasi"]
# kunci = nama kelompok di outputs/eca_eval; NAME = nama konfigurasi di laporan
NAME = {"S1": "Static S1", "HPA": "HPA CPU", "HPA semua": "HPA all", "S3": "Static S3", "PS60": "Pre-scale 60 s",
        "Statis 1000m": "Static 1000m", "ECA horizontal": "ECA without resize", "ECA tanpa verifikasi": "ECA without verification",
        "ECA": "ECA-Scaler"}
COL = {"S1": "#9aa0b0", "HPA": C[1], "HPA semua": C[1], "S3": C[0], "PS60": C[0], "Statis 1000m": C[3],
       "ECA horizontal": C[6], "ECA tanpa verifikasi": C[4], "ECA": C[2]}
SCEN = [("homepage", "Skenario homepage"), ("full", "Skenario full")]


def save(fig, name):
    fig.savefig(F.OUT / name, dpi=220, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("tulis", name)


def strip(ax, R, col, log=False):
    for i, g in enumerate(GROUPS):
        v = R[R.group == g][col].values
        if not len(v):
            continue
        x = i + np.linspace(-0.16, 0.16, len(v)) if len(v) > 1 else np.array([i])
        ax.scatter(x, v, s=16, color=COL[g], alpha=0.85, edgecolor="white", linewidth=0.5, zorder=3)
        ax.hlines(np.median(v), i - 0.3, i + 0.3, color=INK, lw=1.6, zorder=4)
    ax.set_xticks(range(len(GROUPS)), [NAME[g] for g in GROUPS], fontsize=6.4, rotation=35, ha="right",
                  rotation_mode="anchor")
    k = GROUPS.index("ECA")
    ax.axvspan(k - 0.5, k + 0.5, color=C[2], alpha=0.07, lw=0)
    for x in (k - 0.5, k + 0.5):
        ax.axvline(x, color=MUTED, lw=0.6, ls=(0, (2, 2)))
    if log:
        ax.set_yscale("log")


def fig_fail_p95(R):
    fig, axes = plt.subplots(2, 2, figsize=(7.8, 5.2))
    for j, (w, head) in enumerate(SCEN):
        d = R[R.workload == w]
        strip(axes[0, j], d, "fail_pct")
        title(axes[0, j], f"{head}: request gagal saat burst (%)")
        ref_line(axes[0, j], 1, "SLA 1%", x=0.6)
        strip(axes[1, j], d, "p95_med", log=True)
        title(axes[1, j], f"{head}: p95 saat burst, median per detik (ms)")
        ref_line(axes[1, j], SLA_MS[w], f"SLA {SLA_MS[w]} ms", x=0.6, va="top")
    fig.tight_layout(h_pad=1.6)
    save(fig, "08-eca-gagal-p95.png")


def fig_cost_slo(R):
    fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.0), sharey=True)
    for ax, (w, head) in zip(axes, SCEN):
        d = R[R.workload == w]
        for g in GROUPS:
            v = d[d.group == g]
            if len(v):
                ax.scatter(v.cost_core_s, v.slo_seconds, s=22 if g == "ECA" else 14, color=COL[g],
                           marker="D" if g == "ECA" else "o", edgecolor="white", linewidth=0.5,
                           label=NAME[g], zorder=4 if g == "ECA" else 3)
        title(ax, f"{head} (SLA p95 < {SLA_MS[w]} ms)")
        ax.set_xlabel("cost: limit CPU (core-detik)")
    axes[0].set_ylabel("detik burst memenuhi SLA (dari 60)")
    axes[1].legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=6.6)
    fig.tight_layout()
    save(fig, "08-eca-biaya-slo.png")


def fig_timeline(R):
    # run dengan persentase gagal median di antara 5 run ECA skenario full
    run = R[(R.workload == "full") & (R.group == "ECA")].sort_values("fail_pct").iloc[2].experiment_id
    m = json.loads((RESULTS / run / "cell.json").read_text())
    bs = int(m["burst_start"])
    wl = pd.read_csv(RESULTS / run / "workload.csv")
    t0 = wl.timestamp_epoch.iloc[0] - wl.elapsed_s.iloc[0] + 1
    wl["t"] = wl.elapsed_s.round() - bs
    st = pd.read_csv(RESULTS / run / "eca" / "state.csv")
    st["tt"] = (st.t - t0 + 1) - bs
    fig, axes = plt.subplots(3, 1, figsize=(7.4, 5.4), sharex=True)
    ax = axes[0]
    ax.plot(wl.t, wl.success, color=C[0], lw=1.4, label="sukses/s")
    ax.plot(wl.t, wl.failed, color=C[7], lw=1.4, label="gagal/s")
    title(ax, "Request per detik")
    ax.legend(loc="upper right")
    ax = axes[1]
    ax.plot(wl.t, wl.p95_latency_ms, color=INK2, lw=1.2)
    ax.set_yscale("log")
    ref_line(ax, SLA_MS["full"], "SLA 1000 ms")
    title(ax, "p95 per detik (ms)")
    ax = axes[2]
    for s, c in (("recommendationservice", C[6]), ("currencyservice", C[0]), ("productcatalogservice", C[3]),
                 ("frontend", C[1])):
        v = st[st.service == s]
        ax.step(v.tt, v.replicas * v.limit, where="post", color=c, lw=1.4, label=s.replace("service", ""))
    title(ax, "Kapasitas yang diberikan ECA-Scaler (replica × limit, core)")
    ax.legend(loc="upper left", ncol=2)
    ax.set_xlabel("detik dari burst mulai")
    for a in axes:
        burst_span(a, label=a is axes[0])
        a.set_xlim(-60, 150)
    fig.tight_layout()
    save(fig, "08-eca-timeline-full.png")
    return run


def main():
    R = pd.read_csv(EVAL / "runs.csv")
    fig_fail_p95(R)
    fig_cost_slo(R)
    print("timeline:", fig_timeline(R))


if __name__ == "__main__":
    main()
