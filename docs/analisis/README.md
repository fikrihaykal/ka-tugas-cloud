# Analisis

Laporan analisis eksperimen Online Boutique. Analisis ini dipakai bersama oleh Tugas 1 dan tugas lanjutan, sehingga berada di luar folder tugas. Setiap versi punya folder sendiri dan tidak ditimpa oleh versi berikutnya.

| Versi | Tanggal | Isi | Dipakai untuk |
|---|---|---|---|
| [v1](v1/laporan-analisis-v1.pdf) | 1 Desember 2026 | 35 run (fase 0–4, workload halaman utama): environment, penelusuran akar masalah 8 langkah, bottleneck `currencyservice`, koneksi gRPC menetap, rancangan ECA-Scaler | Tugas 1 |
| [v2](v2/laporan-analisis-v2.pdf) | 13 Desember 2026 | 64 run: 35 run homepage (sama dengan v1) dan 29 run skenario full sampai checkout. Bagian 1 dan 2 saja: penelusuran homepage (bottleneck `currencyservice`), penelusuran full (bottleneck berpindah ke `recommendationservice` 1 pod yang gagal health check dan restart), perbandingan kedua skenario | Tugas 1, dasar Tugas 2 |

Isi satu folder versi:

| File | Isi |
|---|---|
| `laporan-analisis-<versi>.pdf` | Laporan untuk dibaca atau dikumpulkan |
| `laporan-analisis-<versi>.html` | Sumber PDF, dibangun oleh skrip |
| `figures/` | Gambar yang dipakai laporan versi tersebut |

## Membuat versi baru

Jalankan dari `kubernetes/research/cloud-dynamics-analysis-venv`, dengan `REPORT_VERSION` diisi versi baru. Folder versi lama tidak disentuh.

```sh
export REPORT_VERSION=v2
.venv/bin/python analysis/report_metrics.py    # tabel metrik dari results/
.venv/bin/python analysis/verification.py      # tabel fase 4
.venv/bin/python analysis/report_figures.py    # gambar ke docs/analisis/v2/figures/
.venv/bin/python analysis/report_build.py      # docs/analisis/v2/laporan-analisis-v2.html
.venv/bin/python analysis/render_pdf.py ../../../docs/analisis/v2/laporan-analisis-v2.html
```

Untuk v2 (dua skenario), jalankan juga `report_metrics.py` dan `report_figures.py` dengan `REPORT_WORKLOAD=full`, lalu bangun dengan `report_build_v2.py` (narasi di `analysis/report_body_v2.html`). Gambar skenario full diberi akhiran `-full`.

Lalu tambahkan satu baris ke tabel versi di atas. Narasi laporan ada di `analysis/report_body.html` dan gayanya di `analysis/report_style.css`. Tanpa `REPORT_VERSION`, skrip membangun ulang `v1`.
