"""All inventory changes. Lock order everywhere: reservation first, then section."""
from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from .db import Session
from .models import Payment, Reservation, ReservationItem as Item, TicketSection as Section

HOLD = timedelta(minutes=5)

def _move(s, reservation_id: int, to: str):
    """Move a reservation's held tickets to 'available' or 'sold'."""
    items = s.scalars(select(Item).where(Item.reservation_id == reservation_id).order_by(Item.section_id))
    for i in items:
        column = getattr(Section, to)
        s.execute(update(Section).where(Section.id == i.section_id)
                  .values({Section.held: Section.held - i.quantity, column: column + i.quantity}))

def expire() -> int:
    """Release overdue holds. Safe with many workers: each row is claimed by only one."""
    with Session.begin() as s:
        rows = s.scalars(select(Reservation)
                         .where(Reservation.status == "HELD", Reservation.expires_at <= func.now())
                         .order_by(Reservation.id).limit(500)
                         .with_for_update(skip_locked=True)).all()
        totals = {}
        for r in rows:
            r.status = "EXPIRED"
            for i in s.scalars(select(Item).where(Item.reservation_id == r.id)):
                totals[i.section_id] = totals.get(i.section_id, 0) + i.quantity
        for section_id, q in sorted(totals.items()):  # fixed order avoids deadlocks
            s.execute(update(Section).where(Section.id == section_id)
                      .values(held=Section.held - q, available=Section.available + q))
        return len(rows)

def hold(user_id: int, section_id: int, quantity: int) -> int:
    if not 1 <= quantity <= 10:
        raise HTTPException(422, "Choose 1 to 10 tickets")
    expire()
    try:
        with Session.begin() as s:
            # one atomic check-and-take: cannot oversell
            row = s.execute(update(Section)
                            .where(Section.id == section_id, Section.available >= quantity)
                            .values(available=Section.available - quantity, held=Section.held + quantity)
                            .returning(Section.concert_id, Section.price_inr)).first()
            if not row:
                if not s.get(Section, section_id):
                    raise HTTPException(404, "Section not found")
                raise HTTPException(409, "Not enough tickets available")
        
            r = Reservation(user_id=user_id, concert_id=row.concert_id, quantity=quantity,
                            expires_at=func.now() + HOLD)
            s.add(r)
            s.flush()
            s.add(Item(reservation_id=r.id, section_id=section_id, quantity=quantity,
                       unit_price_inr=row.price_inr))
            return r.id
    except IntegrityError as error:  # the whole transaction, including the take, is rolled back
        constraint = error.orig.diag.constraint_name
        if constraint == "uq_one_active":
         raise HTTPException(409, "You already have an active booking")
        if constraint == "reservations_user_id_fkey":
         raise HTTPException(401, "Invalid or expired token")
        raise

def settle(payment_id: int, result: str):
    with Session.begin() as s:
        p = s.get(Payment, payment_id)
        r = s.get(Reservation, p.reservation_id, with_for_update=True)
        if r.status != "CONFIRMING":
            return  # already settled
        if result == "success":
            p.status, r.status = "SUCCEEDED", "CONFIRMED"
            _move(s, r.id, "sold")
        elif result == "fail":
            p.status, r.status = "FAILED", "FAILED"
            _move(s, r.id, "available")
        else:  # timeout: we don't know yet, so keep the tickets locked
            p.status = "UNKNOWN"

def pay(user_id: int, reservation_id: int, key: str, outcome: str) -> dict:
    key = f"{reservation_id}:{key}"
    with Session.begin() as s:
        r = s.get(Reservation, reservation_id, with_for_update=True)
        if not r or r.user_id != user_id:
            raise HTTPException(404, "Booking not found")
        p = s.scalar(select(Payment).where(Payment.idempotency_key == key))
        new = p is None
        if new:
            live = s.scalar(select(Reservation.expires_at > func.now()).where(Reservation.id == r.id))
            if r.status != "HELD" or not live:
                raise HTTPException(409, "Hold expired or booking not payable")
            r.status = "CONFIRMING"
            amount = sum(i.quantity * i.unit_price_inr for i in
                         s.scalars(select(Item).where(Item.reservation_id == r.id)))
            p = Payment(reservation_id=r.id, idempotency_key=key, amount_inr=amount)
            s.add(p)
            s.flush()
    if new:  # the gateway is called outside any database transaction
        settle(p.id, outcome)  # mock gateway: the caller picks the answer
    with Session() as s:
        return {"payment": s.get(Payment, p.id).status,
                "booking": s.get(Reservation, reservation_id).status}

def reconcile(older_than=timedelta(seconds=30)):
    with Session() as s:
        stuck = s.execute(select(Payment.id, Payment.status).where(
            Payment.status.in_(["PENDING", "UNKNOWN"]),
            Payment.created_at <= func.now() - older_than)).all()
    for payment_id, status in stuck:
        # Mock gateway lookup: a timeout was charged; a crash before any answer was not.
        settle(payment_id, "success" if status == "UNKNOWN" else "fail")
