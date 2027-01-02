# Uvicorn keep-alive test (5,000 users, three 2-minute runs each, alternating)

| Keep-alive | Successful req/s | Failed | Hold p95 | Pay p95 | Inventory check |
|---|---:|---:|---:|---:|---|
| 5 s (default) | 202 | 1.17% | 3.1 s | 3.6 s | Passed |
| 30 s | 189 | 0% | 5.4 s | 5.8 s | Passed |

Decision: keep the default. 30 s removed dropped connections but slowed holds and
payments in every run. Why it was slower is not known.

Open issue: some section listings take over 60 s with either setting.