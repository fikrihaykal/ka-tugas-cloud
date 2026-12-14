"""Laporan analisis v2: Bagian 1 dan 2 untuk dua skenario workload, homepage dan full.

Jalankan report_metrics.py untuk kedua workload, verification.py, dan report_figures.py untuk kedua workload
dengan REPORT_VERSION=v2, lalu:
  REPORT_VERSION=v2 python analysis/report_build_v2.py

Versi ringkas (report_body_v2_lite.html) ikut ditulis sebagai laporan-analisis-v2-lite.html.
"""
import os

os.environ.setdefault("REPORT_VERSION", "v2")

import pandas as pd  # noqa: E402

import report_build as B  # noqa: E402  (data dan tabel homepage)
from report_build import GL, HERE, ROOT, SHORT, SVC_SHORT, heat, num, rng, table  # noqa: E402
from report_metrics import SERVICES, SLA_MS  # noqa: E402
from report_paths import DOC  # noqa: E402

RF = ROOT / "cloud-dynamics-analysis-venv" / "outputs" / "report_full"
UF = pd.read_csv(RF / "burst_user.csv")
PF = pd.read_csv(RF / "burst_platform.csv")
SF = pd.read_csv(RF / "burst_service.csv")
TF = pd.read_csv(RF / "step_levels.csv")
RRF = pd.read_csv(RF / "runs.csv")
EBF = pd.read_csv(RF / "burst_endpoint.csv")
ESF = pd.read_csv(RF / "step_endpoint.csv")
ORDER_F = [g for g in ("S1", "S2", "S2c", "S3", "HPA", "PS60", "PS180") if g in set(UF.group)]
EP = [("home", "home"), ("set_currency", "set currency"), ("product", "product"), ("add_to_cart", "add to cart"),
      ("checkout", "checkout")]
STEP_SVC = ("currencyservice", "frontend", "recommendationservice", "productcatalogservice", "cartservice", "checkoutservice")


# ---------------------------------------------------------------- tabel skenario full
def user_table_f():
    rows = []
    for g in ORDER_F:
        d = UF[UF.group == g]
        rows.append([GL[g], str(len(d)), rng(d.fail_pct, 1, "%"), rng(d.p95_med, 0), rng(d.p95_max, 0), rng(d.ok_rps_med, 0),
                     rng(d.failed_total, 0), rng(d.fail_onset, 0), rng(d.slo_seconds, 0)])
    return table(["Konfigurasi", "Run", "Gagal saat burst", "p95 burst, median per detik (ms)", "p95 maks per detik (ms)", "Request sukses/detik, median per detik",
                  "Total gagal / run", "Fail onset (s)", "Detik lolos SLA (dari 60)"], rows, cls="dense",
                 num_cols=range(1, 9), widths=["17%"] + [None] * 8)


def platform_table_f():
    rows = []
    for g in ORDER_F:
        d = PF[PF.group == g]
        rows.append([GL[g], rng(d.ingress_rps_peak, 0), rng(d.ingress_cpu_peak, 2), rng(d.ingress_p95_peak, 0),
                     rng(d.ingress_5xx_peak, 1), rng(d.pods_cpu_total_peak, 2), f"{rng(d.ready_start, 0)} → {rng(d.ready_max, 0)}"])
    return table(["Konfigurasi", "RPS ingress peak", "CPU ingress (core)", "p95 ingress (ms)", "5xx/detik peak",
                  "CPU semua pod (core)", "Pod Ready awal → maks"], rows, cls="dense", num_cols=range(1, 7), widths=["19%"] + [None] * 6)


def step_table_f():
    up = TF[TF.direction == "naik"].groupby(["setting", "rps"]).median(numeric_only=True).reset_index()
    rows = []
    for _, r in up.iterrows():
        ok = r.p95_med < SLA_MS["full"] and r.fail_pct < 1
        rows.append([r.setting, str(int(r.rps)), num(r.p95_med, 0), num(r.fail_pct, 1), num(r.ok_rps, 0)] +
                    [heat(r[f"util_{s}"]) for s in STEP_SVC] +
                    ['<span class="chip yes">Lolos</span>' if ok else '<span class="chip no">Gagal</span>'])
    return table(["Setting", "Sesi/s", "p95 (ms)", "Gagal (%)", "Req sukses/s", "currency", "frontend", "recomm.", "catalog",
                  "cart", "checkout", "SLA"], rows, cls="dense", num_cols=range(1, 11))


def step_endpoint_table_f():
    up = ESF[ESF.direction == "naik"].groupby(["setting", "rps", "endpoint"]).median(numeric_only=True).reset_index()
    rows = []
    for (s, l), d in up.groupby(["setting", "rps"]):
        cells = [s, str(int(l))]
        for ep, _ in EP:
            x = d[d.endpoint == ep]
            v = x.p95_med.iloc[0] if len(x) else None
            cells.append(f'<span class="cell {"hot" if v and v >= 2000 else "warn" if v and v >= SLA_MS["full"] else ""}">{num(v, 0)}</span>' if v else "–")
        rows.append(cells)
    return table(["Setting", "Sesi/s"] + [f"p95 {n} (ms)" for _, n in EP], rows, cls="dense", num_cols=range(1, 7))


def endpoint_burst_table_f(col, d=1, unit=""):
    med = EBF.groupby(["group", "endpoint"])[col].median()
    rows = []
    for g in ORDER_F:
        rows.append([GL[g]] + [num(med.get((g, ep)), d) + unit if (g, ep) in med.index else "–" for ep, _ in EP])
    return table(["Konfigurasi"] + [n for _, n in EP], rows, cls="dense", num_cols=range(1, 6), widths=["22%"] + [None] * 5)


def svc_pivot_f(col, fmt):
    pv = SF.pivot_table(index="service", columns="group", values=col, aggfunc="median")
    rows = [[f"<code>{SVC_SHORT[s]}</code>"] + [fmt(pv.loc[s, g]) if s in pv.index and g in pv.columns else "–" for g in ORDER_F]
            for s in SERVICES]
    return table(["Service"] + [SHORT[g] for g in ORDER_F], rows, cls="dense", num_cols=range(1, len(ORDER_F) + 1))


def busy_table_f():
    pv_b = SF.pivot_table(index="service", columns="group", values="pods_busy", aggfunc="median")
    pv_s = SF.pivot_table(index="service", columns="group", values="pods_seen", aggfunc="median")
    rows = [[f"<code>{SVC_SHORT[s]}</code>"] + [f"{num(pv_b.loc[s, g], 0)}/{num(pv_s.loc[s, g], 0)}" for g in ORDER_F]
            for s in SERVICES]
    return table(["Service"] + [SHORT[g] for g in ORDER_F], rows, cls="dense", num_cols=range(1, len(ORDER_F) + 1))


def onset_table_f(focus):
    rows = []
    for g in ORDER_F:
        f = SF[(SF.group == g) & (SF.service == focus)]
        c = SF[(SF.group == g) & (SF.service == "currencyservice")]
        u = UF[UF.group == g]
        rows.append([GL[g], rng(f.cpu_peak_pod_util, 2), rng(f.sat_onset, 0), rng(f.restarts, 0), rng(u.fail_onset, 0),
                     rng(c.cpu_peak_pod_util, 2), rng(c.sat_onset, 0)])
    short = SVC_SHORT[focus]
    return table(["Konfigurasi", f"{short} peak / limit", f"{short} saturation onset (s)", f"restart {short}", "Fail onset (s)",
                  "currency peak / limit", "currency saturation onset (s)"], rows, cls="dense", num_cols=range(1, 7),
                 widths=["19%"] + [None] * 6)


def top_service(S, g):
    """Service dengan CPU pod tersibuk / limit tertinggi (median antar run) pada kelompok g."""
    m = S[S.group == g].groupby("service").cpu_peak_pod_util.median().sort_values(ascending=False)
    return m.index[0], m.iloc[0]


def compare_table():
    rows = []
    for g in ORDER_F:
        h, f = B.U[B.U.group == g], UF[UF.group == g]
        sh, vh = top_service(B.S, g)
        sf, vf = top_service(SF, g)
        rst = SF[(SF.group == g) & (SF.service == "recommendationservice")].restarts
        rows.append([GL[g], rng(h.fail_pct, 1, "%"), rng(f.fail_pct, 1, "%"), rng(h.p95_med, 0), rng(f.p95_med, 0),
                     f"<code>{SVC_SHORT[sh]}</code> {num(vh, 2)}", f"<code>{SVC_SHORT[sf]}</code> {num(vf, 2)}", rng(rst, 0)])
    return table(["Konfigurasi", "Gagal homepage", "Gagal full", "p95 homepage (ms)", "p95 full (ms)",
                  "CPU tertinggi, homepage", "CPU tertinggi, full", "Restart recomm., full"], rows, cls="dense",
                 num_cols=[1, 2, 3, 4, 7], widths=["16%"] + [None] * 7)


PHASE_NO = {"f0": "0", "f4": "4", "e": "5"}   # fase skenario full memakai nomor yang sama dengan homepage
F4_LABEL = {"control": GL["S1k"], "rec1000m": "Intervention recommendation 1000m"}


def runs_appendix_f():
    rows = []
    d = RRF[RRF.phase.astype(str) != "e"]
    for _, r in d.sort_values(["phase", "cell"], key=lambda s: s.astype(str).map(lambda x: PHASE_NO.get(x, x))).iterrows():
        ph = str(r.phase)
        if isinstance(r.group, str):
            what = GL[r.group]
        elif ph == "1":
            what = f"Step load setting {r.setting}"
        elif ph == "f4":
            what = F4_LABEL[r.variant]
        else:
            what = "Pendahuluan smoke dan probe"
        rows.append([PHASE_NO.get(ph, ph), f"<code>{r.cell}</code>", what, f"<code>{r.experiment_id}</code>"])
    return table(["Fase", "Kode run", "Konfigurasi", "Experiment ID (folder results/)"], rows, cls="dense")


EVAL_LABEL = {"S1 kontrol": GL["S1k"], "ECA": "ECA-Scaler", "ECA horizontal": "ECA without resize",
              "ECA tanpa verifikasi": "ECA without verification", "HPA semua": "HPA all", "Statis 1000m": "Static 1000m"}


def runs_appendix_eval():
    E = pd.read_csv(ROOT / "cloud-dynamics-analysis-venv" / "outputs" / "eca_eval" / "runs.csv")
    E = E[E.cell.str.startswith("e-")].sort_values(["workload", "group", "cell"], ascending=[False, True, True])
    rows = [[r.workload, f"<code>{r.cell}</code>", EVAL_LABEL[r.group], f"<code>{r.experiment_id}</code>"] for _, r in E.iterrows()]
    return table(["Skenario", "Kode run", "Konfigurasi", "Experiment ID (folder results/)"], rows, cls="dense")


def numbers_f(focus):
    g = lambda grp, col: UF[UF.group == grp][col]  # noqa: E731
    s = lambda svc, grp: SF[(SF.service == svc) & (SF.group == grp)]  # noqa: E731
    return {
        "f_s1_fail": rng(g("S1", "fail_pct"), 1, "%"), "f_s3_fail": rng(g("S3", "fail_pct"), 1, "%"),
        "f_hpa_fail": rng(g("HPA", "fail_pct"), 1, "%"), "f_ps60_fail": rng(g("PS60", "fail_pct"), 1, "%"),
        "f_ps180_fail": rng(g("PS180", "fail_pct"), 1, "%"),
        "f_focus_peak": rng(SF[SF.service == focus].cpu_peak_pod_util, 2),
        "f_cur_peak": rng(SF[SF.service == "currencyservice"].cpu_peak_pod_util, 2),
        "f_focus_rst": rng(SF[SF.service == focus].restarts, 0),
        "f_fe_s1": rng(s("frontend", "S1").cpu_peak_pod_util, 2),
        "f_ing_cpu": rng(PF.ingress_cpu_peak, 2), "f_cpu_all": rng(PF.pods_cpu_total_peak, 2),
        "f_mem_max": num(SF.mem_peak_util.max(), 2),
    }


def main():
    focus = os.environ.get("REPORT_FOCUS", "recommendationservice")
    repl = B.homepage_replacements()
    repl.update({
        "TF_USER": user_table_f(), "TF_PLAT": platform_table_f(), "TF_STEP": step_table_f(),
        "TF_STEP_EP": step_endpoint_table_f(), "TF_EP_FAIL": endpoint_burst_table_f("fail_pct", 1, "%"),
        "TF_EP_P95": endpoint_burst_table_f("p95_med", 0), "TF_CPU_PEAK": svc_pivot_f("cpu_peak_pod_util", heat),
        "TF_CPU_BUSY": svc_pivot_f("cpu_mean_busy_util", heat), "TF_BUSY": busy_table_f(),
        "TF_CPU_CORE": svc_pivot_f("cpu_total_peak_core", lambda v: num(v, 2)),
        "TF_IMB": svc_pivot_f("imbalance", lambda v: num(v, 1)),
        "TF_RX": svc_pivot_f("rx_peak_kbs", lambda v: num(v, 0)), "TF_TX": svc_pivot_f("tx_peak_kbs", lambda v: num(v, 0)),
        "TF_MEM": svc_pivot_f("mem_peak_util", lambda v: heat(v, 0.8, 0.9)),
        "TF_RST": svc_pivot_f("restarts", lambda v: f'<span class="cell hot">{num(v, 0)}</span>' if v and v > 0 else num(v, 0)),
        "TF_ONSET": onset_table_f(focus), "T_COMPARE": compare_table(), "TF_RUNS": runs_appendix_f(), "TE_RUNS": runs_appendix_eval(),
        **numbers_f(focus),
    })
    full = (HERE / "report_body_v2.html").read_text()
    start = full.index('<figure class="diagram">')
    repl["FIG_ARCH"] = full[start:full.index("</figure>", start) + len("</figure>")]
    DOC.parent.mkdir(parents=True, exist_ok=True)
    for src, doc, name in (("report_body_v2.html", DOC, "Laporan Analisis v2"),
                           ("report_body_v2_lite.html", DOC.with_name(DOC.stem + "-lite.html"), "Laporan Analisis v2 Lite")):
        body = B.fill((HERE / src).read_text(), repl)
        doc.write_text(B.page(body).replace("<title>Laporan Tugas 1</title>", f"<title>{name}</title>"))
        print("tulis", doc)


if __name__ == "__main__":
    main()
