# Rancangan ECA-Scaler

Dokumen ini berisi rancangan controller ECA-Scaler (Effective-Capacity-Aware Scaler) yang akan dipakai sebagai kontribusi metode pada Tugas 2. Rancangan ini merupakan revisi dari Bagian 3 laporan analisis v2. Setiap keputusan desain diuji terlebih dahulu secara offline pada 48 run burst yang sudah ada (27 run skenario homepage dan 21 run skenario full), serta pada 4 run verifikasi baru (fase f4, sub bab 3.7). Script analisis offline berada di scratchpad sesi dan akan dipindahkan ke `analysis/eca_offline.py` ketika rancangan disetujui.

## 1. Ringkasan keputusan

Berikut merupakan perubahan dari rancangan pada laporan v2 beserta alasannya yang ditunjukkan pada Tabel 1.

**Tabel 1.** Perubahan rancangan dari laporan v2

| Bagian | Laporan v2 | Rancangan ini | Alasan dari data |
|---|---|---|---|
| Mekanisme 1 | Prediksi laju 30 detik ke depan dari kemiringan laju | Estimasi kebutuhan dari laju saat ini, tanpa proyeksi | Burst berbentuk step instan, sehingga kemiringan laju tidak memberi waktu lebih awal (sub bab 3.6) |
| Kapasitas efektif | Jumlah pod dengan CPU > 0,10 × limit | Limit dibagi bagian beban pod tersibuk | Pod idle currency berada di sekitar 0,09 × limit, sehingga ambang absolut menghasilkan alarm palsu (sub bab 3.4) |
| Lokalisasi | Hanya service dengan tekanan tertinggi | Semua service dengan tekanan > θ | Pada S1 skenario full, currency dan recommendation sama-sama jenuh (sub bab 3.3) |
| Aksi | Hanya tambah pod service bottleneck | Pilih aksi termurah dari tiga pilihan, yaitu tambah limit, tambah pod server atau tambah pod klien, berdasarkan model koneksi | Dengan koneksi gRPC yang menetap, tambah pod saja membutuhkan 20–31 pod currency (sub bab 3.5) |
| Penyeimbangan ulang | Rotasi pod klien tertua | Kuras pod server terpanas | Hasilnya setara dengan rotasi semua klien, tetapi koneksi yang terganggu lebih sedikit (sub bab 3.5) |
| Jembatan (rate limit) | Mekanisme inti | Dikeluarkan dari inti, menjadi pekerjaan lanjutan | Rate limit ingress-nginx bersifat per IP dan request yang ditolak tetap dihitung gagal, sehingga tidak dapat menurunkan persentase gagal pada burst step |
| Sinyal CPU | Ambang 0,85 dari CPU rate 1 menit | CPU dipakai untuk belajar biaya dan mengukur bagian beban, bukan untuk mendeteksi jenuh | CPU recommendation tidak pernah melewati 0,78 walaupun p95 sudah 2,4 detik (sub bab 3.2) |

## 2. Fenomena yang ditangani

Rancangan ini menangani empat bagian fenomena pada laporan v2 sub bab 2.1, yaitu sebagai berikut.

1. Kapasitas dibatasi oleh satu service, dan letaknya berpindah mengikuti pola beban.
2. Kejenuhan berubah menjadi kegagalan total karena health check.
3. Pod tambahan tidak sama dengan kapasitas tambahan karena koneksi gRPC yang menetap.
4. Autoscaler menambah pod di tempat dan waktu yang salah.

Perlu diketahui bahwa perubahan setelan saja, misalnya menaikkan limit secara statis, memasang headless service dengan load balancing di sisi klien, atau memperpanjang timeout probe, tidak dihitung sebagai kontribusi. Setelan tersebut dipakai sebagai pembanding pada evaluasi.

## 3. Bukti offline yang mendasari rancangan

### 3.1 Biaya CPU per request bersifat linier dan stabil

Biaya CPU per satuan beban dihitung dari step load pada tahap yang belum jenuh. Hasilnya ditunjukkan pada Tabel 2.

**Tabel 2.** Biaya CPU per satuan beban pada tahap step load yang belum jenuh (milicore, median 2 run)

| Service | Skenario | S1 | S2 | S3 |
|---|---|---|---|---|
| currency | homepage, per RPS | 4,0–4,5 | 4,4–4,9 | 5,5–8,0 |
| currency | full, per sesi/s | 8,8–10,1 | 10,6–12,1 | 12,7–14,7 |
| recommendation | full, per sesi/s | 5,5–7,5 | 5,6–6,6 | 5,8–6,6 |
| recommendation | homepage, per RPS | sekitar 0 | sekitar 0 | sekitar 0 |

Dapat dilihat bahwa biaya per satuan beban cenderung tetap pada tahap yang belum jenuh, sehingga model linier sudah cukup. Biaya sedikit naik dengan jumlah pod (overhead per pod), dan biaya recommendation per request sangat bergantung pada pola beban. Oleh karena itu, biaya dipelajari secara online per service dan bukan ditetapkan sekali.

### 3.2 CPU rate 1 menit tidak dapat memperlihatkan kebutuhan

Pada step load skenario full, CPU pod recommendation tersibuk hanya 0,66–0,78 dari limit pada 20 sampai dengan 60 sesi/s, padahal p95 halaman produk sudah 2,4 detik pada 40 sesi/s. Hal ini dikarenakan CPU tertahan di limit, pod berulang kali di-restart dan rate 1 menit merata-ratakan waktu restart. Dengan begitu, ambang CPU seperti yang dipakai HPA tidak akan pernah menandai recommendation sebagai jenuh. Kebutuhan sebenarnya hanya dapat dilihat dari laju request dikali biaya per request.

### 3.3 Lokalisasi dari tekanan per service

Aturan lokalisasi diputar ulang (replay) pada setiap run burst dengan data Prometheus yang sama dengan yang akan dibaca controller, setiap 2 detik dari 80 detik sebelum burst sampai 60 detik setelah burst. Ringkasan hasilnya ditunjukkan pada Tabel 3.

**Tabel 3.** Hasil replay lokalisasi dengan belajar biaya online

| Skenario | Run | Benar | Catatan |
|---|---|---|---|
| homepage | 27 | 27 | currency pada semua kelompok, frontend pada S1+L (bottleneck yang berpindah) |
| full | 21 | 21 | recommendation masuk himpunan bottleneck pada semua run, currency ikut masuk karena pod tersibuknya 0,82–0,93 |
| homepage, recommendation | 27 | 27 | tekanan recommendation sekitar 0,05, tidak pernah ditandai |

Versi dengan biaya yang dibekukan dari window sebelum burst salah pada 3 run homepage dan 2 run full (adservice dan productcatalog setelah pre-scale). Kesalahan tersebut hilang dengan belajar online. Waktu deteksi recommendation pada skenario full adalah +0 sampai +8 detik, sedangkan kegagalan pertama +12 sampai +13 detik.

### 3.4 Bagian beban pod tersibuk mengikuti model koneksi acak

Jika k pod klien masing-masing memegang satu koneksi gRPC yang dipasang acak oleh kube-proxy ke n pod server, maka bagian beban pod tersibuk adalah nilai harapan isi bin terbesar dibagi k (balls into bins). Model ini dibandingkan dengan bagian beban yang terukur, yang ditunjukkan pada Tabel 4.

**Tabel 4.** Bagian beban pod tersibuk, terukur dibanding model (median antar run, window +20 sampai +60 detik)

| Service | Kelompok | k frontend | n pod | Terukur | Model | Seragam (1/n) |
|---|---|---|---|---|---|---|
| currency | S2 homepage | 8 | 10 | 0,22–0,40 | 0,30 | 0,10 |
| currency | S3 homepage | 16 | 20 | 0,17–0,23 | 0,18 | 0,05 |
| currency | S2 full | 8 | 10 | 0,24–0,25 | 0,30 | 0,10 |
| ad | S3 homepage | 16 | 6 | 0,23–0,30 | 0,31 | 0,17 |
| ad | PS60 homepage | 16 | 6 | 0,88 | 0,30 | 0,17 |
| currency | HPA full | 15 | 7 | 0,51 | 0,28 | 0,14 |

Dapat dilihat bahwa pada setting statis, model koneksi acak cocok dengan data, sedangkan asumsi pembagian seragam yang dipakai HPA meleset 2 sampai 4 kali. Pada kelompok yang di-scale secara dinamis (PS60, HPA), bagian beban jauh di atas model karena klien masih terhubung ke pod lama. Hal ini menjadi dasar mekanisme verifikasi, yaitu membandingkan bagian beban terukur dengan model setelah scale-out.

### 3.5 Kebutuhan pod di bawah koneksi yang menetap

Dengan model pada sub bab 3.4, dapat dihitung jumlah pod server n yang dibutuhkan supaya pod tersibuk tidak melewati u* = 0,7 dari limit 200m pada persentil 90. Hasilnya ditunjukkan pada Tabel 5.

**Tabel 5.** Jumlah pod server minimum menurut jumlah pod klien (limit 200m, u* = 0,7, persentil 90)

| Kebutuhan | k = 5 | k = 10 | k = 16 | k = 24 | k = 32 |
|---|---|---|---|---|---|
| recommendation full 60 sesi/s (0,42 core) | > 40 | 12 | 8 | 6 | 6 |
| currency full 60 sesi/s (0,75 core) | > 40 | > 40 | > 40 | 22 | 20 |
| currency homepage 200 RPS (0,96 core) | > 40 | > 40 | > 40 | > 40 | 31 |

Dapat dilihat bahwa dengan klien yang sedikit, menambah pod server saja tidak akan pernah cukup, karena bagian beban pod tersibuk tidak bisa turun di bawah 1/k. Sedangkan menaikkan limit per pod langsung menambah kapasitas pod yang sudah menerima koneksi. Hal ini sejalan dengan fase 4, di mana limit currency 1000m pada 1 pod menghilangkan seluruh kegagalan. Selain itu, rotasi klien maupun pengurasan pod server hanya mengacak ulang koneksi. Hasil terbaik yang dapat dicapai keduanya sama dengan pemasangan acak, sehingga penyeimbangan ulang hanya berguna untuk memperbaiki koneksi yang tertinggal di pod lama setelah scale-out.

**Tabel 6.** Simulasi penyeimbangan ulang (rata-rata bagian beban pod tersibuk / koneksi terganggu)

| k, n, pod lama | Tanpa | Rotasi semua klien | Kuras pod terpanas 1× | 2× | 3× |
|---|---|---|---|---|---|
| 16, 20, 4 | 0,39 / 0 | 0,17 / 16 | 0,31 / 6 | 0,25 / 11 | 0,20 / 15 |
| 8, 10, 2 | 0,64 / 0 | 0,30 / 8 | 0,45 / 5 | 0,31 / 9 | 0,29 / 11 |
| 16, 5, 1 | 1,00 / 0 | 0,34 / 16 | 0,38 / 16 | 0,40 / 22 | 0,42 / 29 |

### 3.6 Bentuk burst

Burst pada kedua skenario berbentuk step, yaitu dari L0 langsung ke 4 × L0 dalam satu detik. Proyeksi dari kemiringan laju tidak memberi waktu tambahan pada beban seperti ini, sehingga mekanisme prediksi diganti dengan estimasi kebutuhan saat ini. Keuntungan waktu ECA berasal dari dua hal. Yang pertama yaitu kebutuhan terlihat dari laju dalam beberapa detik, sedangkan HPA menunggu CPU rata-rata yang sudah tertahan di limit. Yang kedua adalah service yang sudah kekurangan kapasitas pada beban normal, misalnya currency pada S1, sudah ditangani sebelum burst datang.

### 3.7 Hasil fase f4 (intervensi recommendation)

Fase f4 dijalankan pada 13 Desember dengan burst full S1 (15 → 60 sesi/s). Run pertama adalah kontrol S1 dengan limit recommendation 200m, sedangkan tiga run berikutnya hanya menaikkan limit recommendation menjadi 1000m. Hasilnya ditunjukkan pada Tabel 3b dan Tabel 3c.

**Tabel 3b.** Hasil fase f4 dibanding baseline S1 full

| Kelompok | Run | Gagal saat burst | p95 median burst (ms) | CPU recommendation puncak (core) | Restart recommendation | Restart currency |
|---|---|---|---|---|---|---|
| Baseline S1 (12 Des) | 3 | 6,1–14,0% | 2.689–3.854 | 0,14–0,20 | 2 | 0 |
| Kontrol S1 | 1 | 10,9% | 3.285 | 0,17 | 6 | 0 |
| S1 + recommendation 1000m | 3 | 1,5–13,9% | 1.942–5.021 | 0,37–0,47 | 0 | 0–1 |

**Tabel 3c.** Gagal per langkah sesi saat burst (%)

| Kelompok | home | set currency | product | add to cart | checkout |
|---|---|---|---|---|---|
| Baseline S1 (median 3 run) | 0 | 0 | 17,1 | 4,9 | 8,5 |
| Kontrol S1 | 0 | 0 | 17,4 | 8,6 | 11,8 |
| S1 + recommendation 1000m | 5,3–39,3 | 4,7–44,8 | 0 | 0 | 0 |

Dari kedua tabel tersebut didapatkan tiga hal. Yang pertama yaitu run kontrol setara dengan baseline, sehingga environment masih sama. Yang kedua adalah ketika hanya limit recommendation yang dinaikkan, restart recommendation hilang dan kegagalan pada halaman produk, keranjang serta checkout menjadi 0% pada 3 dari 3 run. Hal ini membuktikan bahwa recommendation merupakan penyebab kegagalan pada halaman-halaman tersebut, melengkapi bukti fase 4 untuk currency. Yang ketiga, kegagalan tidak hilang melainkan berpindah ke halaman utama dan ganti mata uang, yaitu halaman yang memanggil currency. Currency pada S1 hanya 1 pod dengan limit 200m dan sudah di sekitar limit, sehingga setelah recommendation tidak lagi menghambat, currency menjadi bottleneck berikutnya. Persentase gagal total pun tidak turun.

Hasil ini mendukung dua keputusan rancangan. Yang pertama, controller harus menangani semua service dengan tekanan > θ dalam satu putaran, bukan hanya yang tertinggi, karena memperbaiki satu bottleneck langsung memunculkan bottleneck berikutnya. Pada replay, S1 full memang menandai currency dan recommendation sekaligus. Yang kedua, kebutuhan CPU recommendation yang tidak tertahan limit adalah 0,37–0,47 core saat puncak, sesuai dengan estimasi mekanisme 1 sebesar 0,40 core (Tabel 6b). Dengan begitu, estimasi kebutuhan dari biaya per request dikali laju dapat dipakai pada service dengan CPU yang tertahan di limit.

## 4. Rancangan

### 4.1 Lingkup dan masukan

ECA-Scaler berjalan sebagai satu proses Python di luar cluster yang membaca Prometheus HTTP API dan memanggil Kubernetes API setiap Δ = 2 detik. Masukan yang dibaca antara lain adalah sebagai berikut.

- Laju request di ingress (`nginx_ingress_controller_requests`), window 10 detik.
- CPU per pod (`container_cpu_usage_seconds_total`), window 10 detik untuk bagian beban dan 20 detik untuk biaya.
- Restart dan status Ready per pod (`kube_pod_container_status_restarts_total`, `kube_pod_status_ready`).
- Graf panggilan antar service (siapa klien dari siapa), diambil sekali dari Tabel 1.3b laporan. Graf ini statis dan dapat diganti dengan tracing ringan di luar lab.

Interval scrape Prometheus tetap 30 detik dengan rate 1 menit, sama dengan 64 run sebelumnya. Replay pada sub bab 3.3 sudah memakai data dengan resolusi tersebut, sehingga controller tidak membutuhkan scrape yang lebih cepat, dan run pembanding lama (S1, HPA CPU, pre-scale) dapat dipakai langsung. Implementasi berada di `kubernetes/research/cloud-dynamics-experiments/eca/eca_scaler.py`, sedangkan fase evaluasi dijalankan dengan `run_plan.py --phases e`.

### 4.2 Mekanisme 1, estimasi kebutuhan per service

Biaya CPU per request ingress untuk setiap service dipelajari dengan EWMA, dan hanya diperbarui ketika pod tersibuk service tersebut di bawah θ, supaya biaya tidak terbaca terlalu rendah saat CPU tertahan di limit.

```
ĉₛ ← (1 − α)·ĉₛ + α·(Σₚ cpuₛ,ₚ / λ)     hanya jika maxₚ cpuₛ,ₚ / Lₛ < θ
Dₛ = ĉₛ · λ
```

### 4.3 Mekanisme 2, kapasitas efektif dan lokalisasi

Kapasitas efektif dihitung dari bagian beban pod tersibuk, bukan dari jumlah pod. Tekanan dihitung untuk semua service di namespace, termasuk service yang tidak dipasangi HPA.

```
shareₛ = maxₚ cpuₛ,ₚ / Σₚ cpuₛ,ₚ                (window 20 s)
Eₛ = Lₛ · u* / shareₛ
Pₛ = Dₛ / Eₛ
Pₛ ← max(Pₛ, 1)   jika ada restart atau pod keluar dari Ready dalam 30 s terakhir
B = { s : Pₛ > θ }                               (semua bottleneck, diurutkan dari P tertinggi)
```

### 4.4 Mekanisme 3, pemilihan aksi berdasarkan model koneksi

Untuk setiap service b di B, dihitung tiga kandidat aksi yang membuat bagian beban pod tersibuk hasil prediksi tidak melewati u* pada persentil 90. Fungsi q90(k, n) adalah persentil 90 bagian beban pod tersibuk dari model koneksi acak, dengan k adalah jumlah pod klien b (dari graf panggilan) dan n adalah jumlah pod b.

| Aksi | Syarat | Biaya (core limit) |
|---|---|---|
| Naikkan limit per pod L' | L' = ⌈q90(k, n) · D_b / u*⌉ dibulatkan 100m, L' ≤ L_max (1000m) | n · (L' − L) |
| Tambah pod server n' | n' = min n' dengan q90(k, n') · D_b ≤ L · u*, n' ≤ n_max | (n' − n) · L |
| Tambah pod klien k' dan server n' | pasangan (k', n') termurah yang memenuhi syarat | (k' − k) · L_klien + (n' − n) · L |

Aksi dengan biaya terkecil yang memenuhi syarat dipilih. Jika tidak ada yang memenuhi, dipilih kombinasi L_max dengan n' terbesar yang diizinkan. Kenaikan limit dilakukan dengan in-place resize pada pod yang sedang berjalan (sub bab 4.8), sedangkan penambahan pod melalui Deployment. Cooldown per service adalah 30 detik untuk naik dan 120 detik di bawah θ untuk turun.

Sebagai contoh, keputusan mekanisme ini untuk kasus pada data yang ada ditunjukkan pada Tabel 6b. Kebutuhan D diambil dari biaya hasil replay dikali laju burst.

**Tabel 6b.** Contoh keputusan mekanisme 3 (tiga kandidat termurah)

| Kasus | D (core) | Pilihan 1 | Pilihan 2 | Pilihan 3 |
|---|---|---|---|---|
| recommendation, full S1, 60 sesi/s | 0,40 | 1 pod, 600m (+0,4) | 2 pod, 500m (+0,8) | 3 pod, 500m (+1,3) |
| recommendation, full S3, 60 sesi/s | 0,42 | 1 pod, 600m (+0,4) | 2 pod, 500m (+0,8) | 4 pod, 300m (+1,0) |
| currency, homepage S1, 200 RPS | 0,78 | 2 pod, 900m (+1,6) | 3 pod, 900m (+2,5) | 4 pod, 700m (+2,6) |
| currency, homepage S2, 200 RPS | 0,93 | 10 pod, 500m (+3,0) | 11 pod, 500m (+3,5) | 12 pod, 500m (+4,0) |
| currency, full S1, 60 sesi/s | 0,60 | 1 pod, 900m (+0,7) | 2 pod, 700m (+1,2) | 3 pod, 700m (+1,9) |

Dapat dilihat bahwa untuk service dengan 1 pod dan klien yang sedikit, mekanisme ini memilih menaikkan limit, sedangkan menambah pod klien tidak pernah termurah pada kasus yang ada. Sebagai pembanding, S3 memakai 67 pod × 200m atau 13,4 core limit. Estimasi kebutuhan currency homepage pada 200 RPS (0,78 core) juga dapat dicocokkan dengan fase 4, di mana currency dengan limit 1000m terukur memakai sekitar 0,7 core, sehingga estimasi meleset sekitar 11% ke arah aman.

### 4.5 Mekanisme 4, verifikasi dan penyeimbangan ulang

Sepuluh detik setelah pod baru Ready, bagian beban terukur dibandingkan dengan model. Jika terukur lebih besar dari 1,5 × q50(k, n), maka pod server terpanas dikuras, yaitu dihapus sehingga klien-kliennya membuat koneksi baru secara acak ke pod lain. Pengurasan dibatasi satu pod per 15 detik dan paling banyak 3 kali per kejadian scale-out. Pengurasan tidak dilakukan pada service dengan 1 pod.

### 4.6 Pseudocode

```
loop setiap Δ = 2 s:
    λ ← rps_ingress(window=10s)
    for s in all_services(namespace):
        cpu[s][p] ← cpu_per_pod(s, window=10s)
        if max_p cpu[s][p] / L[s] < θ:  ĉ[s] ← (1−α)·ĉ[s] + α·Σ_p cpu[s][p] / λ
        share[s] ← max_p cpu20[s][p] / Σ_p cpu20[s][p]
        D[s] ← ĉ[s]·λ ;  E[s] ← L[s]·u* / share[s] ;  P[s] ← D[s] / E[s]
        if restarted_or_unready(s, last=30s):  P[s] ← max(P[s], 1)

    for b in sorted({s : P[s] > θ}, by P desc):
        if cooldown_ok(b):
            k ← Σ replicas(callers(b))
            aksi ← termurah(naikkan_limit, tambah_server, tambah_klien_server ; q90, D[b], k, n, L)
            terapkan(aksi) ; catat(aksi)

    for b in services_with_new_ready_pods(older_than=10s):
        if share[b] > 1.5 · q50(k_b, n_b) and drain_ok(b):
            delete(hottest_pod(b))                     # klien membuat koneksi baru

    if P[s] < θ selama 120 s:  turunkan bertahap ke setting awal
    tulis_csv(t, λ, ĉ, D, E, P, B, aksi)
```

### 4.7 Parameter awal

| Simbol | Nilai | Asal |
|---|---|---|
| Δ | 2 s | Siklus kendali |
| u* | 0,7 | p95 mulai naik saat pod tersibuk 0,9–1,0 (Langkah 5) |
| θ | 0,85 | Ambang tekanan |
| α | 0,2 | Kecepatan belajar biaya, diuji pada replay |
| L_max | 1000m | Limit intervensi fase 4 dan f4, sekitar 1/4 core worker |
| n_max | 20 | Sama dengan jumlah pod currency pada S3 |
| jendela restart | 30 s | Probe period 5 s × threshold 3, ditambah waktu container hidup kembali |
| kuras | 1 pod / 15 s, maks 3 | Tabel 6 |

### 4.8 Perubahan saat implementasi dan smoke test

Rancangan di atas diuji dengan empat smoke run (tiga skenario full dan satu skenario homepage) sebelum evaluasi. Run tersebut tidak dipakai sebagai hasil evaluasi. Dari smoke run tersebut ditemukan beberapa hal yang mengubah implementasi, yaitu sebagai berikut.

1. **Kenaikan limit lewat rolling update merusak.** Pada smoke run 1 dan 2, kenaikan limit dilakukan dengan mengubah template Deployment. Setiap rollout pada service 1 pod memutus koneksi gRPC dan menghasilkan sekitar 2 detik kegagalan total, bahkan sampai 20 detik pada smoke run 2, sehingga gagal saat burst naik menjadi 14,8% dan 26,8%. Oleh karena itu, kenaikan limit diganti dengan in-place resize, yaitu mengubah limit CPU pod yang sedang berjalan tanpa restart. Fitur ini membutuhkan feature gate `InPlacePodVerticalScaling` (alpha pada Kubernetes 1.28), yang diaktifkan dengan `eca/enable-inplace-resize.sh`. Limit baru langsung berlaku pada cgroup container dalam beberapa detik, dan container ID tidak berubah.
2. **Laju dari `rate[1m]` tertinggal sekitar 45 detik terhadap burst step.** Proyeksi kemiringan laju (H = 30 detik) yang sebelumnya dibuang dipasang kembali, dengan batas 1,6 × laju terukur. Proyeksi ini tidak memprediksi beban, melainkan mengompensasi keterlambatan metrik.
3. **Ambang pemicu dan target aksi harus berbeda.** Aksi dipicu ketika P > 0,85, dan targetnya adalah P ≤ 0,7 setelah aksi. Sebelumnya target sama dengan batas u*, sehingga service yang terdeteksi pada P antara 0,85 dan 1 tidak mendapat perubahan apa pun.
4. **Restart hanya dihitung jika terjadi setelah aksi terakhir**, dan pod yang sudah dikuras dikeluarkan dari perhitungan bagian beban, karena `rate[1m]` masih memperlihatkan pod tersebut sampai sekitar 60 detik.
5. **Scale-down ditambahkan.** Service dikembalikan ke setting awal jika P < 0,5 selama 60 detik dan model memprediksi setting awal sudah cukup (P ≤ 0,7).

Hasil smoke run setelah perubahan tersebut ditunjukkan pada Tabel 6c.

**Tabel 6c.** Smoke run ECA dengan in-place resize dibanding run sebelumnya (burst 4× dari S1)

| Skenario | Kelompok | Gagal saat burst | p95 median burst (ms) | Sukses/detik |
|---|---|---|---|---|
| full | ECA (smoke 3) | 1,4% | 183 | 247 |
| full | S1 (3 run) | 6,1–14,0% | 2.689–3.854 | 145–207 |
| full | HPA CPU (3 run) | 6,2–7,8% | 2.448–2.862 | 152–174 |
| homepage | ECA (smoke 4) | 0,0% | 97 | 200 |
| homepage | S1 (3 run) | 89,3–91,2% | sekitar 5.000 | 0 |
| homepage | HPA CPU (3 run) | 34,2–42,4% | 2.302–5.022 | 62–128 |

Dapat dilihat bahwa ECA dengan in-place resize memenuhi SLO p95 pada kedua skenario dalam satu run. Pada skenario full, kegagalan yang tersisa adalah satu gelombang restart recommendation pada +12 sampai +14 detik, sebelum resize sempat berlaku. Pada skenario homepage, ECA menaikkan limit currency, lalu menambah pod currency dan mengurasnya sekali karena pod lama masih menanggung 77% beban, dibanding batas 50% dari model.

## 5. Rancangan evaluasi

Evaluasi memakai burst dan prosedur yang sama dengan laporan v2 pada kedua skenario, dimulai dari S1. Run S1, HPA CPU dan pre-scale yang sudah ada (3 run per kelompok) dipakai sebagai pembanding dan ditambah 2 run supaya menjadi 5. Sel percobaan yang direncanakan ditunjukkan pada Tabel 7.

**Tabel 7.** Sel percobaan evaluasi per skenario

| Sel | Isi | Peran |
|---|---|---|
| HPA CPU | Autoscaler standar, semua service yang ada di target S3 | Pembanding utama |
| HPA semua service | HPA CPU dipasang juga pada recommendation, checkout, payment, shipping, email | Pembanding yang lebih adil terhadap observasi 2 |
| Statis limit tinggi | Semua service 1 pod dengan limit 1000m | Pembanding biaya, setelan tanpa controller |
| ECA penuh | Mekanisme 1–4 | Metode usulan |
| ECA horizontal saja | Mekanisme 3 hanya boleh menambah pod server | Ablasi pemilihan aksi |
| ECA tanpa verifikasi | Tanpa mekanisme 4 | Ablasi penyeimbangan ulang |

Ukuran yang dicatat antara lain adalah persentase gagal saat burst dan total, p95 median saat burst, gagal per langkah sesi, waktu sampai p95 < 300 ms stabil, waktu dari burst mulai sampai aksi pertama, service yang dipilih, bagian beban terukur dibanding model, restart, serta biaya dalam core-detik limit CPU.

Jumlah repetisi ditetapkan 5 per sel. Pada 64 run yang ada, rentang persentase gagal antar run dalam satu kelompok bervariasi dari 0 sampai 21 poin persen, dengan sebagian besar kelompok di bawah 2 poin. Sedangkan selisih yang diharapkan antara ECA dan HPA adalah sekitar 30 poin pada skenario homepage (HPA gagal 34–42%) dan paling besar sekitar 8 poin pada skenario full (HPA gagal 6–8%). Perbandingan diuji dengan Mann–Whitney satu sisi. Dengan 3 run per sel, nilai p terkecil yang mungkin dicapai adalah 0,05 sehingga tidak pernah signifikan, sedangkan dengan 5 run per sel nilai p terkecil adalah 0,004. Dengan 6 sel × 2 skenario × 5 run × sekitar 15 menit, evaluasi membutuhkan sekitar 15 jam. Target 100 repetisi pada soal Tugas 2 tidak layak dengan biaya tersebut, dan alasannya akan ditulis pada bagian Threats to Validity.

Kriteria keberhasilan ditetapkan sebelum run, yaitu sebagai berikut.

1. ECA memilih service yang benar pada setiap run, yaitu currency pada homepage dan recommendation (bersama currency) pada full.
2. Persentase gagal ECA lebih rendah dari HPA CPU dan HPA semua service pada kedua skenario.
3. Kapasitas pada skenario full naik di atas 20 sesi/s.
4. Core-detik ECA lebih rendah dari statis limit tinggi.
5. ECA penuh lebih baik dari kedua ablasi.

Perlu diketahui bahwa gagal < 1% pada skenario full tidak dijadikan kriteria. Hal ini dikarenakan gelombang kegagalan pertama terjadi pada +12 detik, sedangkan pod baru membutuhkan sekitar 30 detik sampai Ready, sehingga sebagian kegagalan pada awal burst tidak dapat dicegah oleh controller reaktif mana pun tanpa kapasitas cadangan.

## 6. Risiko

| Risiko | Penanganan |
|---|---|
| In-place resize masih alpha pada Kubernetes 1.28 | Diaktifkan dengan feature gate dan diverifikasi dari cgroup container. Disebut sebagai batasan |
| Pengurasan pod menggagalkan request yang sedang berjalan | Dibatasi 1 pod per 15 detik dan maksimal 3 kali, dampaknya terlihat pada ablasi tanpa verifikasi |
| Graf panggilan statis | Cukup untuk lab. Disebut sebagai batasan |
| Biaya per request berubah saat pola beban berubah | Belajar online, sudah diuji pada replay |
| Osilasi | Cooldown 30 detik naik dan 120 detik turun |
| Model koneksi mengasumsikan satu koneksi per klien | Dibuktikan dengan conntrack pada fase 4. Untuk klien lain (checkout ke currency) dihitung sama |

## 7. Hasil evaluasi

Evaluasi pada Tabel 7 dijalankan pada 13 Desember, yaitu 26 run per skenario (1 kontrol S1 dan 5 kelompok × 5 run) tanpa ada run yang perlu diulang. Satu run ECA horizontal skenario homepage terputus karena host dinyalakan ulang, dan diulang dari awal. Run kontrol gagal 93,0% (homepage) dan 17,3% (full), setara dengan S1 sebelumnya. SLA ditetapkan per skenario, yaitu gagal < 1% serta p95 < 300 ms untuk homepage (satu halaman ringan) dan p95 < 1000 ms untuk full (sesi beberapa langkah, mengikuti batas 1 detik dari Nielsen, 1993). Hasilnya ditunjukkan pada Tabel 8.

**Tabel 8.** Hasil SLA saat burst (median antar run, rentang dalam kurung). Detik OK adalah detik burst yang memenuhi SLA dari 60, biaya adalah core-detik limit CPU

| Kelompok | Run | Homepage gagal (%) | Homepage p95 (ms) | Homepage detik OK | Full gagal (%) | Full p95 (ms) | Full detik OK | Biaya homepage | Biaya full |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 3 | 89,5 (89,3–91,2) | 5.045 | 2 | 9,1 (6,1–14,0) | 3.227 | 4 | 394 | 389 |
| HPA CPU | 3 | 37,6 (34,2–42,4) | 3.148 | 9 | 7,0 (6,2–7,8) | 2.745 | 8 | 912 | 879 |
| HPA semua service | 5 | 61,7 (41,1–77,8) | 5.024 | 1 | 14,6 (5,8–22,5) | 5.024 | 4 | 744 | 1.112 |
| S3 | 3 | 0 | 578 | 1 | 8,0 (7,2–8,6) | 2.262 | 19 | 1.846 | 1.824 |
| Pre-scale 60 s | 3 | 0 | 306 | 27 | 7,9 (7,7–8,6) | 2.753 | 17 | 1.846 | 1.821 |
| Statis 1000m | 5 | 0 | 37 | 53 | 0 | 1.255 | 14 | 1.780 | 1.780 |
| ECA horizontal | 5 | 7,8 (0–66,3) | 3.235 | 1 | 9,2 (5,0–17,7) | 2.967 | 3 | 834 | 1.306 |
| ECA tanpa verifikasi | 5 | 0 | 98 | 51 | 1,3 (0,4–2,2) | 1.718 | 6 | 878 | 1.278 |
| **ECA** | 5 | **0** | **98** | **50** | **2,9 (0–4,5)** | **788** | **34** | **1.029** | **939** |

Uji Mann–Whitney satu sisi menghasilkan p ≤ 0,036 untuk gagal dan p95 ECA terhadap S1, HPA CPU, HPA semua service dan ECA horizontal pada kedua skenario. Terhadap pre-scale, p95 dan biaya ECA lebih rendah secara signifikan (p ≤ 0,018), dan gagal lebih rendah pada full (p = 0,018). Terhadap statis 1000m, hanya biaya yang berbeda signifikan (p = 0,004). Terhadap ECA tanpa verifikasi tidak ada perbedaan yang signifikan (p ≥ 0,27).

Kriteria pada bagian 5 tercapai sebagai berikut.

1. Tercapai. ECA bertindak pada currency di semua run homepage dan pada recommendation serta currency di semua run full. Aksi pertama +1,5 sampai +8,2 detik setelah burst, sebelum gagal pertama pada full (+13 sampai +22 detik).
2. Tercapai. Gagal ECA lebih rendah dari HPA CPU dan HPA semua service pada kedua skenario.
3. Tercapai. Request sukses saat burst pada full 206 per detik, dibanding 148–159 pada S1, S3 dan HPA CPU.
4. Tercapai. Biaya ECA 42% (homepage) dan 47% (full) lebih rendah dari statis 1000m.
5. Sebagian. ECA lebih baik dari ECA horizontal, tetapi tidak berbeda dari ECA tanpa verifikasi. Pengurasan pod memutus 20–60 request setiap kali, sehingga manfaatnya tertutup oleh gangguan yang ditimbulkannya.

Gagal yang tersisa pada full berasal dari dua hal. Yang pertama yaitu keterlambatan `rate[1m]` di awal burst, di mana sekitar 80% kegagalan pada run dengan gagal 4,2% terjadi pada 5 detik pertama gelombang. Yang kedua adalah pengurasan yang menghapus pod saat masih melayani request. Analisis berada di `analysis/eca_eval.py` dan gambar di `analysis/eca_figures.py`, sedangkan pembahasan lengkap berada pada laporan v2 sub bab 3.6.

## 8. Langkah berikutnya

1. Memindahkan script replay dan simulasi ke `analysis/eca_offline.py`.
2. Pengurasan bertahap, yaitu mengeluarkan pod dari Ready sebelum dihapus, lalu mengulang ablasi verifikasi.
3. Menguji pola beban lain (ramp dan burst berulang) serta scrape Prometheus yang lebih cepat.
