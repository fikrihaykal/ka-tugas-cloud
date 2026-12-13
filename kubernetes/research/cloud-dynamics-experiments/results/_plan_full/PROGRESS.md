# Progres run (full)

Diperbarui: 2026-12-13 10:45:02

- Selesai: **36/33** (109%)
- Gagal (akan diulang): 0
- Rata-rata durasi per run: 12.7 menit
- Semua run selesai

- Kapasitas probe S1 (F0): 20 sesi/s, tingkat step load: [5, 10, 20, 40, 60, 40, 20, 10, 5]
- L0 (kapasitas S1 dari step load): 15 sesi/s, burst 4× = 60 sesi/s

| # | Sel | Experiment ID | Durasi | Hasil singkat |
|---|---|---|---|---|
| 1 | `f0-smoke-r1` | `constant-full-20261212T162554Z-r1` | 5.0 m | gagal 0.0%, p95 median 49 ms |
| 2 | `f0-probe-r1` | `step-full-20261212T163114Z-r1` | 7.4 m | kapasitas probe 20 sesi/s |
| 3 | `p1-S1-r2` | `step-full-20261212T163916Z-r2` | 11.8 m | lolos SLO sampai 20 sesi/s |
| 4 | `p1-S3-r2` | `step-full-20261212T165205Z-r2` | 12.5 m | lolos SLO sampai 20 sesi/s |
| 5 | `p1-S2-r1` | `step-full-20261212T170412Z-r1` | 11.8 m | lolos SLO sampai 20 sesi/s |
| 6 | `p1-S2-r2` | `step-full-20261212T171618Z-r2` | 11.7 m | lolos SLO sampai 20 sesi/s |
| 7 | `p1-S1-r1` | `step-full-20261212T172823Z-r1` | 11.7 m | lolos SLO sampai 20 sesi/s |
| 8 | `p1-S3-r1` | `step-full-20261212T174108Z-r1` | 12.4 m | lolos SLO sampai 20 sesi/s |
| 9 | `p2-S1-4x-r3` | `burst-flash-sale-full-20261212T175312Z-r3` | 12.7 m | gagal saat burst 14.0%, p95 median burst 3854 ms |
| 10 | `p2-S3-4x-r2` | `burst-flash-sale-full-20261212T180715Z-r2` | 13.7 m | gagal saat burst 8.0%, p95 median burst 2262 ms |
| 11 | `p2-S3-4x-r1` | `burst-flash-sale-full-20261212T182011Z-r1` | 12.6 m | gagal saat burst 7.2%, p95 median burst 2058 ms |
| 12 | `p2-S1-4x-r2` | `burst-flash-sale-full-20261212T183308Z-r2` | 12.6 m | gagal saat burst 9.0%, p95 median burst 3363 ms |
| 13 | `p2-S1-4x-r1` | `burst-flash-sale-full-20261212T184600Z-r1` | 12.5 m | gagal saat burst 6.1%, p95 median burst 2689 ms |
| 14 | `p2-S2-4x-r2` | `burst-flash-sale-full-20261212T185919Z-r2` | 13.0 m | gagal saat burst 9.2%, p95 median burst 3249 ms |
| 15 | `p2-S2-4x-cold-r1` | `burst-flash-sale-full-20261212T191100Z-r1` | 10.9 m | gagal saat burst 5.6%, p95 median burst 1722 ms |
| 16 | `p2-S3-4x-r3` | `burst-flash-sale-full-20261212T192402Z-r3` | 13.1 m | gagal saat burst 8.6%, p95 median burst 2328 ms |
| 17 | `p2-S2-4x-r3` | `burst-flash-sale-full-20261212T193647Z-r3` | 12.4 m | gagal saat burst 9.0%, p95 median burst 3094 ms |
| 18 | `p2-S2-4x-r1` | `burst-flash-sale-full-20261212T194929Z-r1` | 12.5 m | gagal saat burst 8.2%, p95 median burst 2253 ms |
| 19 | `p2-S2-4x-cold-r2` | `burst-flash-sale-full-20261212T200115Z-r2` | 11.3 m | gagal saat burst 9.5%, p95 median burst 2757 ms |
| 20 | `p2-S2-4x-cold-r3` | `burst-flash-sale-full-20261212T201254Z-r3` | 11.5 m | gagal saat burst 8.7%, p95 median burst 2156 ms |
| 21 | `p3-prescale-r2` | `burst-flash-sale-full-20261212T202557Z-r2` | 15.2 m | gagal saat burst 7.9%, p95 median burst 2881 ms |
| 22 | `p3-prescale-warm-r3` | `burst-flash-sale-full-20261212T204130Z-r3` | 15.2 m | gagal saat burst 9.5%, p95 median burst 2945 ms |
| 23 | `p3-hpa-cpu-r2` | `burst-flash-sale-full-20261212T205704Z-r2` | 15.0 m | gagal saat burst 7.0%, p95 median burst 2751 ms |
| 24 | `p3-prescale-warm-r1` | `burst-flash-sale-full-20261212T211224Z-r1` | 14.9 m | gagal saat burst 8.5%, p95 median burst 3424 ms |
| 25 | `p3-prescale-r1` | `burst-flash-sale-full-20261212T212739Z-r1` | 14.8 m | gagal saat burst 8.6%, p95 median burst 2686 ms |
| 26 | `p3-prescale-warm-r2` | `burst-flash-sale-full-20261212T214252Z-r2` | 14.8 m | gagal saat burst 8.4%, p95 median burst 2709 ms |
| 27 | `p3-hpa-cpu-r1` | `burst-flash-sale-full-20261212T215802Z-r1` | 14.8 m | gagal saat burst 7.8%, p95 median burst 2862 ms |
| 28 | `p3-hpa-cpu-r3` | `burst-flash-sale-full-20261212T221308Z-r3` | 14.7 m | gagal saat burst 6.1%, p95 median burst 2444 ms |
| 29 | `p3-prescale-r3` | `burst-flash-sale-full-20261212T222810Z-r3` | 14.6 m | gagal saat burst 7.7%, p95 median burst 2753 ms |
| 30 | `f4-S1-control-r1` | `burst-flash-sale-full-20261213T012119Z-r1` | 13.2 m | gagal saat burst 10.7%, p95 median burst 3329 ms |
| 31 | `f4-S1-rec1000m-r1` | `burst-flash-sale-full-20261213T013505Z-r1` | 13.3 m | gagal saat burst 1.5%, p95 median burst 1942 ms |
| 32 | `f4-S1-rec1000m-r2` | `burst-flash-sale-full-20261213T014836Z-r2` | 13.0 m | gagal saat burst 13.5%, p95 median burst 5022 ms |
| 33 | `f4-S1-rec1000m-r3` | `burst-flash-sale-full-20261213T020205Z-r3` | 12.9 m | gagal saat burst 11.6%, p95 median burst 4942 ms |
| 34 | `es-eca-r1` | `burst-flash-sale-full-20261213T030356Z-r1` | 12.7 m | gagal saat burst 14.7%, p95 median burst 3399 ms |
| 35 | `es2-eca-r1` | `burst-flash-sale-full-20261213T031734Z-r1` | 12.7 m | gagal saat burst 27.6%, p95 median burst 2050 ms |
| 36 | `es3-eca-r1` | `burst-flash-sale-full-20261213T033419Z-r1` | 12.7 m | gagal saat burst 1.4%, p95 median burst 183 ms |
