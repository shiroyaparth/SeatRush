from datetime import datetime, timezone
from sqlalchemy import select
from .db import Session
from .models import Concert, TicketSection

# code, name, price, capacity (demo values: edit here)
SECTIONS = [
    ("fanpit-left", "Fanpit Left", 8999, 2500), ("fanpit-right", "Fanpit Right", 8999, 2500),
    ("gold", "Gold", 4999, 10000),
    *[(f"upper-{b.lower()}", f"Upper Block {b}", 999, 4500) for b in "KQ"],
    *[(f"upper-{b.lower()}", f"Upper Block {b}", 1499, 3500) for b in "RJ"],
    *[(f"lower-{b.lower()}", f"Lower Block {b}", 1999, 3000) for b in "BG"],
    *[(f"lower-{b.lower()}", f"Lower Block {b}", 2999, 2500) for b in "AH"],
    *[(f"south-{n.lower()}", f"South Premium {n}", 5499, 2000) for n in ("West", "Center", "East")],
    *[(f"bay-{i}", f"Presidential Bay {i}", 12999 if 4 <= i <= 7 else 9999, 200) for i in range(1, 11)],
]

def seed() -> None:
    with Session.begin() as s:
        if s.scalar(
            select(Concert.id).where(Concert.name == "SeatRush Live")
        ):
            return  # never reset live inventory

        c = Concert(
            name="SeatRush Live",
            venue="Narendra Modi Stadium, Ahmedabad",
            starts_at=datetime(2027, 11, 20, 13, 30, tzinfo=timezone.utc),
        )
        s.add(c)
        s.flush()

        s.add_all(
            TicketSection(
                concert_id=c.id,
                code=code,
                name=n,
                price_inr=p,
                total=t,
                available=t,
            )
            for code, n, p, t in SECTIONS
        )
if __name__ == "__main__":
    seed()