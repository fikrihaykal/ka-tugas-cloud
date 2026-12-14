"""Gambar laporan lengkap dengan gaya yang sama dengan laporan (Inter, Space Grotesk, palet kategori tetap).

Jalankan setelah report_metrics.py dan verification.py. Menulis ke docs/analisis/<versi>/figures/ (REPORT_VERSION).
Warna tetap per entitas: service, setting, dan keluarga strategi selalu memakai warna yang sama di semua gambar.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from report_metrics import GROUPS, load_run  # noqa: E402
from saturation import LIMITS, service_of  # noqa: E402
from report_paths import FIG  # noqa: E402

ROOT = HERE.parents[1]
import os
WORKLOAD = os.environ.get("REPORT_WORKLOAD", "homepage")
FULL = WORKLOAD == "full"
REP = ROOT / "cloud-dynamics-analysis-venv" / "outputs" / ("report_full" if FULL else "report")
SUFFIX = "-full" if FULL else ""
VER = ROOT / "cloud-dynamics-analysis-venv" / "outputs" / "verification"
OUT = FIG
OUT.mkdir(parents=True, exist_ok=True)

for f in (HERE / "fonts").glob("*.ttf"):
    font_manager.fontManager.addfont(str(f))

INK, INK2, MUTED, LINE, GRID = "#0b1033", "#3d4257", "#6b7080", "#d9dce4", "#eef0f4"
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
SVC = {"currencyservice": ("currency", C[0]), "frontend": ("frontend", C[1]), "cartservice": ("cart", C[2]),
       "productcatalogservice": ("productcatalog", C[3]), "adservice": ("ad", C[4])}
if FULL:   # recommendation menggantikan ad; warna tiap service tetap sama di semua gambar
    SVC = {k: v for k, v in SVC.items() if k != "adservice"}
    SVC["recommendationservice"] = ("recommendation", C[6])
# service yang ditampilkan di panel kanan step load; untuk full ditetapkan dari data (lihat laporan)
FOCUS = os.environ.get("REPORT_FOCUS", "recommendationservice" if FULL else "currencyservice")
UNIT = "sesi/s" if FULL else "RPS"
STEP_TICKS = [5, 10, 20, 40, 60] if FULL else [10, 25, 50, 100, 150, 200]
ENDPOINTS = {"home": ("home", C[0]), "set_currency": ("set currency", C[3]), "product": ("product", C[1]),
             "add_to_cart": ("add to cart", C[2]), "checkout": ("checkout", C[6])}
SETTING = {"S1": C[0], "S2": C[1], "S3": C[2]}
FAMILY = {"Baseline (static)": C[0], "Baseline (autoscaler)": C[1], "Diagnosis": C[2]}
FAM_OF = {"S1": "Baseline (static)", "S2": "Baseline (static)", "S2c": "Baseline (static)", "S3": "Baseline (static)",
          "HPA": "Baseline (autoscaler)", "PS60": "Baseline (autoscaler)", "PS180": "Baseline (autoscaler)",
          "S1k": "Diagnosis", "S1L": "Diagnosis", "S3c": "Diagnosis"}
# label sumbu = nama konfigurasi di laporan (report_metrics.GROUPS), dipecah per baris supaya muat
SHORT = {"S1": "Static\nS1", "S2": "Static\nS2", "S2c": "Static\nS2 cold", "S3": "Static\nS3", "HPA": "HPA\nCPU",
         "PS60": "Pre-scale\n60 s", "PS180": "Pre-scale\n180 s", "S1k": "Control\nS1", "S1L": "Intervention\ncurrency\n1000m",
         "S3c": "Static S3\n+ conntrack"}
NAME = dict(GROUPS)
SLA = 1000 if FULL else 300   # p95 SLA per skenario


def group_ticks(ax, groups, fontsize=7):
    """Nama konfigurasi lengkap di sumbu x, dimiringkan supaya tidak bertumpuk."""
    ax.set_xticks(range(len(groups)), [NAME.get(g, g) for g in groups], fontsize=fontsize, rotation=35, ha="right",
                  rotation_mode="anchor")
RUN_STYLE = ["-", "--", ":"]
FAIL = C[7]
ORDER = [g for g, _ in GROUPS]
if (REP / "burst_user.csv").exists():
    _present = set(pd.read_csv(REP / "burst_user.csv").group)
    ORDER = [g for g in ORDER if g in _present]

plt.rcParams.update({
    "font.family": "Inter", "font.size": 8, "text.color": INK2, "axes.labelcolor": INK2, "axes.edgecolor": LINE,
    "axes.linewidth": 0.8, "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False, "legend.fontsize": 7.5,
    "axes.labelsize": 7.8, "xtick.labelsize": 7.4, "ytick.labelsize": 7.4, "lines.linewidth": 2,
    "lines.solid_capstyle": "round", "figure.facecolor": "white", "axes.facecolor": "white",
})


def title(ax, text):
    ax.set_title(text, loc="left", fontfamily="Space Grotesk", fontweight=600, color=INK, fontsize=9.2, pad=8)


def burst_span(ax, length=60, label=True, at="top"):
    ax.axvspan(0, length, color=INK, alpha=0.05, lw=0)
    if label:
        y, va = (0.97, "top") if at == "top" else (0.03, "bottom")
        ax.text(length / 2, y, "burst", transform=ax.get_xaxis_transform(), ha="center", va=va,
                fontsize=7, color=MUTED, bbox=dict(facecolor="#f3f4f7", edgecolor="none", pad=1))


def ref_line(ax, y, text, x=0.99, va="bottom"):
    ax.axhline(y, ls=(0, (4, 3)), color=MUTED, lw=1)
    ax.text(x, y, text, transform=ax.get_yaxis_transform(), ha="right", va=va, fontsize=7, color=MUTED,
            bbox=dict(facecolor="white", edgecolor="none", pad=1))


def save(fig, name):
    name = name.replace(".png", f"{SUFFIX}.png")
    fig.savefig(OUT / name, dpi=220, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("tulis", name)


def busiest(cpu, svc, lim):
    cols = [p for p in cpu.columns if service_of(p) == svc]
    return (cpu[cols] / lim).max(axis=1) if cols else None


# ---------------------------------------------------------------- 1. gejala per kelompok
def fig_strategi():
    U = pd.read_csv(REP / "burst_user.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1))
    rng = np.random.default_rng(1)
    for ax, col, lab, slo, log in ((axes[0], "fail_pct", "Request gagal saat burst (%)", (1, "SLA 1%", 0.99), False),
                                   (axes[1], "p95_med", "p95 saat burst, median per detik (ms)", (SLA, f"SLA {SLA} ms", 0.2), True)):
        for i, g in enumerate(ORDER):
            v = U[U.group == g][col]
            col_ = FAMILY[FAM_OF[g]]
            ax.scatter(i + rng.uniform(-0.12, 0.12, len(v)), v, s=26, color=col_, edgecolor="white", lw=1, zorder=3)
            ax.hlines(v.median(), i - 0.3, i + 0.3, color=INK, lw=1.6, zorder=4)
        ref_line(ax, *slo)
        group_ticks(ax, ORDER)
        ax.set_ylabel(lab)
        ax.grid(axis="x", visible=False)
        if log:
            ax.set_yscale("log")
            ax.set_ylim(40, 9000)
        else:
            ax.set_ylim(-1, 20) if FULL else ax.set_ylim(-3, 100)
    title(axes[0], "Kegagalan")
    title(axes[1], "Latency")
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, markeredgecolor="white", markersize=6, label=k)
               for k, c in FAMILY.items() if k in {FAM_OF[g] for g in ORDER}]
    handles.append(plt.Line2D([], [], color=INK, lw=1.6, label="median antar run"))
    fig.legend(handles=handles, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.06))
    fig.tight_layout()
    save(fig, "03-strategi-burst.png")


# ---------------------------------------------------------------- 2. scale-out HPA vs pre-scale
def fig_scaleout():
    R = pd.read_csv(REP / "runs.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 2.9))
    for g, color, name in (("PS60", C[0], "Pre-scale 60 s"), ("HPA", C[1], "HPA CPU")):
        for k, (_, r) in enumerate(R[R.group == g].sort_values("cell").iterrows()):
            wl, _, sc = load_run(r.experiment_id)
            bs = int(r.burst_start)
            rp = sc["ready_pods"]
            a.step(rp.index - bs, rp.values, where="post", color=color, ls=RUN_STYLE[k], lw=1.8,
                   label=f"{name} r{k + 1}")
            if g == "HPA":
                f = wl["failed"].rolling(3, center=True, min_periods=1).mean()
                b.plot(wl.index - bs, f, color=color, ls=RUN_STYLE[k], lw=1.6, label=f"HPA CPU r{k + 1}")
    for ax in (a, b):
        burst_span(ax, at="bottom")
        ax.set_xlim(-70, 200)
        ax.set_xlabel("Detik relatif terhadap burst mulai")
    a.set_ylabel("Pod Ready (total)")
    b.set_ylabel("Request gagal / detik (rata-rata 3 s)")
    title(a, "Kapasitas tiba sesudah burst")
    title(b, "Kegagalan selama menunggu pod")
    h, l = a.get_legend_handles_labels()
    fig.tight_layout()
    fig.legend(h, l, loc="upper center", ncol=6, fontsize=6.8, bbox_to_anchor=(0.5, 1.08), handlelength=2.6)
    save(fig, "03-waktu-scale-out.png")


# ---------------------------------------------------------------- 3. heatmap saturasi
def fig_heatmap():
    S = pd.read_csv(REP / "burst_service.csv")
    order_svc = ["currencyservice", "frontend", "cartservice", "productcatalogservice", "adservice", "redis-cart",
                 "recommendationservice", "emailservice", "checkoutservice", "paymentservice", "shippingservice"]
    pv = S.pivot_table(index="service", columns="group", values="cpu_peak_pod_util", aggfunc="median").loc[order_svc, ORDER]
    cmap = LinearSegmentedColormap.from_list("seq", ["#f7f9fc", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
    fig, ax = plt.subplots(figsize=(7.4, 3.9))
    ax.imshow(pv.values, cmap=cmap, vmin=0, vmax=1.15, aspect="auto")
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            v = pv.values[i, j]
            ax.text(j, i, f"{v:.2f}".replace(".", ","), ha="center", va="center", fontsize=7,
                    color="white" if v > 0.55 else INK, fontweight=600 if v >= 0.85 else 400)
    ax.set_xticks(range(len(ORDER)), [SHORT[g] for g in ORDER], fontsize=6.6)
    ax.set_yticks(range(len(order_svc)), [s.replace("service", "") for s in order_svc])
    ax.set_xticks(np.arange(-0.5, len(ORDER)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(order_svc)), minor=True)
    ax.grid(which="minor", color="white", lw=2)
    ax.grid(which="major", visible=False)
    ax.tick_params(which="minor", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.xaxis.tick_top()
    title(ax, "CPU pod tersibuk / limit saat burst (median antar run)")
    ax.title.set_position((0, 1.12))
    fig.tight_layout()
    save(fig, "04-heatmap-saturasi.png")


# ---------------------------------------------------------------- 4. timeline S1
def fig_timeline_s1():
    R = pd.read_csv(REP / "runs.csv")
    r = R[R.cell == "p2-S1-4x-r1"].iloc[0]
    wl, pods, _ = load_run(r.experiment_id)
    bs = int(r.burst_start)
    cpu = pods["cpu_usage"]
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.4, 3.9), sharex=True, gridspec_kw={"height_ratios": [3, 1.4]})
    for svc, (name, color) in SVC.items():
        u = busiest(cpu, svc, LIMITS[svc][0] / 1000)
        a.plot(u.index - bs, u.values, color=color, lw=1.7, label=name)
    a.legend(loc="upper right", bbox_to_anchor=(1.0, 0.86))
    ref_line(a, 1.0, "limit", x=0.72)
    a.set_ylim(0, 1.15)
    a.set_ylabel("CPU pod tersibuk / limit")
    b.plot(wl.index - bs, wl["failed"], color=FAIL, lw=1.4)
    b.set_ylabel("Gagal / detik")
    for ax in (a, b):
        burst_span(ax, label=ax is a)
        ax.set_xlim(-60, 200)
    b.set_xlabel("Detik relatif terhadap burst mulai")
    title(a, "Static S1, run 1: CPU pod tersibuk per service (skenario full)" if FULL else
          "Static S1, run 1: currency di limit sebelum burst, frontend tetap rendah")
    fig.tight_layout()
    save(fig, "04-timeline-s1-statis.png")


# ---------------------------------------------------------------- 5 dan 6. step load
def step_up():
    T = pd.read_csv(REP / "step_levels.csv")
    return T[T.direction == "naik"].groupby(["setting", "rps"]).median(numeric_only=True).reset_index()


def fig_step_p95():
    up = step_up()
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.4, 2.9))
    for s, color in SETTING.items():
        d = up[up.setting == s]
        a.plot(d.rps, d.p95_med, color=color, marker="o", ms=5, mec="white", mew=1, label=s)
        b.plot(d.rps, d[f"util_{FOCUS}"], color=color, marker="o", ms=5, mec="white", mew=1, label=s)
    a.set_yscale("log")
    ref_line(a, SLA, f"SLA {SLA} ms", x=0.3)
    ref_line(b, 1.0, "limit", x=0.99, va="top")
    a.set_ylabel("p95 (ms, log)")
    b.set_ylabel(f"CPU pod {FOCUS.replace('service', '')} tersibuk / limit")
    b.set_ylim(0, 1.15)
    for ax in (a, b):
        ax.set_xlabel(f"Load tahap naik ({UNIT})")
        ax.set_xticks(STEP_TICKS)
    a.legend(loc="upper left")
    b.legend(loc="lower right")
    title(a, "p95 dari sisi generator")
    title(b, f"CPU {FOCUS}")
    fig.tight_layout()
    save(fig, "04-step-p95-currency.png")


def fig_step_service():
    up = step_up()
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.7), sharey=True)
    for ax, s, pods in zip(axes, ("S1", "S2", "S3"), (15, 36, 67)):
        d = up[up.setting == s]
        for svc, (name, color) in SVC.items():
            ax.plot(d.rps, d[f"util_{svc}"], color=color, marker="o", ms=3.5, mec="white", mew=0.8, lw=1.6, label=name)
        ref_line(ax, 1.0, "limit", x=0.99, va="top")
        ax.set_xticks(STEP_TICKS[1::2] if not FULL else [10, 20, 40, 60])
        ax.set_xlabel(UNIT)
        title(ax, f"{s} ({pods} pod)")
    axes[0].set_ylabel("CPU pod tersibuk / limit")
    axes[0].set_ylim(0, 1.15)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=5, bbox_to_anchor=(0.5, 1.08))
    fig.tight_layout()
    save(fig, "04-step-service.png")


# ---------------------------------------------------------------- 7. koneksi vs CPU
def fig_koneksi():
    V = pd.read_csv(VER / "connections.csv")
    fig, ax = plt.subplots(figsize=(5.4, 3.0))
    rng = np.random.default_rng(0)
    for k, (cell, d) in enumerate(sorted(V.groupby("cell"))):
        ax.scatter(d.frontends + rng.uniform(-0.12, 0.12, len(d)), d.cpu_util_mean, s=34, marker="os"[k], color=C[k],
                   edgecolor="white", lw=1, zorder=3, label=cell.replace("p4-S3-conn-r", "Static S3 + conntrack, run "))
    ref_line(ax, 1.0, "limit")
    ax.set_ylim(-0.03, 1.1)
    ax.set_xlabel("Jumlah pod frontend yang terhubung ke pod currency")
    ax.set_ylabel("CPU rata-rata saat burst / limit")
    ax.text(0.25, 0.04, "← 20 pod tanpa koneksi, CPU ≈ 0", fontsize=7, color=INK2)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0.93))
    title(ax, "Load pod currency mengikuti koneksi (Static S3, 20 pod currency)")
    fig.tight_layout()
    save(fig, "05-koneksi-cpu.png")


# ---------------------------------------------------------------- 8. limit 1000m
def fig_limit():
    R = pd.read_csv(REP / "runs.csv")
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.4, 3.7), sharex=True, gridspec_kw={"height_ratios": [3, 1.6]})
    for cell, color, name in (("p2-S1-4x-r3", C[0], "Static S1 (limit currency 200m)"), ("p4-S1-cur1000m-r1", C[1], "Intervention currency 1000m")):
        r = R[R.cell == cell].iloc[0]
        wl, pods, _ = load_run(r.experiment_id)
        bs = int(r.burst_start)
        cpu = pods["cpu_usage"]
        cols = [p for p in cpu.columns if service_of(p) == "currencyservice"]
        tot = cpu[cols].sum(axis=1)
        a.plot(tot.index - bs, tot.values, color=color, label=name)
        b.plot(wl.index - bs, wl["failed"], color=color, lw=1.4)
    ref_line(a, 0.2, "limit 200m", x=0.13, va="top")
    a.set_ylabel("CPU currencyservice (core)")
    a.set_ylim(0, 0.8)
    a.legend(loc="upper left")
    b.set_ylabel("Gagal / detik")
    for ax in (a, b):
        burst_span(ax, label=ax is a)
        ax.set_xlim(-60, 200)
    b.set_xlabel("Detik relatif terhadap burst mulai")
    title(a, "Hanya limit CPU currency yang diubah: kegagalan hilang")
    fig.tight_layout()
    save(fig, "05-timeline-limit.png")


# ---------------------------------------------------------------- 9. kegagalan per langkah sesi (full)
def fig_endpoint():
    E = pd.read_csv(REP / "burst_endpoint.csv")
    med = E.groupby(["group", "endpoint"])[["fail_pct", "p95_med"]].median().reset_index()
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0))
    w = 0.8 / len(ENDPOINTS)
    for ax, col, lab in ((axes[0], "fail_pct", "Request gagal saat burst (%)"), (axes[1], "p95_med", "p95 saat burst, median per detik (ms, log)")):
        for k, (ep, (name, color)) in enumerate(ENDPOINTS.items()):
            vals = [med[(med.group == g) & (med.endpoint == ep)][col].median() for g in ORDER]
            ax.bar(np.arange(len(ORDER)) - 0.4 + w * (k + 0.5), vals, width=w * 0.9, color=color, label=name, zorder=3)
        group_ticks(ax, ORDER)
        ax.set_ylabel(lab)
        ax.grid(axis="x", visible=False)
    axes[1].set_yscale("log")
    ref_line(axes[1], SLA, f"SLA {SLA} ms", x=0.99)
    title(axes[0], "Kegagalan per langkah sesi")
    title(axes[1], "Latency per langkah sesi")
    h, l = axes[0].get_legend_handles_labels()
    fig.tight_layout()
    fig.legend(h, l, loc="upper center", ncol=5, bbox_to_anchor=(0.5, 1.07))
    save(fig, "06-endpoint-burst.png")


# ---------------------------------------------------------------- 10. recommendation dan kegagalan per langkah (full)
def fig_rec_timeline():
    R = pd.read_csv(REP / "runs.csv")
    r = R[R.cell == "p2-S3-4x-r1"].iloc[0]
    wl, pods, _ = load_run(r.experiment_id)
    bs = int(r.burst_start)
    cpu, rst = pods["cpu_usage"], pods["restarts"]
    E = pd.read_csv(ROOT / "cloud-dynamics-experiments" / "results" / r.experiment_id / "workload_endpoint.csv")
    E["t"] = E["elapsed_s"].round().astype(int)
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.4, 3.9), sharex=True, gridspec_kw={"height_ratios": [3, 1.8]})
    for svc in ("recommendationservice", "currencyservice"):
        name, color = SVC[svc]
        u = busiest(cpu, svc, LIMITS[svc][0] / 1000)
        a.plot(u.index - bs, u.values, color=color, lw=1.7, label=f"{name} (pod tersibuk)")
    cols = [p for p in rst.columns if service_of(p) == "recommendationservice"]
    jumps = rst[cols].sum(axis=1).diff().fillna(0)
    for k, t in enumerate(jumps[jumps > 0].index):
        a.axvline(t - bs, color=FAIL, ls=(0, (2, 2)), lw=1.1, label="restart recommendation (scrape 30 s)" if k == 0 else None)
    a.legend(loc="upper right", bbox_to_anchor=(1.0, 0.86))
    ref_line(a, 1.0, "limit", x=0.6)
    a.set_ylim(0, 1.2)
    a.set_ylabel("CPU / limit")
    for ep in ("product", "add_to_cart", "checkout", "home"):
        name, color = ENDPOINTS[ep]
        f = E[E.endpoint == ep].groupby("t")["failed"].sum()
        b.plot(f.index - bs, f.values, color=color, lw=1.3, label=name)
    b.set_ylabel("Gagal / detik")
    b.legend(loc="upper right", ncol=4, fontsize=6.8)
    for ax in (a, b):
        burst_span(ax, label=ax is a)
        ax.set_xlim(-60, 200)
    b.set_xlabel("Detik relatif terhadap burst mulai")
    title(a, "Static S3, run 1: kegagalan datang bersama recommendation yang saturated dan restart")
    fig.tight_layout()
    save(fig, "06-recommendation-timeline.png")


# ---------------------------------------------------------------- 11. semua resource per service dalam satu run
def fig_resource_timeline():
    R = pd.read_csv(REP / "runs.csv")
    r = R[R.cell == "p2-S1-4x-r1"].iloc[0]
    wl, pods, _ = load_run(r.experiment_id)
    bs = int(r.burst_start)
    cpu, mem, rst = pods["cpu_usage"], pods["memory_working_set"], pods["restarts"]
    net = pods["network_rx"].add(pods["network_tx"], fill_value=0)
    fig, axes = plt.subplots(4, 1, figsize=(7.4, 6.6), sharex=True, gridspec_kw={"height_ratios": [3, 2.2, 2.2, 1.4]})
    a, m, n, f = axes
    for svc, (name, color) in SVC.items():
        cols = [p for p in cpu.columns if service_of(p) == svc]
        u = busiest(cpu, svc, LIMITS[svc][0] / 1000)
        a.plot(u.index - bs, u.values, color=color, lw=1.6, label=name)
        mc = [p for p in mem.columns if service_of(p) == svc]
        if mc:
            mu = (mem[mc] / (LIMITS[svc][1] * 1024 * 1024)).max(axis=1)
            m.plot(mu.index - bs, mu.values, color=color, lw=1.6)
        nc = [p for p in net.columns if service_of(p) == svc]
        if nc:
            nu = net[nc].sum(axis=1) / 1024
            n.plot(nu.index - bs, nu.values, color=color, lw=1.6)
        rc = [p for p in rst.columns if service_of(p) == svc]
        if rc:
            jumps = rst[rc].sum(axis=1).diff().fillna(0)
            for t in jumps[jumps > 0].index:
                a.axvline(t - bs, color=color, ls=(0, (2, 2)), lw=1.1)
    ref_line(a, 1.0, "limit CPU", x=0.62)
    ref_line(m, 1.0, "limit memory", x=0.62, va="top")
    a.set_ylim(0, 1.2)
    m.set_ylim(0, 1.1)
    a.set_ylabel("CPU / limit")
    m.set_ylabel("Memory / limit")
    n.set_ylabel("Network rx+tx\n(KB/detik)")
    f.plot(wl.index - bs, wl["failed"], color=FAIL, lw=1.4)
    f.set_ylabel("Gagal / detik")
    for ax in axes:
        burst_span(ax, label=ax is a)
        ax.set_xlim(-60, 200)
    f.set_xlabel("Detik relatif terhadap burst mulai")
    h, l = a.get_legend_handles_labels()
    h.append(plt.Line2D([], [], color=MUTED, ls=(0, (2, 2)), lw=1.1))
    l.append("restart (warna service)")
    fig.legend(h, l, loc="upper center", ncol=6, bbox_to_anchor=(0.5, 1.03), fontsize=7)
    title(a, "Static S1, run 1: CPU, memory, network dan restart per service" + (" (skenario full)" if FULL else ""))
    fig.tight_layout()
    save(fig, "04-resource-timeline.png")


def main():
    figs = [fig_strategi, fig_scaleout, fig_heatmap, fig_timeline_s1, fig_resource_timeline, fig_step_p95, fig_step_service]
    figs += [fig_endpoint, fig_rec_timeline] if FULL else [fig_koneksi, fig_limit]
    for f in figs:
        f()


if __name__ == "__main__":
    main()
