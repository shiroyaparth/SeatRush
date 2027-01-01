"""All inventory changes. Lock order everywhere: reservation first, then section."""
from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from .db import Session
from .models import (
    Concert,
    Payment,
    Reservation,
    ReservationItem as Item,
    TicketSection as Section,
)
import logging
from . import gateway

HOLD = timedelta(minutes=5)
log = logging.getLogger(__name__)
BATCH = 500  # holds released per transaction

def expire() -> int:
    """Release every overdue hold, one short transaction per batch."""
    total = 0
    while True:
        released = _expire_batch()
        total += released
        if released < BATCH:
            break
    if total:
        log.info("expired_holds=%s", total)
    return total

def _move(s, reservation_id: int, to: str):
    """Move a reservation's held tickets to 'available' or 'sold'."""
    items = s.scalars(select(Item).where(Item.reservation_id == reservation_id).order_by(Item.section_id))
    for i in items:
        column = getattr(Section, to)
        s.execute(update(Section).where(Section.id == i.section_id)
                  .values({Section.held: Section.held - i.quantity, column: column + i.quantity}))

def _expire_batch() -> int:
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

def list_sections(concert_id: int) -> list[dict] | None:
    """Read-only. Tickets in overdue holds are counted as available."""

    overdue = (
        select(
            Item.section_id,
            func.sum(Item.quantity).label("quantity"),
        )
        .join(Reservation, Reservation.id == Item.reservation_id)
        .where(
            Reservation.status == "HELD",
            Reservation.expires_at <= func.now(),
        )
        .group_by(Item.section_id)
        .subquery()
    )

    with Session() as s:
        if not s.get(Concert, concert_id):
            return None

        rows = s.execute(
            select(
                Section,
                func.coalesce(overdue.c.quantity, 0),
            )
            .outerjoin(overdue, overdue.c.section_id == Section.id)
            .where(Section.concert_id == concert_id)
            .order_by(Section.id)
        ).all()

    return [
        {
            "id": x.id,
            "code": x.code,
            "name": x.name,
            "price_inr": x.price_inr,
            "total": x.total,
            "available": x.available + q,
            "held": x.held - q,
            "sold": x.sold,
        }
        for x, q in rows
    ]

def _try_hold(user_id: int, section_id: int, quantity: int) -> int:
    
    if not 1 <= quantity <= 10:
        raise HTTPException(422, "Choose 1 to 10 tickets")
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

def hold(user_id: int, section_id: int, quantity: int) -> int:
    """Release overdue holds only if they might be what is blocking this one."""
    try:
        return _try_hold(user_id, section_id, quantity)
    except HTTPException as refusal:
        if refusal.status_code != 409 or not expire():
            raise
    return _try_hold(user_id, section_id, quantity)

def settle(payment_id: int, status: str):
    """Apply the gateway's final answer. Safe to call more than once."""
    with Session.begin() as s:
        p = s.get(Payment, payment_id)
        r = s.get(Reservation, p.reservation_id, with_for_update=True)
        if r.status != "CONFIRMING":
            return  # already settled
        if status == "SUCCEEDED":
            p.status, r.status = "SUCCEEDED", "CONFIRMED"
            _move(s, r.id, "sold")
        else:  # FAILED or CANCELLED: the gateway guarantees no money was taken
            p.status, r.status = "FAILED", "FAILED"
            _move(s, r.id, "available")
        log.info("booking=%s payment=%s", r.id, p.status)

def check_payment(reference: str):
    """A webhook is only a hint: the answer comes from the gateway's own record."""
    with Session() as s:
        payment_id = s.scalar(select(Payment.id).where(Payment.idempotency_key == reference))
    status = gateway.lookup(reference)
    if payment_id and status:
        settle(payment_id, status)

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
        try:
            status = gateway.charge(key, p.amount_inr, outcome)
        except gateway.GatewayTimeout:
            with Session.begin() as s:  # only if nothing has settled it meanwhile
                s.execute(update(Payment).where(Payment.id == p.id, Payment.status == "PENDING")
                          .values(status="UNKNOWN"))
        else:
            settle(p.id, status)
    with Session() as s:  # runs for new and repeated requests alike
        return {"payment": s.get(Payment, p.id).status,
                "booking": s.get(Reservation, reservation_id).status}

def reconcile(older_than=timedelta(seconds=30)):
    with Session() as s:
        stuck = s.execute(select(Payment.id, Payment.idempotency_key).where(
            Payment.status.in_(["PENDING", "UNKNOWN"]),
            Payment.created_at <= func.now() - older_than)).all()
    for payment_id, reference in stuck:
        try:
            # returns the real result if charged, otherwise blocks any later charge
            settle(payment_id, gateway.cancel(reference))
        except Exception:  # keep the tickets locked and try again on the next run
            log.exception("Could not reconcile payment %s", payment_id)
