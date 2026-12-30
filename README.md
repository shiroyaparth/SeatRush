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
- Holds expire after 5 minutes; a Celery worker releases them in batches.
- Payments are idempotent. Unknown results are reconciled with the gateway's records,
  and tickets stay locked until the answer is certain.
- Planned: a waiting room to admit users at a rate the service can handle.
- Planned:- Logins are rate limited in Redis. A cached seat map is planned.
- Planned: load testing. No capacity figures have been measured yet.

## Limitations
The payment gateway is a mock. There is no frontend yet.