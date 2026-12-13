# Progres run (homepage)

Diperbarui: 2026-12-13 10:58:44

- Selesai: **36/36** (100%)
- Gagal (akan diulang): 0
- Rata-rata durasi per run: 12.6 menit
- Semua run selesai

- L0 (kapasitas S1 dari step load): 50 RPS, burst 4× = 200 RPS

| # | Sel | Experiment ID | Durasi | Hasil singkat |
|---|---|---|---|---|
| 1 | `p0-burst-flash-sale-r1` | `burst-flash-sale-20261102T003948Z-r1` | – | gagal 92.2%, p95 median 312 ms |
| 2 | `p0-burst-flash-sale-10-400-r1` | `burst-flash-sale-20261102T005252Z-r1` | – | gagal 98.4%, p95 median 22 ms |
| 3 | `p1-S1-r2` | `step-20261102T010552Z-r2` | – | lolos SLO sampai 50 RPS |
| 4 | `p1-S3-r2` | `step-20261102T012031Z-r2` | – | lolos SLO sampai 150 RPS |
| 5 | `p1-S2-r1` | `step-20261102T013425Z-r1` | – | lolos SLO sampai 200 RPS |
| 6 | `p1-S2-r2` | `step-20261102T014815Z-r2` | – | lolos SLO sampai 200 RPS |
| 7 | `p1-S1-r1` | `step-20261102T020205Z-r1` | – | lolos SLO sampai 50 RPS |
| 8 | `p1-S3-r1` | `step-20261102T021634Z-r1` | – | lolos SLO sampai 150 RPS |
| 9 | `p2-S1-4x-r3` | `burst-flash-sale-20261102T023018Z-r3` | – | gagal saat burst 91.2%, p95 median burst 5046 ms |
| 10 | `p2-S3-4x-r2` | `burst-flash-sale-20261102T024334Z-r2` | – | gagal saat burst 0.0%, p95 median burst 578 ms |
| 11 | `p2-S3-4x-r1` | `burst-flash-sale-20261102T025617Z-r1` | – | gagal saat burst 0.0%, p95 median burst 583 ms |
| 12 | `p2-S1-4x-r2` | `burst-flash-sale-20261102T030913Z-r2` | – | gagal saat burst 89.5%, p95 median burst 5045 ms |
| 13 | `p2-S1-4x-r1` | `burst-flash-sale-20261102T032241Z-r1` | – | gagal saat burst 89.3%, p95 median burst 5044 ms |
| 14 | `p2-S2-4x-r2` | `burst-flash-sale-20261102T033653Z-r2` | – | gagal saat burst 20.7%, p95 median burst 3638 ms |
| 15 | `p2-S2-4x-cold-r1` | `burst-flash-sale-20261102T034908Z-r1` | – | gagal saat burst 0.0%, p95 median burst 158 ms |
| 16 | `p2-S3-4x-r3` | `burst-flash-sale-20261102T040253Z-r3` | – | gagal saat burst 0.0%, p95 median burst 105 ms |
| 17 | `p2-S2-4x-r3` | `burst-flash-sale-20261102T041616Z-r3` | – | gagal saat burst 0.0%, p95 median burst 413 ms |
| 18 | `p2-S2-4x-r1` | `burst-flash-sale-20261102T042929Z-r1` | – | gagal saat burst 0.0%, p95 median burst 377 ms |
| 19 | `p2-S2-4x-cold-r2` | `burst-flash-sale-20261102T044129Z-r2` | – | gagal saat burst 0.0%, p95 median burst 232 ms |
| 20 | `p2-S2-4x-cold-r3` | `burst-flash-sale-20261102T045300Z-r3` | – | gagal saat burst 0.0%, p95 median burst 165 ms |
| 21 | `p3-prescale-r3` | `burst-flash-sale-20261102T050538Z-r3` | – | gagal saat burst 0.0%, p95 median burst 517 ms |
| 22 | `p3-prescale-warm-r1` | `burst-flash-sale-20261102T052040Z-r1` | – | gagal saat burst 0.0%, p95 median burst 267 ms |
| 23 | `p3-prescale-warm-r2` | `burst-flash-sale-20261102T053539Z-r2` | – | gagal saat burst 0.0%, p95 median burst 325 ms |
| 24 | `p3-prescale-r1` | `burst-flash-sale-20261102T055036Z-r1` | – | gagal saat burst 0.0%, p95 median burst 278 ms |
| 25 | `p3-prescale-warm-r3` | `burst-flash-sale-20261102T060529Z-r3` | – | gagal saat burst 0.0%, p95 median burst 458 ms |
| 26 | `p3-prescale-r2` | `burst-flash-sale-20261102T062019Z-r2` | – | gagal saat burst 0.0%, p95 median burst 306 ms |
| 27 | `p3-hpa-cpu-r2` | `burst-flash-sale-20261102T064327Z-r2` | – | gagal saat burst 42.4%, p95 median burst 5022 ms |
| 28 | `p3-hpa-cpu-r1` | `burst-flash-sale-20261102T065816Z-r1` | – | gagal saat burst 34.2%, p95 median burst 3148 ms |
| 29 | `p3-hpa-cpu-r3` | `burst-flash-sale-20261102T071312Z-r3` | – | gagal saat burst 37.6%, p95 median burst 2302 ms |
| 30 | `p4-S1-control-r1` | `burst-flash-sale-20261130T232652Z-r1` | – | gagal saat burst 89.1%, p95 median burst 5044 ms |
| 31 | `p4-S3-conn-r2` | `burst-flash-sale-20261130T234034Z-r2` | – | gagal saat burst 0.0%, p95 median burst 333 ms |
| 32 | `p4-S1-cur1000m-r1` | `burst-flash-sale-20261130T235334Z-r1` | – | gagal saat burst 0.0%, p95 median burst 89 ms |
| 33 | `p4-S1-cur1000m-r2` | `burst-flash-sale-20261201T000633Z-r2` | – | gagal saat burst 0.0%, p95 median burst 92 ms |
| 34 | `p4-S1-cur1000m-r3` | `burst-flash-sale-20261201T001932Z-r3` | – | gagal saat burst 0.0%, p95 median burst 93 ms |
| 35 | `p4-S3-conn-r1` | `burst-flash-sale-20261201T003306Z-r1` | – | gagal saat burst 0.0%, p95 median burst 79 ms |
| 36 | `es4-eca-r1` | `burst-flash-sale-20261213T034809Z-r1` | 12.6 m | gagal saat burst 0.0%, p95 median burst 97 ms |
