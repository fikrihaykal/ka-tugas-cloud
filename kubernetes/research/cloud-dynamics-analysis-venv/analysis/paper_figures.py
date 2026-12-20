"""Gambar 4-9 draft paper (JUTIF) dalam bahasa Inggris, dengan gaya yang sama dengan Figure 1-3.

Isi setiap gambar sama dengan draft paper; yang berubah hanya gaya: panel ungu muda dengan header
indigo dan nomor panel, kotak putih untuk grafik, dan font Inter. Lebar 6,4 inci = lebar teks template.

Butuh outputs/report, outputs/report_full, outputs/verification dan outputs/eca_eval
(report_metrics.py untuk kedua workload, verification.py, eca_eval.py).

  .venv/bin/python analysis/paper_figures.py      # menulis ke docs/analisis/v3/figures/
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch
from matplotlib.transforms import ScaledTranslation, blended_transform_factory
from matplotlib.ticker import FuncFormatter, NullFormatter

os.environ.setdefault("REPORT_VERSION", "v3")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from report_paths import FIG  # noqa: E402
from saturation import RESULTS  # noqa: E402

DATA = HERE.parent / "outputs"
W = 6.4          # lebar gambar (inci)
DPI = 400

for f in (HERE / "fonts").glob("Inter-*.ttf"):
    font_manager.fontManager.addfont(str(f))

# warna dari Figure 1-3
INK, MUTED = "#1f2937", "#6b7280"
INDIGO, INDIGO_MID = "#4f46e5", "#a9a3f2"
PANEL, PANEL_EDGE, BOX_EDGE = "#f5f4fe", "#e0ddf9", "#cbcddc"
ORANGE, ORANGE_MID = "#d9580d", "#f3ab78"
YELLOW_SOFT = "#fef6dc"
GREY = "#8b90a0"
TEAL = "#0d9488"
GRID = "#eceef3"

plt.rcParams.update({
    "font.family": "Inter", "font.size": 6.6, "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": BOX_EDGE,
    "axes.linewidth": 0.7, "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False, "xtick.color": BOX_EDGE, "ytick.color": BOX_EDGE,
    "xtick.labelcolor": INK, "ytick.labelcolor": INK, "xtick.major.size": 0, "ytick.major.size": 0,
    "xtick.minor.size": 0, "ytick.minor.size": 0, "xtick.major.pad": 3, "ytick.major.pad": 3,
    "axes.labelsize": 6.6, "axes.labelpad": 3, "xtick.labelsize": 6.4, "ytick.labelsize": 6.4,
    "legend.frameon": False, "legend.fontsize": 6.6, "lines.linewidth": 1.5, "lines.solid_capstyle": "round",
    "axes.facecolor": "none",
})


# ---------------------------------------------------------------- elemen gaya Figure 1-3 (koordinat inci, dari kiri atas)
class Canvas:
    def __init__(self, height, width=W):
        self.w, self.h = width, height
        self.fig = plt.figure(figsize=(width, height), facecolor="white")
        self.bg = self.fig.add_axes((0, 0, 1, 1), zorder=-10)
        self.bg.set(xlim=(0, width), ylim=(height, 0))
        self.bg.axis("off")

    def box(self, x, y, w, h, face, edge, r=0.04, lw=0.7, z=1):
        self.bg.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", facecolor=face,
                                         edgecolor=edge, linewidth=lw, zorder=z))

    def text(self, x, y, s, **kw):
        """Teks dengan y = tengah tinggi huruf (cap height Inter 0,727 em; huruf kecil di badge memakai mid)."""
        kw = {"ha": "left", "fontsize": 6.6, "zorder": 5, "mid": 0.364, **kw}
        return self.bg.text(x, y + kw.pop("mid") * kw["fontsize"] / 72, s, va="baseline", **kw)

    def note(self, x, y, s, **kw):
        return self.text(x, y, s, **{"fontsize": 6.2, "style": "italic", "color": MUTED, "ha": "center", **kw})

    def panel(self, x, y, w, h, badge, head):
        """Panel ungu muda dengan bar header indigo."""
        self.box(x, y, w, h, PANEL, PANEL_EDGE, r=0.06, lw=0.8)
        self.box(x + 0.05, y + 0.05, w - 0.1, 0.19, INDIGO, "none", r=0.04, lw=0, z=2)
        tx = x + 0.14
        if badge:
            self.bg.add_patch(Circle((x + 0.17, y + 0.145), 0.062, facecolor="white", edgecolor="none", zorder=3))
            self.text(x + 0.17, y + 0.145, badge, ha="center", color=INDIGO, fontweight=600, fontsize=6.8,
                      mid=0.364 if badge == "b" else 0.273)
            tx = x + 0.31
        self.text(tx, y + 0.145, head, color="white", fontweight=600, fontsize=7.6)

    def chart(self, x, y, w, h, name="", sub="", sub_right=False, left=0.46, right=0.1, top=0.26, bottom=0.34):
        """Kotak putih berisi satu grafik; mengembalikan axes di dalamnya."""
        self.box(x, y, w, h, "white", BOX_EDGE)
        if name:
            t = self.text(x + 0.1, y + 0.125, name, fontsize=7, fontweight=600)
            if sub and sub_right:
                self.note(x + w - right, y + 0.125, sub, ha="right")
            elif sub:
                self.fig.canvas.draw()
                end = self.bg.transData.inverted().transform(t.get_window_extent().get_points())[1][0]
                self.note(end + 0.07, y + 0.125, sub, ha="left")
        else:
            top = 0.1
        ax = self.fig.add_axes(((x + left) / self.w, 1 - (y + h - bottom) / self.h,
                                (w - left - right) / self.w, (h - top - bottom) / self.h))
        # label sumbu y sejajar antar grafik: jarak tetap dari tepi kiri kotak
        ax.yaxis.set_label_coords((x + 0.13) / self.w, 0.5, transform=blended_transform_factory(self.fig.transFigure, ax.transAxes))
        ax.yaxis.label.set_va("center")
        return ax

    def legend(self, y, items, gap=0.3):
        """Legenda satu baris di tengah, swatch kotak seperti Figure 1 atau penanda garis/titik."""
        self.fig.canvas.draw()
        inv = self.bg.transData.inverted()
        entries = []
        for art, label in items:
            t = self.text(0, y, label)
            entries.append((art, t, inv.transform(t.get_window_extent().get_points())[1][0]))
        total = sum(0.28 + tw for *_, tw in entries) + gap * (len(entries) - 1)
        x = (self.w - total) / 2
        for art, t, tw in entries:
            if "face" in art:
                self.box(x, y - 0.045, 0.2, 0.09, art["face"], art["edge"], r=0.02, z=4)
            else:
                xs = [x, x + 0.1, x + 0.2] if art.get("ls", "none") != "none" else [x + 0.16]
                self.bg.add_line(Line2D(xs, [y] * len(xs), markevery=[len(xs) // 2], zorder=4, **art))
            t.set_x(x + 0.26)
            x += 0.28 + tw + gap

    def save(self, name):
        for ax in self.fig.axes:         # angka Inter duduk sedikit rendah terhadap garis grid
            for t in ax.get_yticklabels():
                t.set_transform(t.get_transform() + ScaledTranslation(0, 0.8 / 72, self.fig.dpi_scale_trans))
        FIG.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(FIG / name, dpi=DPI, facecolor="white")
        plt.close(self.fig)
        print("tulis", FIG / name)


def log_axis(axis):
    axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
    axis.set_minor_formatter(NullFormatter())


def sla(ax, v, text, x=0.01, ha="left", va="bottom", dy=1.5):
    """Batas SLA: garis putus-putus dengan label miring."""
    ax.axhline(v, color=INK, lw=0.8, ls=(0, (3.5, 2.5)), zorder=4)
    ax.annotate(text, (x, v), xycoords=ax.get_yaxis_transform(), xytext=(0, dy), textcoords="offset points", ha=ha, va=va,
                fontsize=6.2, style="italic", color=MUTED, zorder=5)


MS = dict(markeredgecolor="white", markeredgewidth=0.6)


# ---------------------------------------------------------------- Figure 4: step load
def fig4():
    look = {"S1": (INDIGO, "o", 4.4), "S2": (ORANGE, "s", 4.0), "S3": (TEAL, "^", 4.8)}
    ph = 1.83
    c = Canvas(2 * ph + 0.06 + 0.26)
    for k, (rep, badge, head, svc, unit, ticks, lim) in enumerate((
            ("report", "a", "Homepage scenario", "currencyservice", "RPS", [10, 25, 50, 100, 150, 200], 300),
            ("report_full", "b", "Full scenario", "recommendationservice", "sessions/s", [5, 10, 20, 40, 60], 1000))):
        d = pd.read_csv(DATA / rep / "step_levels.csv")
        d = d[d.direction == "naik"].groupby(["setting", "rps"]).median(numeric_only=True).reset_index()
        y0 = 0.02 + k * (ph + 0.06)
        c.panel(0.02, y0, W - 0.04, ph, badge, head)
        bw = (W - 0.04 - 0.1 - 0.08) / 2
        a = c.chart(0.07, y0 + 0.3, bw, ph - 0.36, "p95 latency", "measured by the generator")
        b = c.chart(0.07 + bw + 0.08, y0 + 0.3, bw, ph - 0.36, "Busiest-pod CPU", svc)
        for s, (col, mk, ms) in look.items():
            v = d[d.setting == s]
            a.plot(v.rps, v.p95_med, color=col, marker=mk, ms=ms, **MS)
            b.plot(v.rps, v[f"util_{svc}"], color=col, marker=mk, ms=ms, **MS)
        a.set_yscale("log")
        a.set_ylim(20, 9000)
        log_axis(a.yaxis)
        sla(a, lim, f"SLA {lim} ms")
        a.set_ylabel("p95 (ms, log)")
        b.set_ylim(0, 1.18)
        b.set_yticks(np.arange(0, 1.01, 0.2))
        sla(b, 1.0, "CPU limit")
        b.set_ylabel("CPU / limit")
        for ax in (a, b):
            ax.set_xticks(ticks)
            ax.set_xlabel(f"Load, rising steps ({unit})")
    c.legend(c.h - 0.12, [(dict(color=col, marker=mk, ms=ms, ls="-", **MS), s) for s, (col, mk, ms) in look.items()])
    c.save("figure-4-step-load.png")


# ---------------------------------------------------------------- Figure 5: gejala sisi pengguna
def fig5():
    order = ["S1", "S2", "S2c", "S3", "HPA", "PS60", "PS180"]
    steps = [("home", "home", INDIGO), ("set_currency", "set currency", INDIGO_MID), ("product", "product", ORANGE),
             ("add_to_cart", "add to cart", ORANGE_MID), ("checkout", "checkout", GREY)]
    ch = 1.4
    ha, hb = 0.3 + ch + 0.06, 0.3 + 2 * ch + 0.08 + 0.06
    c = Canvas(0.02 + ha + 0.06 + hb + 0.46)
    bw = (W - 0.04 - 0.1 - 0.08) / 2
    xs = (0.07, 0.07 + bw + 0.08)

    def ranges(ax, U, col):
        for i, g in enumerate(order):
            v = U[U.group == g][col]
            ax.plot([i, i], [v.min(), v.max()], color=INDIGO_MID, lw=3.2, solid_capstyle="butt", zorder=3)
            ax.plot([i, i], [v.min(), v.max()], color=INDIGO, marker="o", ls="none", ms=3.8, mew=0, zorder=4)

    def finish(ax, ylabel):
        ax.set_xticks(range(len(order)), order)
        ax.set_xlim(-0.55, len(order) - 0.45)
        ax.grid(axis="x", visible=False)
        ax.set_ylabel(ylabel)

    y = 0.02
    for rep, badge, head, lim, ytick, ylim, plim, h in (
            ("report", "a", "Homepage scenario", 300, range(0, 101, 20), (-4, 104), (70, 8000), ha),
            ("report_full", "b", "Full scenario", 1000, range(0, 16, 5), (-0.6, 16.5), (70, 8000), hb)):
        U = pd.read_csv(DATA / rep / "burst_user.csv")
        c.panel(0.02, y, W - 0.04, h, badge, head)
        a = c.chart(xs[0], y + 0.3, bw, ch, "Failures per configuration", "", bottom=0.2)
        b = c.chart(xs[1], y + 0.3, bw, ch, "Latency per configuration", "", bottom=0.2, right=0.46)
        ranges(a, U, "fail_pct")
        a.set_ylim(*ylim)
        a.set_yticks(list(ytick))
        sla(a, 1, "SLA 1%", x=0.995 if badge == "b" else 0.5, ha="right" if badge == "b" else "center")
        ranges(b, U, "p95_med")
        b.set_yscale("log")
        b.set_ylim(*plim)
        log_axis(b.yaxis)
        sla(b, lim, f"SLA\n{lim} ms", x=1.015, va="center", dy=0)
        finish(a, "Failed requests (%)")
        finish(b, "Median p95 (ms, log)")
        if badge == "b":
            E = pd.read_csv(DATA / rep / "burst_endpoint.csv").groupby(["group", "endpoint"])[["fail_pct", "p95_med"]].median()
            y2 = y + 0.3 + ch + 0.08
            a = c.chart(xs[0], y2, bw, ch, "Failures per session step", "home and set currency: 0%", bottom=0.2)
            b = c.chart(xs[1], y2, bw, ch, "Latency per session step", "", bottom=0.2, right=0.46)
            for ax, col in ((a, "fail_pct"), (b, "p95_med")):
                for k, (ep, _, color) in enumerate(steps):
                    ax.bar(np.arange(len(order)) + (k - 2) * 0.155, [E.loc[(g, ep), col] for g in order], width=0.135,
                           color=color, zorder=3)
            a.set_ylim(0, 18.5)
            a.set_yticks(range(0, 16, 5))
            b.set_yscale("log")
            b.set_ylim(50, 9000)
            log_axis(b.yaxis)
            sla(b, 1000, "SLA\n1000 ms", x=1.015, va="center", dy=0)
            finish(a, "Failed requests (%)")
            finish(b, "Median p95 (ms, log)")
        y += h + 0.06
    c.legend(y + 0.1, [(dict(face=col, edge=col), name) for _, name, col in steps])
    c.note(W / 2, y + 0.3, "Range bars span the lowest to highest value across runs (3 runs per configuration). "
                           "S2c = Static S2 cold; PS = Pre-scale.")
    c.save("figure-5-user-side-symptoms.png")


# ---------------------------------------------------------------- Figure 6: koneksi vs CPU
def fig6():
    V = pd.read_csv(DATA / "verification" / "connections.csv")
    w, h = 4.3, 2.55
    c = Canvas(h + 0.04 + 0.24, width=w)
    c.panel(0.02, 0.02, w - 0.04, h, "", "Static S3 + conntrack: 40 currencyservice pods")
    ax = c.chart(0.07, 0.32, w - 0.14, h - 0.36)
    look = {"p4-S3-conn-r1": (INDIGO, "o", "run 1"), "p4-S3-conn-r2": (ORANGE, "s", "run 2")}
    for n, d in V.groupby("frontends"):
        d = d.sort_values(["cell", "cpu_util_mean"])      # titik disebar mendatar hanya supaya tidak bertumpuk
        span = min(0.045 * (len(d) - 1), 0.41)
        for dx, (_, r) in zip(np.linspace(-span, span, len(d)), d.iterrows()):
            col, mk, _ = look[r.cell]
            ax.plot(n + dx, r.cpu_util_mean, color=col, marker=mk, ms=4.2 if mk == "o" else 3.8, ls="none", zorder=3, **MS)
        ax.annotate(f"n = {len(d)}", (n, d.cpu_util_mean.max()), xytext=(0, 6), textcoords="offset points", ha="center",
                    fontsize=6.2, style="italic", color=MUTED)
    ax.set_xlim(-0.5, 5.5)
    ax.set_ylim(-0.04, 1.02)
    ax.set_yticks(np.arange(0, 1.01, 0.2))
    ax.set_xlabel("Frontend pods connected to the currency pod")
    ax.set_ylabel("Mean CPU during the burst / limit")
    c.legend(c.h - 0.11, [(dict(color=col, marker=mk, ms=4.6, **MS), name) for col, mk, name in look.values()])
    c.save("figure-6-connections-cpu.png")


# ---------------------------------------------------------------- Figure 7 dan 8: evaluasi
# kunci kelompok di outputs/eca_eval -> nama konfigurasi di paper
NAME = {"S1": "Static S1", "S3": "Static S3", "HPA": "HPA CPU", "HPA semua": "HPA all", "PS60": "Pre-scale 60 s",
        "PS180": "Pre-scale 180 s", "Statis 1000m": "Static 1000m", "ECA": "ECA-Scaler",
        "ECA horizontal": "ECA without resize", "ECA tanpa verifikasi": "ECA without verification"}
# warna peran sama dengan panel 5 di Figure 3: baseline abu-abu, ECA-Scaler indigo, ablasi oranye
ROLE = {g: GREY for g in NAME} | {"ECA": INDIGO, "ECA horizontal": ORANGE, "ECA tanpa verifikasi": ORANGE}
SCEN = (("homepage", "a", "Homepage scenario", 300), ("full", "b", "Full scenario", 1000))


def fig7():
    R = pd.read_csv(DATA / "eca_eval" / "runs.csv")
    groups = list(NAME)
    y = np.arange(len(groups))
    ph = 2.2
    c = Canvas(2 * ph + 0.06 + 0.26)
    for k, (w, badge, head, lim) in enumerate(SCEN):
        y0 = 0.02 + k * (ph + 0.06)
        c.panel(0.02, y0, W - 0.04, ph, badge, head)
        wa, wb = 3.5, W - 0.04 - 0.1 - 0.08 - 3.5
        a = c.chart(0.07, y0 + 0.3, wa, ph - 0.36, "Failures", "median, with range across runs", sub_right=True, left=1.22, right=0.14)
        b = c.chart(0.07 + wa + 0.08, y0 + 0.3, wb, ph - 0.36, "Latency", "", left=0.12, right=0.16)
        g = R[R.workload == w].groupby("group")
        f, p = g.fail_pct.agg(["median", "min", "max"]).loc[groups], g.p95_med.median().loc[groups]
        col = [ROLE[x] for x in groups]
        a.barh(y, f["median"], height=0.62, color=col, zorder=3)
        for i, (lo, hi) in enumerate(zip(f["min"], f["max"])):
            if hi > lo:
                a.plot([lo, hi], [i, i], color=INK, lw=0.9, solid_capstyle="butt", zorder=4)
                a.plot([lo, hi], [i, i], color=INK, ls="none", marker="|", ms=3.4, mew=0.9, zorder=4)
        b.barh(y, p, height=0.62, color=col, zorder=3)
        b.set_xscale("log")
        b.set_xlim(20, 9000)
        log_axis(b.xaxis)
        a.set_xlim(0, 100 if w == "homepage" else 25)
        for ax, v, t in ((a, 1, "SLA 1%"), (b, lim, f"SLA {lim} ms")):
            ax.axvline(v, color=INK, lw=0.8, ls=(0, (3.5, 2.5)), zorder=5)
            ax.annotate(t, (v, 1), xycoords=ax.get_xaxis_transform(), xytext=(0, 2), textcoords="offset points",
                        ha="center", va="bottom", fontsize=6.2, style="italic", color=MUTED)
            ax.set_ylim(len(groups) - 0.45, -0.55)
            ax.grid(axis="y", visible=False)
        a.set_yticks(y, [NAME[x] for x in groups])
        a.get_yticklabels()[groups.index("ECA")].set(fontweight=600)
        b.set_yticks(y, [])
        a.set_xlabel("Failed requests (%)")
        b.set_xlabel("Median p95 (ms, log)")
    c.legend(c.h - 0.12, [(dict(face=x, edge=x), n) for x, n in ((GREY, "Baselines"), (INDIGO, "ECA-Scaler"), (ORANGE, "Ablations"))])
    c.save("figure-7-evaluation-failures-p95.png")


def fig8():
    R = pd.read_csv(DATA / "eca_eval" / "runs.csv")
    dark = "#5b6172"
    edge = dict(markeredgecolor="white", markeredgewidth=0.5)
    hollow = dict(markerfacecolor="white", markeredgewidth=0.9)
    look = {"S1": dict(color=dark, marker="o", ms=4.4, **edge), "S3": dict(color=dark, marker="s", ms=4.2, **edge),
            "PS60": dict(color=dark, marker="s", ms=3.8, markeredgecolor=dark, **hollow),
            "HPA": dict(color=dark, marker="v", ms=5, **edge),
            "HPA semua": dict(color=dark, marker="v", ms=4.3, markeredgecolor=dark, **hollow),
            "Statis 1000m": dict(color=dark, marker="^", ms=5, **edge),
            "ECA": dict(color=INDIGO, marker="D", ms=5, **edge),
            "ECA horizontal": dict(color=ORANGE, marker="o", ms=4.6, **edge),
            "ECA tanpa verifikasi": dict(color=ORANGE, marker="o", ms=4, markeredgecolor=ORANGE, **hollow)}
    ph = 2.35
    c = Canvas(0.02 + ph + 0.48)
    pw = (W - 0.04 - 0.06) / 2
    for k, (w, badge, head, lim) in enumerate(SCEN):
        x0 = 0.02 + k * (pw + 0.06)
        c.panel(x0, 0.02, pw, ph, badge, f"{head} (SLA p95 < {lim} ms)")
        ax = c.chart(x0 + 0.05, 0.32, pw - 0.1, ph - 0.36, left=0.4, right=0.12)
        for g, st in look.items():
            v = R[(R.workload == w) & (R.group == g)]
            ax.plot(v.cost_core_s, v.slo_seconds, ls="none", clip_on=False, zorder=5 if g == "ECA" else 4 if "ECA" in g else 3, **st)
        ax.set_xlim(300, 1950)
        ax.set_xticks(range(400, 1801, 200))
        ax.set_ylim(-2, 63)
        ax.set_yticks(range(0, 61, 10))
        ax.set_xlabel("Cost: CPU limit (core-seconds)")
        ax.set_ylabel("Burst seconds within the SLA (of 60)")
    rows = (("S1", "S3", "Statis 1000m", "PS60", "HPA", "HPA semua"), ("ECA", "ECA horizontal", "ECA tanpa verifikasi"))
    for i, row in enumerate(rows):
        c.legend(ph + 0.17 + 0.2 * i, [(look[g], NAME[g]) for g in row], gap=0.2)
    c.save("figure-8-cost-sla-seconds.png")


# ---------------------------------------------------------------- Figure 9: satu run ECA-Scaler
def fig9():
    R = pd.read_csv(DATA / "eca_eval" / "runs.csv")
    run = R[(R.workload == "full") & (R.group == "ECA")].sort_values("fail_pct").iloc[2].experiment_id   # median 5 run
    bs = int(json.loads((RESULTS / run / "cell.json").read_text())["burst_start"])
    wl = pd.read_csv(RESULTS / run / "workload.csv")
    t0 = wl.timestamp_epoch.iloc[0] - wl.elapsed_s.iloc[0] + 1
    wl["t"] = wl.elapsed_s.round() - bs
    st = pd.read_csv(RESULTS / run / "eca" / "state.csv")
    st["tt"] = (st.t - t0 + 1) - bs
    wl, st = wl[wl.t.between(-61, 151)], st[st.tt.between(-65, 155)]
    ph, n = 1.45, 3
    c = Canvas(0.04 + n * ph + (n - 1) * 0.06 + 0.24)
    axes = []
    for k, (badge, head) in enumerate((("a", "Requests per second"), ("b", "p95 latency per second"),
                                       ("c", "Capacity set by ECA-Scaler"))):
        y0 = 0.02 + k * (ph + 0.06)
        last = k == n - 1
        c.panel(0.02, y0, W - 0.04, ph + (0.24 if last else 0), badge, head)
        axes.append(c.chart(0.07, y0 + 0.3, W - 0.14, ph - 0.36 + (0.24 if last else 0), left=0.5, right=0.16,
                            bottom=0.34 if last else 0.22))
    a, b, d = axes
    a.plot(wl.t, wl.success, color=INDIGO, lw=1.2, label="successful")
    a.plot(wl.t, wl.failed, color=ORANGE, lw=1.4, label="failed")
    a.set_ylim(-30, 1060)
    a.set_yticks(range(0, 801, 200))
    a.set_ylabel("Requests/s")
    a.legend(loc="upper right", ncol=2, borderaxespad=0.1, handlelength=1.6, columnspacing=1.4)
    b.plot(wl.t, wl.p95_latency_ms, color=INDIGO, lw=1.2)
    b.set_yscale("log")
    b.set_ylim(35, 9000)
    log_axis(b.yaxis)
    sla(b, 1000, "SLA 1000 ms", x=0.005)
    b.set_ylabel("p95 (ms, log)")
    for s, col, ls in (("recommendationservice", ORANGE, "-"), ("currencyservice", INDIGO, "-"),
                       ("productcatalogservice", TEAL, "-"), ("frontend", GREY, "-")):
        v = st[st.service == s]
        d.step(v.tt, v.replicas * v.limit, where="post", color=col, ls=ls, lw=1.5, label=s.replace("service", ""))
    d.set_ylim(0, 3.8)
    d.set_yticks(range(0, 4))
    d.set_ylabel("Replicas × limit (core)")
    d.set_xlabel("Seconds from burst start")
    d.legend(loc="upper left", ncol=4, borderaxespad=0.1, handlelength=1.6, columnspacing=1.4)
    for ax in axes:
        ax.axvspan(0, 60, color=YELLOW_SOFT, lw=0, zorder=0)
        ax.set_xlim(-60, 150)
        ax.set_xticks(range(-50, 151, 25))
    a.annotate("60 s burst", (59, 0.97), xycoords=a.get_xaxis_transform(), ha="right", va="top", fontsize=6.2, style="italic",
               color=MUTED)
    c.save("figure-9-eca-scaler-run.png")
    print("run:", run)


if __name__ == "__main__":
    for f in (fig4, fig5, fig6, fig7, fig8, fig9):
        f()
