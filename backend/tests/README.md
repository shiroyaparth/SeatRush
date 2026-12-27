# Test organisation

Tests are grouped by responsibility, never by development phase.

| Folder / file | What belongs there |
|---|---|
| `integration/test_inventory.py` | capacity, counts, section listing |
| `integration/test_reservations.py` | holds and reservation rules |
| `integration/test_payments.py` | payment outcomes, idempotency, reconciliation |
| `integration/test_booking_expiry.py` | expiry and release |
| `concurrency/` | simultaneous requests |
| `conftest.py` | shared fixtures |

Rules:
- No `test_phaseN.py` files. Add to the module that owns the behaviour.
- Create a new module only for a new responsibility.
- Create `unit/` with the first test that needs no database.

Run from `backend/`: `python -m pytest`
