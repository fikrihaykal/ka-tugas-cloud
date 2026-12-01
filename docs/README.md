# Dokumentasi

| Path | Isi |
|---|---|
| [images/](images/) | Diagram yang dipakai [README root](../README.md) (Modul 1–6) |
| [tugas-1/panduan.md](tugas-1/panduan.md) | Cara menjalankan Tugas 1: cluster, monitoring, toko, beban, collect |
| [tugas-1/rencana-riset.md](tugas-1/rencana-riset.md) | Tujuan, fenomena yang ditemukan, pertanyaan riset, rencana percobaan |
| [tugas-1/soal.pdf](tugas-1/soal.pdf) | Soal Tugas 1 |
| [tugas-1/infrastruktur.drawio](tugas-1/infrastruktur.drawio) | Diagram infrastruktur (buka dengan draw.io) |
| [tugas-1/analisis/](tugas-1/analisis/) | Laporan analisis (HTML dan PDF) dengan grafik di `figures/` |

Laporan analisis: satu dokumen, [tugas-1/analisis/07-laporan-tugas-1-lengkap.pdf](tugas-1/analisis/07-laporan-tugas-1-lengkap.pdf) (HTML di sebelahnya). Isinya urut mengikuti soal: Bagian 1 environment dan katalog metrik, Bagian 2 penelusuran akar masalah 8 langkah dengan tabel metrik per service untuk 35 run, Bagian 3 research problem dan rancangan ECA-Scaler, Bagian 4 rencana slide dan batasan, Lampiran A daftar run, Lampiran B eksplorasi awal 26–29 Oktober. Laporan ini menggantikan laporan 01–06 sebelumnya (ada di riwayat git).

Membangun ulang laporan (dari `kubernetes/research/cloud-dynamics-analysis-venv`):

```sh
.venv/bin/python analysis/report_metrics.py   # tabel metrik dari results/
.venv/bin/python analysis/verification.py     # tabel fase 4
.venv/bin/python analysis/report_figures.py   # gambar di docs/tugas-1/analisis/figures/
.venv/bin/python analysis/report_build.py     # HTML
.venv/bin/python analysis/render_pdf.py ../../../docs/tugas-1/analisis/07-laporan-tugas-1-lengkap.html
```
