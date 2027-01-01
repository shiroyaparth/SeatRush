# SeatRush

Concert ticket booking by block, with 5-minute holds and at most 10 tickets per booking.

## Run
1. Copy `.env.example` to `.env`. Set `JWT_SECRET` and `PAYMENT_WEBHOOK_SECRET` to
   different random values of 32+ characters. For local demos set `ALLOW_MOCK_PAYMENTS=true`.
2. `docker compose up -d --build`
3. Open http://localhost:8000/docs (use the API port from `docker-compose.yml`).

## Test
`docker compose exec db createdb -U seatrush seatrush_test` (once), then
`docker compose exec api python -m pytest`

## Design note: 50,000 tickets, 500,000 users
- PostgreSQL is the only authority on inventory; one atomic update takes tickets.
- Holds last 5 minutes. A worker releases them, and a refused booking triggers cleanup.
- Payments are idempotent; unknown results are reconciled with the gateway's records.
- The section list is cached in Redis for 1 second and never used to decide a sale.
- Logins, booking and registration are rate limited.
- Planned: a waiting room to admit users at a rate the service can handle.

## Load test results
1,000 virtual users, 2-minute runs, median of three. Ryzen 5 5600H, 16 GB RAM, with
Locust on the same laptop.

| | Successful req/s | List p95 | Hold p95 | Pay p95 |
|---|---:|---:|---:|---:|
| Before tuning | 109 | 6.6 s | 13 s | 13 s |
| After tuning | 406 | 1.0 s | 1.5 s | 1.8 s |

All six inventory checks passed. One "after" run had 0.33% failed requests with no
HTTP response (cause unknown), and all "after" runs exceeded 90% CPU.
These results do not show support for 500,000 users.

## Limitations
The payment gateway is a mock. There is no waiting room or frontend yet.