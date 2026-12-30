"""Run after a load test: compares inventory, bookings and gateway charges."""
from sqlalchemy import text

from app.db import engine

CHECKS = {
    "sections where held tickets do not match active bookings": """
        SELECT count(*) FROM ticket_sections t WHERE t.held <> (
            SELECT coalesce(sum(i.quantity), 0) FROM reservation_items i
            JOIN reservations r ON r.id = i.reservation_id
            WHERE i.section_id = t.id AND r.status IN ('HELD', 'CONFIRMING'))""",
    "sections where sold tickets do not match confirmed bookings": """
        SELECT count(*) FROM ticket_sections t WHERE t.sold <> (
            SELECT coalesce(sum(i.quantity), 0) FROM reservation_items i
            JOIN reservations r ON r.id = i.reservation_id
            WHERE i.section_id = t.id AND r.status = 'CONFIRMED')""",
    "payments charged but left without tickets": """
        SELECT count(*) FROM gateway_charges g
        JOIN payments p ON p.idempotency_key = g.reference
        JOIN reservations r ON r.id = p.reservation_id
        WHERE g.status = 'SUCCEEDED' AND r.status NOT IN ('CONFIRMED', 'CONFIRMING')""",
    "confirmed bookings without a successful charge": """
        SELECT count(*) FROM reservations r WHERE r.status = 'CONFIRMED' AND NOT EXISTS (
            SELECT 1 FROM payments p JOIN gateway_charges g ON g.reference = p.idempotency_key
            WHERE p.reservation_id = r.id AND g.status = 'SUCCEEDED')""",
}

def find_problems() -> list[str]:
    with engine.connect() as conn:
        counts = {name: conn.execute(text(sql)).scalar() for name, sql in CHECKS.items()}
    return [f"{count} {name}" for name, count in counts.items() if count]

def main() -> None:
    problems = find_problems()
    with engine.connect() as conn:
        for status, count in conn.execute(text(
                "SELECT status, count(*) FROM reservations GROUP BY status ORDER BY status")):
            print(f"{status}: {count}")
    if problems:
        raise SystemExit("FAILED\n" + "\n".join(problems))
    print("PASSED: inventory, bookings and charges agree")

if __name__ == "__main__":
    main()