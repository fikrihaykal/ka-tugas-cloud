"""Gambar laporan v2 yang menaruh skenario homepage (kiri) dan full (kanan) berdampingan.

Membaca outputs/report dan outputs/report_full, menulis 07-*.png ke docs/analisis/<versi>/figures/.
Gaya dan warna diambil dari report_figures.py supaya sama dengan gambar lain.

  REPORT_VERSION=v2 .venv/bin/python analysis/report_figures_both.py
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

import report_figures as F
from report_figures import C, INK, INK2, MUTED, SHORT, title, ref_line
from report_metrics import GROUPS

BASE = F.ROOT / "cloud-dynamics-analysis-venv" / "outputs"
SCEN = [("Skenario homepage", BASE / "report"), ("Skenario full", BASE / "report_full")]
SVC_ORDER = ["currencyservice", "frontend", "cartservice", "productcatalogservice", "adservice", "redis-cart",
             "recommendationservice", "emailservice", "checkoutservice", "paymentservice", "shippingservice"]
SVC_COL = {"currencyservice": C[0], "frontend": C[1], "recommendationservice": C[6], "productcatalogservice": C[3]}
BLUE = LinearSegmentedColormap.from_list("seq", ["#f7f9fc", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
RED = LinearSegmentedColormap.from_list("red", ["#f7f9fc", "#f8d3d2", "#ee8e8c", "#e34948", "#a82726"])


def load(rep, name):
    d = pd.read_csv(rep / name)
    order = [g for g, _ in GROUPS if g in set(d.group)]
    return d, order


def save(fig, name):
    fig.savefig(F.OUT / name, dpi=220, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("tulis", name)


def heat(ax, pv, cmap, vmax, fmt, bold):
    ax.imshow(pv.values, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            v = pv.values[i, j]
            if np.isnan(v):
                continue
            ax.text(j, i, fmt(v), ha="center", va="center", fontsize=6.6,
                    color="white" if v > 0.55 * vmax else INK, fontweight=600 if bold(v) else 400)
    ax.set_xticks(range(pv.shape[1]), [SHORT[g] for g in pv.columns], fontsize=6.4)
    ax.set_yticks(range(pv.shape[0]), [s.replace("service", "") for s in pv.index], fontsize=7)
    ax.set_xticks(np.arange(-0.5, pv.shape[1]), minor=True)
    ax.set_yticks(np.arange(-0.5, pv.shape[0]), minor=True)
    ax.grid(which="minor", color="white", lw=2)
    ax.grid(which="major", visible=False)
    ax.tick_params(which="minor", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.xaxis.tick_top()


def svc_heat(col, name, head, cmap, vmax, fmt, bold):
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.7), gridspec_kw={"width_ratios": [10, 7]})
    for ax, (lab, rep) in zip(axes, SCEN):
        S, order = load(rep, "burst_service.csv")
        svcs = [s for s in SVC_ORDER if s in set(S.service)]
        pv = S.pivot_table(index="service", columns="group", values=col, aggfunc="median").reindex(index=svcs, columns=order)
        heat(ax, pv, cmap, vmax, fmt, bold)
        title(ax, lab)
        ax.title.set_position((0, 1.13))
    axes[1].set_yticklabels([])
    fig.suptitle(head, x=0.01, ha="left", fontfamily="Space Grotesk", fontweight=600, color=INK, fontsize=9.4, y=1.04)
    fig.tight_layout()
    save(fig, name)


def fig_platform():
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.9), sharey=True, gridspec_kw={"width_ratios": [10, 7]})
    for ax, (lab, rep) in zip(axes, SCEN):
        P, order = load(rep, "burst_platform.csv")
        x = np.arange(len(order))
        for k, (col, c, name, off) in enumerate([("pods_cpu_total_peak", C[0], "CPU semua pod aplikasi", -0.19),
                                                 ("ingress_cpu_peak", C[3], "CPU ingress controller", 0.19)]):
            g = P.groupby("group")[col]
            med, lo, hi = g.median().reindex(order), g.min().reindex(order), g.max().reindex(order)
            ax.bar(x + off, med, width=0.36, color=c, label=name)
            ax.errorbar(x + off, med, yerr=[med - lo, hi - med], fmt="none", ecolor=INK2, elinewidth=0.8, capsize=2)
        ref_line(ax, 12, "kapasitas host 12 core", va="top")
        ax.set_xticks(x, [SHORT[g] for g in order], fontsize=6.8)
        ax.set_ylim(0, 13)
        title(ax, lab)
    axes[0].set_ylabel("Core, puncak selama window burst")
    axes[0].legend(loc="upper left", bbox_to_anchor=(0, 0.9))
    fig.tight_layout()
    save(fig, "07-platform.png")


def fig_cpu_core():
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.0), sharey=True, gridspec_kw={"width_ratios": [10, 7]})
    for ax, (lab, rep) in zip(axes, SCEN):
        S, order = load(rep, "burst_service.csv")
        svcs = [s for s in SVC_COL if s in set(S.service) and S[S.service == s].cpu_total_peak_core.max() > 0.02]
        x = np.arange(len(order))
        wdt = 0.8 / len(svcs)
        for k, s in enumerate(svcs):
            g = S[S.service == s].groupby("group").cpu_total_peak_core
            med, lo, hi = g.median().reindex(order), g.min().reindex(order), g.max().reindex(order)
            off = (k - (len(svcs) - 1) / 2) * wdt
            ax.bar(x + off, med, width=wdt * 0.92, color=SVC_COL[s], label=s.replace("service", ""))
            ax.errorbar(x + off, med, yerr=[med - lo, hi - med], fmt="none", ecolor=INK2, elinewidth=0.7, capsize=1.5)
        ref_line(ax, 0.2, "limit 1 pod (200m)", va="bottom")
        ax.set_xticks(x, [SHORT[g] for g in order], fontsize=6.8)
        title(ax, lab)
        ax.legend(loc="upper left", ncol=2, fontsize=6.8)
    axes[0].set_ylabel("CPU total service (core)")
    fig.tight_layout()
    save(fig, "07-cpu-core.png")


def fig_pod_bekerja():
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.8), sharey=True, gridspec_kw={"width_ratios": [10, 7]})
    for ax, (lab, rep) in zip(axes, SCEN):
        S, order = load(rep, "burst_service.csv")
        d = S[S.service == "currencyservice"].groupby("group")[["pods_busy", "pods_seen"]].median().reindex(order)
        x = np.arange(len(order))
        ax.bar(x, d.pods_seen, color="#dfe3ea", width=0.62, label="pod terlihat")
        ax.bar(x, d.pods_busy, color=C[0], width=0.62, label="pod bekerja")
        for i, (b, s) in enumerate(zip(d.pods_busy, d.pods_seen)):
            ax.text(i, s + 0.4, f"{b:.0f}/{s:.0f}", ha="center", va="bottom", fontsize=6.6, color=INK2)
        ax.set_xticks(x, [SHORT[g] for g in order], fontsize=6.8)
        ax.set_ylim(0, 25)
        title(ax, lab)
    axes[0].set_ylabel("Pod currencyservice")
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    save(fig, "07-pod-bekerja.png")


def main():
    fig_platform()
    fig_cpu_core()
    fig_pod_bekerja()
    svc_heat("mem_peak_util", "07-memory.png", "Memory pod tersibuk / limit memory saat burst (median antar run)",
             BLUE, 1.0, lambda v: f"{v:.2f}".replace(".", ","), lambda v: v >= 0.8)
    svc_heat("restarts", "07-restart.png", "Restart container per service selama run (median antar run)",
             RED, 6, lambda v: f"{v:.0f}", lambda v: v > 0)
    svc_heat("tx_peak_kbs", "07-jaringan.png", "Lalu lintas keluar semua pod per service, puncak (KB/detik, median antar run)",
             BLUE, 3000, lambda v: f"{v:.0f}", lambda v: False)


if __name__ == "__main__":
    main()
