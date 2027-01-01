# Load test baseline (30 December 2026)

Laptop: Ryzen 5 5600H, 16 GB RAM (Docker limit 7.46 GiB). Locust 2.49.0 ran on the
same machine. One Uvicorn process. Each run lasted 2 minutes, including a 20 s ramp.

| Users | Requests | Failed | Successful req/s | List p95 | Hold p95 | Pay p95 | Inventory check |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1,000 | 13,622 | 0 | 113 | 6.7 s | 13 s | 13 s | Passed |
| 5,000 | 57,860 | 46,846 | 90 | n/a | 38 s | 38 s | Passed |
| 10,000 | 58,221 | 47,706 | 84 | n/a | 39 s | 39 s | Passed |

## Notes
- All failures were `status 0` (no HTTP response) on section listing. Cause not yet known.
- Locust warned of CPU above 90% at 5,000 and 10,000 users, so those runs are limited
  by the shared laptop as well as the app.
- List percentiles are omitted where most list requests failed.
- These results do not show support for 500,000 users.

## Change 1: four API processes (1,000 users)

Connection pool of 10 + 5 overflow per process; 2 Celery processes.

| | Requests/s | Failed | List p95 | Hold p95 | Pay p95 | Inventory check |
|---|---:|---:|---:|---:|---:|---|
| Before | 113 | 0 | 6.7 s | 13 s | 13 s | Passed |
| After | 301 | 0 | 2.1 s | 3.4 s | 3.8 s | Passed |

## Change 2: section listing cached for 1 second (1,000 users)

| Requests/s | Failed | List p95 | Hold p95 | Pay p95 | Inventory check |
|---:|---:|---:|---:|---:|---|
| 418 | 42 (0.08%) | 2.0 s | 1.6 s | 2.2 s | Passed |

Locust warned of CPU above 90% in this run, so timings may be distorted.
Failures were `status 0` on section listing; cause not yet known.

## Change 3: expiry during booking only after a conflict (1,000 users)

| Requests/s | Failed | List p95 | Hold p95 | Pay p95 | Inventory check |
|---:|---:|---:|---:|---:|---|
| 387 | 0 | 1.1 s | 1.5 s | 1.9 s | Passed |

No clear gain: results are mixed against change 2, from one run each with CPU above 90%.