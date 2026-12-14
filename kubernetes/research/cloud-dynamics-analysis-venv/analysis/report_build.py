"""Membangun laporan lengkap Tugas 1 (HTML) dari tabel di outputs/report dan outputs/verification.

Jalankan report_metrics.py dan verification.py lebih dulu, lalu:
  python analysis/report_build.py
  python analysis/render_pdf.py ../../../docs/analisis/<versi>/laporan-analisis-<versi>.html

Versi output dipilih lewat REPORT_VERSION (lihat report_paths.py).
"""
import csv
import html
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = ROOT.parents[1]
REP = ROOT / "cloud-dynamics-analysis-venv" / "outputs" / "report"
VER = ROOT / "cloud-dynamics-analysis-venv" / "outputs" / "verification"
RESULTS = ROOT / "cloud-dynamics-experiments" / "results"

from report_metrics import GROUPS, SERVICES  # noqa: E402
from report_paths import DOC  # noqa: E402

GL = dict(GROUPS)
SHORT = GL   # nama konfigurasi sama di teks, tabel dan gambar
SVC_SHORT = {"currencyservice": "currency", "frontend": "frontend", "cartservice": "cart",
             "productcatalogservice": "productcatalog", "adservice": "ad", "redis-cart": "redis-cart",
             "recommendationservice": "recommendation", "checkoutservice": "checkout", "paymentservice": "payment",
             "shippingservice": "shipping", "emailservice": "email"}

U = pd.read_csv(REP / "burst_user.csv")
P = pd.read_csv(REP / "burst_platform.csv")
S = pd.read_csv(REP / "burst_service.csv")
T = pd.read_csv(REP / "step_levels.csv")
R = pd.read_csv(REP / "runs.csv")
VR = pd.read_csv(VER / "runs.csv")
VC = pd.read_csv(VER / "connections.csv")
VE = pd.read_csv(VER / "events.csv")
ORDER = [g for g, _ in GROUPS]


# ---------------------------------------------------------------- format helpers
def num(x, d=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def rng(v, d=1, unit=""):
    v = pd.Series(v).dropna()
    if v.empty:
        return "–"
    lo, hi = v.min(), v.max()
    return f"{num(lo, d)}{unit}" if abs(hi - lo) < 10 ** -d / 2 else f"{num(lo, d)}–{num(hi, d)}{unit}"


def table(head, rows, cls="", widths=None, num_cols=()):
    h = "".join(f'<th class="{"n" if i in num_cols else ""}"{f" style=\"width:{widths[i]}\"" if widths and widths[i] else ""}>{c}</th>'
                for i, c in enumerate(head))
    body = ""
    for r in rows:
        tr_cls = ""
        if isinstance(r, tuple) and len(r) == 2 and isinstance(r[1], str) and r[1].startswith("cls:"):
            r, tr_cls = r[0], r[1][4:]
        body += f'<tr class="{tr_cls}">' + "".join(
            f'<td class="{"n" if i in num_cols else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table>'


def heat(v, warn=0.7, hot=0.85):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    c = "hot" if v >= hot else ("warn" if v >= warn else "")
    return f'<span class="cell {c}">{num(v, 2)}</span>'


def svc_pivot(col, fmt, note_cols=ORDER):
    pv = S.pivot_table(index="service", columns="group", values=col, aggfunc="median")
    rows = []
    for svc in SERVICES:
        rows.append([f"<code>{SVC_SHORT[svc]}</code>"] + [fmt(pv.loc[svc, g]) if svc in pv.index and g in pv.columns else "–" for g in note_cols])
    return table(["Service"] + [SHORT[g] for g in note_cols], rows, cls="dense", num_cols=range(1, len(note_cols) + 1))


# ---------------------------------------------------------------- environment tables
def env_tables():
    comp = [
        ["Host", "WSL2 di Windows, 12 vCPU, 27 GiB RAM, Docker 29.1.3"],
        ["Cluster", "kind <code>mylab99</code>: 1 control-plane + 3 worker, Kubernetes v1.28.13, containerd 1.7.18, Debian 12"],
        ["Ingress", "ingress-nginx controller v1.9.4, host <code>online-boutique.127.0.0.1.sslip.io</code>"],
        ["Application under test", "Online Boutique v0.10.7, 11 service, namespace <code>cloud-dynamics</code>"],
        ["Workload generator", "<code>loadgen/loadgen.py</code> (Python, open-loop per detik, timeout 5 s), dijalankan di host yang sama"],
        ["Monitoring", "kube-prometheus-stack (Prometheus, Grafana, kube-state-metrics, cAdvisor), interval scrape 30 s"],
        ["Metrics collection", "<code>cloud-dynamics-metrics/scripts/collect-experiment.sh</code>: query range step 1 s untuk window run"],
        ["Penyimpanan hasil", "<code>cloud-dynamics-experiments/results/&lt;experiment-id&gt;/</code>, satu folder per run"],
        ["Orkestrasi run", "<code>plan/run_plan.py</code>: reset, warm-up, run, collect, ringkasan, dapat dilanjutkan bila terhenti"],
    ]
    t1 = table(["Komponen", "Yang dijalankan"], comp, widths=["24%", None])
    nodes = [[n, "12", "27,4 GiB", "v1.28.13"] for n in ("mylab99-control-plane", "mylab99-worker", "mylab99-worker2", "mylab99-worker3")]
    t2 = table(["Node", "vCPU", "Memory", "Kubelet"], nodes, num_cols=(1, 2))
    svc = [
        ["frontend", "Go", "HTTP", "100m / 200m", "64 / 128 Mi", "HTTP, 10 s, timeout 1 s", "Ya"],
        ["currencyservice", "Node.js", "gRPC", "100m / 200m", "64 / 128 Mi", "gRPC, 10 s, timeout 1 s", "Ya"],
        ["productcatalogservice", "Go", "gRPC", "100m / 200m", "64 / 128 Mi", "gRPC, 10 s, timeout 1 s", "Ya"],
        ["cartservice", "C#", "gRPC", "200m / 300m", "64 / 128 Mi", "gRPC, 10 s, timeout 1 s", "Ya"],
        ["redis-cart", "Redis", "TCP", "70m / 125m", "200 / 256 Mi", "TCP, 5 s, timeout 1 s", "Ya (lewat cart)"],
        ["adservice", "Java", "gRPC", "200m / 300m", "180 / 300 Mi", "gRPC, 15 s, timeout 1 s", "Ya"],
        ["recommendationservice", "Python", "gRPC", "100m / 200m", "220 / 450 Mi", "gRPC, 5 s, timeout 1 s", "Tidak"],
        ["checkoutservice", "Go", "gRPC", "100m / 200m", "64 / 128 Mi", "gRPC, 10 s, timeout 1 s", "Tidak"],
        ["paymentservice", "Node.js", "gRPC", "100m / 200m", "64 / 128 Mi", "gRPC, 10 s, timeout 1 s", "Tidak"],
        ["shippingservice", "Go", "gRPC", "100m / 200m", "64 / 128 Mi", "gRPC, 10 s, timeout 1 s", "Tidak"],
        ["emailservice", "Python", "gRPC", "100m / 200m", "64 / 128 Mi", "gRPC, 5 s, timeout 1 s", "Tidak"],
    ]
    t3 = table(["Service", "Bahasa", "Protokol", "CPU request / limit", "Memory request / limit", "Liveness probe", "Dipanggil homepage"],
               [[f"<code>{r[0]}</code>"] + r[1:] for r in svc], cls="dense")
    rep = {"S1": {"frontend": 5}, "S2": {"frontend": 8, "currencyservice": 10, "productcatalogservice": 5, "cartservice": 4, "adservice": 3},
           "S3": {"frontend": 16, "currencyservice": 20, "productcatalogservice": 10, "cartservice": 8, "adservice": 6, "redis-cart": 2}}
    rows = [[f"<code>{SVC_SHORT[s]}</code>"] + [str(rep[k].get(s, 1)) for k in ("S1", "S2", "S3")] for s in SERVICES]
    rows.append(["<b>Total pod</b>", "<b>15</b>", "<b>36</b>", "<b>67</b>"])
    t4 = table(["Service", "S1", "S2", "S3"], rows, cls="dense", num_cols=(1, 2, 3))
    return t1, t2, t3, t4


def metric_catalog():
    st = RESULTS / VR.iloc[0]["experiment_id"] / "metrics" / "collection-status.csv"
    desc = {
        "CPU_USAGE": ("Per pod", "core", "CPU saturation per service, pod tersibuk, busy pod"),
        "CPU_THROTTLED": ("Per pod", "detik/detik", "Throttling CPU (data kosong)"),
        "MEMORY_WORKING_SET": ("Per pod", "byte", "Memory saturation"),
        "NETWORK_RX": ("Per pod", "byte/detik", "Network receive per service"),
        "NETWORK_TX": ("Per pod", "byte/detik", "Network transmit per service"),
        "RESTARTS": ("Per pod", "jumlah", "Restart container"),
        "READY_PODS": ("Cluster", "pod", "Kapasitas yang siap melayani"),
        "LINKERD_REQUEST_RATE": ("Per service", "req/detik", "Tidak dipakai (Linkerd tidak terpasang)"),
        "LINKERD_SUCCESS_RATE": ("Per service", "rasio", "Tidak dipakai (Linkerd tidak terpasang)"),
        "LINKERD_LATENCY_P95": ("Per service", "ms", "Tidak dipakai (Linkerd tidak terpasang)"),
        "DESIRED_REPLICAS": ("Cluster", "pod", "Keputusan autoscaler"),
        "INGRESS_REQUEST_RATE": ("Ingress", "req/detik", "Load yang sampai ke cluster"),
        "INGRESS_5XX_RATE": ("Ingress", "req/detik", "Error sisi server"),
        "INGRESS_4XX_RATE": ("Ingress", "req/detik", "Error sisi klien"),
        "INGRESS_P95_MS": ("Ingress", "ms", "Latency di ingress"),
        "INGRESS_CPU": ("Ingress", "core", "Ingress controller saturation"),
    }
    rows = []
    with open(st) as f:
        for r in csv.DictReader(f):
            lvl, unit, use = desc.get(r["metric"], ("", "", ""))
            q = r["query"].replace('namespace="cloud-dynamics",', "").replace(
                'pod=~"(frontend|cartservice|checkoutservice|currencyservice|emailservice|paymentservice|productcatalogservice|recommendationservice|shippingservice|redis-cart|adservice).*"', "pod=~APP")
            q = q.replace(',container!="",container!="POD"', "")
            q = q.replace('dst=~"(frontend|cartservice|checkoutservice|currencyservice|emailservice|paymentservice|productcatalogservice|recommendationservice|shippingservice|redis-cart|adservice).*"', "dst=~APP")
            ok = int(r["rows"]) > 0
            rows.append([f"<code>{r['metric'].lower()}</code>", lvl, unit, f'<span class="q">{html.escape(q)}</span>',
                         '<span class="chip yes">Ada</span>' if ok else '<span class="chip no">Kosong</span>', use])
    wl = [["<code>workload</code>", "Generator", "per detik", '<span class="q">target_rps, sent, success, failed, achieved_rps, mean_latency_ms, p95_latency_ms</span>',
           '<span class="chip yes">Ada</span>', "Gejala sisi user: gagal, latency, throughput"]]
    return table(["Metrik", "Tingkat", "Satuan", "Sumber (PromQL atau kolom)", "Data", "Dipakai untuk"], wl + rows, cls="dense q-table",
                 widths=["15%", "8%", "8%", "37%", "7%", "25%"])


# ---------------------------------------------------------------- result tables
def user_table():
    rows = []
    for g in ORDER:
        d = U[U.group == g]
        rows.append([GL[g], str(len(d)), rng(d.fail_pct, 1, "%"), rng(d.p95_med, 0), rng(d.p95_max, 0), rng(d.ok_rps_med, 0),
                     rng(d.failed_total, 0), rng(d.fail_onset, 0), rng(d.slo_seconds, 0)])
    return table(["Konfigurasi", "Run", "Gagal saat burst", "p95 burst, median per detik (ms)", "p95 maks per detik (ms)", "Sukses/detik, median per detik",
                  "Total gagal / run", "Fail onset (s)", "Detik lolos SLA (dari 60)"], rows, cls="dense",
                 num_cols=range(1, 9), widths=["17%"] + [None] * 8)


def platform_table():
    rows = []
    for g in ORDER:
        d = P[P.group == g]
        rows.append([GL[g], rng(d.ingress_rps_peak, 0), rng(d.ingress_cpu_peak, 2), rng(d.ingress_p95_peak, 0), rng(d.ingress_5xx_peak, 1),
                     rng(d.pods_cpu_total_peak, 2), f"{rng(d.ready_start, 0)} → {rng(d.ready_max, 0)}"])
    return table(["Konfigurasi", "RPS ingress peak", "CPU ingress (core)", "p95 ingress (ms)", "5xx/detik peak",
                  "CPU semua pod (core)", "Pod Ready awal → maks"], rows, cls="dense", num_cols=range(1, 7), widths=["19%"] + [None] * 6)


def step_table():
    up = T[T.direction == "naik"].groupby(["setting", "rps"]).median(numeric_only=True).reset_index()
    rows = []
    for _, r in up.iterrows():
        ok = r.p95_med < 300 and r.fail_pct < 1
        cells = [r.setting, str(int(r.rps)), num(r.p95_med, 0), num(r.fail_pct, 1), num(r.ok_rps, 0)] + \
                [heat(r[f"util_{s}"]) for s in ("currencyservice", "frontend", "cartservice", "productcatalogservice", "adservice", "redis-cart")] + \
                ['<span class="chip yes">Lolos</span>' if ok else '<span class="chip no">Gagal</span>']
        rows.append(cells)
    return table(["Setting", "RPS", "p95 (ms)", "Gagal (%)", "Sukses/s", "currency", "frontend", "cart", "catalog", "ad", "redis", "SLA"],
                 rows, cls="dense", num_cols=range(1, 11))


def onset_table():
    rows = []
    for g in ORDER:
        d = S[(S.group == g) & (S.service == "currencyservice")]
        f = S[(S.group == g) & (S.service == "frontend")]
        u = U[U.group == g]
        rows.append([GL[g], rng(d.cpu_peak_pod_util, 2), rng(d.sat_onset, 0), rng(d.sat_seconds, 0), rng(u.fail_onset, 0),
                     rng(f.cpu_peak_pod_util, 2), rng(f.sat_onset, 0)])
    return table(["Konfigurasi", "currency peak / limit", "currency saturation onset (s)", "currency detik saturated", "Fail onset (s)",
                  "frontend peak / limit", "frontend saturation onset (s)"], rows, cls="dense", num_cols=range(1, 7), widths=["19%"] + [None] * 6)


def busy_table():
    pv_b = S.pivot_table(index="service", columns="group", values="pods_busy", aggfunc="median")
    pv_s = S.pivot_table(index="service", columns="group", values="pods_seen", aggfunc="median")
    rows = []
    for svc in SERVICES:
        rows.append([f"<code>{SVC_SHORT[svc]}</code>"] + [f"{num(pv_b.loc[svc, g], 0)}/{num(pv_s.loc[svc, g], 0)}" for g in ORDER])
    return table(["Service"] + [SHORT[g] for g in ORDER], rows, cls="dense", num_cols=range(1, 11))


VERIF_LABEL = {"S1 baseline": GL["S1"], "S1 kontrol": GL["S1k"], "S1 + limit 1000m": GL["S1L"], "S3 baseline": GL["S3"],
               "S3 (fase 4)": GL["S3c"]}


def verif_table():
    rows = []
    for g in ("S1 baseline", "S1 kontrol", "S1 + limit 1000m", "S3 baseline", "S3 (fase 4)"):
        d = VR[VR.group == g]
        rows.append([VERIF_LABEL[g], str(len(d)), d.currency_cpu_limit.iloc[0], rng(d.fail_burst_pct, 1, "%"), rng(d.p95_median_burst, 0),
                     rng(d.currency_core_peak, 2), f"{rng(d.currency_pods_busy, 0)} dari {rng(d.currency_pods_seen, 0)}", rng(d.currency_restarts, 0)])
    return table(["Konfigurasi", "Run", "Limit currency", "Gagal saat burst", "p95 burst, median per detik (ms)", "CPU currency peak (core)",
                  "Pod currency bekerja", "Restart currency"], rows, cls="dense", num_cols=(1, 3, 4, 5, 7))


def conn_table():
    g = VC.groupby("frontends")["cpu_util_mean"].agg(["count", "min", "max"]).reset_index()
    rows = [[str(int(r.frontends)), str(int(r["count"])), rng([r["min"], r["max"]], 3)] for _, r in g.iterrows()]
    return table(["Frontend terhubung ke pod", "Jumlah pod (2 run)", "CPU rata-rata saat burst / limit"], rows, num_cols=(1, 2))


def events_table():
    d = VE[VE.reason.isin(["Unhealthy", "Killing"])].drop_duplicates("message")
    rows = [[r.reason, html.escape(r.message), f"+{int(r.t_rel_burst)}"] for _, r in d.iterrows()]
    return table(["Reason", "Pesan event (Control S1)", "Terakhir (s setelah burst)"], rows, num_cols=(2,), widths=["14%", None, "18%"])


def conn_svg(cell="p4-S3-conn-r2"):
    """Peta koneksi frontend → pod currency pada detik burst mulai, dari snapshot conntrack satu run S3."""
    eid = R[R.cell == cell].iloc[0].experiment_id
    run = RESULTS / eid
    items = json.loads((run / "pods-end.json").read_text())["items"]
    ip2pod = {p["status"].get("podIP"): p["metadata"]["name"] for p in items}
    born = {p["metadata"]["name"]: p["metadata"]["creationTimestamp"] for p in items}
    con = pd.read_csv(run / "currency-connections.csv")
    start = json.loads((run / "metadata.json").read_text())["measurement_start_epoch"] + 120
    snap = min(con.epoch.unique(), key=lambda e: abs(e - start))
    con = con[con.epoch == snap]
    edges = [(ip2pod[r.src_ip], ip2pod[r.dst_pod_ip]) for _, r in con.iterrows()]
    fes = sorted({f for f, _ in edges}, key=lambda n: (born[n], n))
    load = VC[VC.cell == cell].set_index("pod")["cpu_util_mean"]
    curs = sorted(load.index, key=lambda n: (-sum(1 for _, c in edges if c == n), born[n], n))
    scale_up = sorted(born[c] for c in curs)[1]              # pod currency baru pertama = waktu scale-up ke S3
    fy = {f: 46 + i * 24 for i, f in enumerate(fes)}
    cy = {c: 44 + i * 19.3 for i, c in enumerate(curs)}
    old_fe = {f for f in fes if born[f] < scale_up}
    s = ['<svg viewBox="0 0 720 440" xmlns="http://www.w3.org/2000/svg" font-family="Inter" font-size="9">',
         '<text x="40" y="24" font-family="Space Grotesk" font-weight="600" font-size="11" fill="#0b1033">16 pod frontend</text>',
         '<text x="500" y="24" font-family="Space Grotesk" font-weight="600" font-size="11" fill="#0b1033">20 pod currencyservice</text>',
         '<text x="690" y="24" text-anchor="end" fill="#6b7080">CPU / limit</text>']
    for f, c in edges:
        col = "#eb6834" if f in old_fe else "#2a78d6"
        y1, y2 = fy[f] + 9, cy[c] + 7.5
        s.append(f'<path d="M190 {y1} C 340 {y1}, 350 {y2}, 500 {y2}" fill="none" stroke="{col}" stroke-width="1.6" opacity=".75"/>')
    for f in fes:
        col, fill = ("#eb6834", "#fff2e3") if f in old_fe else ("#2a78d6", "#eaf1fe")
        s.append(f'<rect x="40" y="{fy[f]}" width="150" height="18" rx="5" fill="{fill}" stroke="{col}" stroke-width="1"/>'
                 f'<text x="48" y="{fy[f] + 12.5}" fill="#0b1033">frontend-…{f[-5:]}</text>')
    for c in curs:
        n = sum(1 for _, x in edges if x == c)
        busy = n > 0
        fill, stroke, dash = ("#eaf1fe", "#2a78d6", "") if busy else ("#f5f6f9", "#b8bcc8", ' stroke-dasharray="3 2"')
        tag = f"{n} koneksi" if busy else "menganggur"
        s.append(f'<rect x="500" y="{cy[c]}" width="150" height="15" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1"{dash}/>'
                 f'<text x="507" y="{cy[c] + 10.8}" fill="{"#0b1033" if busy else "#6b7080"}">currency-…{c[-5:]}</text>'
                 f'<text x="645" y="{cy[c] + 10.8}" text-anchor="end" fill="#6b7080" font-size="8">{tag}</text>'
                 f'<text x="690" y="{cy[c] + 10.8}" text-anchor="end" fill="#0b1033" font-weight="{600 if load[c] > 0.5 else 400}">{num(load[c], 2)}</text>')
    s.append('<g font-size="8.5" fill="#3d4257"><rect x="40" y="428" width="10" height="8" rx="2" fill="#fff2e3" stroke="#eb6834"/>'
             '<text x="55" y="435">frontend yang sudah ada sebelum scale-up ke S3</text>'
             '<rect x="290" y="428" width="10" height="8" rx="2" fill="#eaf1fe" stroke="#2a78d6"/>'
             '<text x="305" y="435">frontend baru</text>'
             '<rect x="400" y="428" width="10" height="8" rx="2" fill="#f5f6f9" stroke="#b8bcc8" stroke-dasharray="3 2"/>'
             '<text x="415" y="435">pod currency tanpa koneksi</text></g></svg>')
    n_old = len(old_fe)
    return "".join(s), n_old, sum(1 for c in curs if any(x == c for _, x in edges))


def runs_appendix():
    label = {**GL, None: ""}
    rows = []
    for _, r in R.sort_values(["phase", "cell"]).iterrows():
        what = label.get(r.group) if isinstance(r.group, str) else ("Step load setting " + str(r.setting) if r.phase == 1 else "Pendahuluan flash sale " + str(r.get("profile") or ""))
        rows.append([str(int(r.phase)), f"<code>{r.cell}</code>", what, f"<code>{r.experiment_id}</code>"])
    return table(["Fase", "Kode run", "Konfigurasi", "Experiment ID (folder results/)"], rows, cls="dense")


# ---------------------------------------------------------------- numbers used in prose
def med(df, g, col):
    return df[df.group == g][col].median()


N = {
    "s1_fail": rng(U[U.group == "S1"].fail_pct, 1, "%"), "hpa_fail": rng(U[U.group == "HPA"].fail_pct, 1, "%"),
    "ing_cpu": rng(P.ingress_cpu_peak, 2), "cpu_all": rng(P.pods_cpu_total_peak, 2), "cpu_s1": rng(P[P.group == "S1"].pods_cpu_total_peak, 2),
    "cur_peak": rng(S[(S.service == "currencyservice") & ~S.group.isin(["S1L"])].cpu_peak_pod_util, 2),
    "fe_s1": rng(S[(S.service == "frontend") & (S.group == "S1")].cpu_peak_pod_util, 2),
    "fe_s1l": rng(S[(S.service == "frontend") & (S.group == "S1L")].cpu_peak_pod_util, 2),
    "fe_s1l_on": rng(S[(S.service == "frontend") & (S.group == "S1L")].sat_onset, 0),
    "mem_max": num(S.mem_peak_util.max(), 2),
    "cur_runs_sat": int(((S.service == "currencyservice") & (S.cpu_peak_pod_util >= 0.95) & (S.group != "S1L")).sum()),
    "cur_runs": int(((S.service == "currencyservice") & (S.group != "S1L")).sum()),
}


def keep_together(body, max_rows=24):
    """Caption, legend dan tabel pendek dijaga di satu halaman; tabel pendek tanpa caption tidak dipotong."""
    import re

    def wrap(m):
        rows = m.group(2).count("<tr")
        if "q-table" in m.group(2):
            return m.group(0)
        return f'<div class="tblk">{m.group(1)}{m.group(2)}</div>' if rows <= max_rows else m.group(0)
    body = re.sub(r'(<p class="cap">.*?</p>\s*(?:<p class="legend">.*?</p>\s*)?)(<table.*?</table>)', wrap, body, flags=re.S)
    return re.sub(r'<table class="([^"]*)"((?:(?!</table>).)*?</table>)',
                  lambda m: m.group(0) if m.group(0).count("<tr") > max_rows or "q-table" in m.group(1) else f'<table class="{m.group(1)} keep"{m.group(2)}',
                  body, flags=re.S)


CSS = (HERE / "report_style.css").read_text()


def page(body):
    return f"""<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><title>Laporan Tugas 1</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>{body}</body></html>"""


def homepage_replacements():
    """Placeholder tabel dan angka skenario homepage, dipakai juga oleh report_build_v2.py."""
    global CONN
    CONN = conn_svg()
    t_env, t_node, t_svc, t_rep = env_tables()
    return {
        "T_ENV": t_env, "T_NODE": t_node, "T_SVC": t_svc, "T_REP": t_rep, "T_METRIC": metric_catalog(),
        "T_USER": user_table(), "T_PLAT": platform_table(), "T_STEP": step_table(), "T_ONSET": onset_table(),
        "T_CPU_PEAK": svc_pivot("cpu_peak_pod_util", heat),
        "T_CPU_BUSY": svc_pivot("cpu_mean_busy_util", heat),
        "T_CPU_CORE": svc_pivot("cpu_total_peak_core", lambda v: num(v, 2)),
        "T_BUSY": busy_table(),
        "T_IMB": svc_pivot("imbalance", lambda v: num(v, 1)),
        "T_MEM": svc_pivot("mem_peak_util", lambda v: heat(v, 0.8, 0.9)),
        "T_RX": svc_pivot("rx_peak_kbs", lambda v: num(v, 0)),
        "T_TX": svc_pivot("tx_peak_kbs", lambda v: num(v, 0)),
        "T_RST": svc_pivot("restarts", lambda v: f'<span class="cell hot">{num(v, 0)}</span>' if v and v > 0 else num(v, 0)),
        "FIG_CONN": CONN[0], "conn_old": str(CONN[1]), "conn_used": str(CONN[2]),
        "T_VERIF": verif_table(), "T_CONN": conn_table(), "T_EVENTS": events_table(), "T_RUNS": runs_appendix(),
        **{k: str(v) for k, v in N.items()},
    }


def fill(body, repl):
    for k, v in repl.items():
        body = body.replace("{{" + k + "}}", v)
    assert "{{" not in body, body[body.index("{{"): body.index("{{") + 40]
    return keep_together(body)


def main():
    body = fill((HERE / "report_body.html").read_text(), homepage_replacements())
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text(page(body))
    print("tulis", DOC)


if __name__ == "__main__":
    main()
