from datetime import datetime
from sqlalchemy import CheckConstraint as Check, DateTime, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column as col

class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = col(primary_key=True)
    email: Mapped[str] = col(unique=True)
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = col(server_default=func.now())

class Concert(Base):
    __tablename__ = "concerts"
    id: Mapped[int] = col(primary_key=True)
    name: Mapped[str] = col(unique=True)
    venue: Mapped[str]
    starts_at: Mapped[datetime]

class TicketSection(Base):
    __tablename__ = "ticket_sections"
    id: Mapped[int] = col(primary_key=True)
    concert_id: Mapped[int] = col(ForeignKey("concerts.id"))
    code: Mapped[str]   # matches the SVG element id
    name: Mapped[str]
    price_inr: Mapped[int]
    total: Mapped[int]
    available: Mapped[int]
    held: Mapped[int] = col(default=0)
    sold: Mapped[int] = col(default=0)
    __table_args__ = (
        UniqueConstraint("concert_id", "code"),
        Check("available >= 0 AND held >= 0 AND sold >= 0", name="ck_not_negative"),
        Check("available + held + sold = total", name="ck_adds_up"),
    )

class Reservation(Base):
    __tablename__ = "reservations"
    id: Mapped[int] = col(primary_key=True)
    user_id: Mapped[int] = col(ForeignKey("users.id"), index=True)
    concert_id: Mapped[int] = col(ForeignKey("concerts.id"))
    quantity: Mapped[int]
    status: Mapped[str] = col(default="HELD")
    expires_at: Mapped[datetime]
    created_at: Mapped[datetime] = col(server_default=func.now())
    __table_args__ = (
        Check("quantity BETWEEN 1 AND 10", name="ck_quantity"),
        Check("status IN ('HELD','CONFIRMING','CONFIRMED','FAILED','EXPIRED')", name="ck_res_status"),
        # one active booking per user per concert, even under simultaneous requests
        Index("uq_one_active", "user_id", "concert_id", unique=True,
              postgresql_where=text("status IN ('HELD','CONFIRMING')")),
        Index("ix_expiry", "expires_at", postgresql_where=text("status = 'HELD'")),
    )

class ReservationItem(Base):
    __tablename__ = "reservation_items"
    id: Mapped[int] = col(primary_key=True)
    reservation_id: Mapped[int] = col(ForeignKey("reservations.id"))
    section_id: Mapped[int] = col(ForeignKey("ticket_sections.id"))
    quantity: Mapped[int]
    unit_price_inr: Mapped[int]  # price at the time of the hold
    __table_args__ = (UniqueConstraint("reservation_id", "section_id"),
                      Check("quantity BETWEEN 1 AND 10", name="ck_item_quantity"))

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = col(primary_key=True)
    reservation_id: Mapped[int] = col(ForeignKey("reservations.id"), index=True)
    idempotency_key: Mapped[str] = col(unique=True)
    amount_inr: Mapped[int]
    status: Mapped[str] = col(default="PENDING")
    created_at: Mapped[datetime] = col(server_default=func.now())
    __table_args__ = (
        Check("status IN ('PENDING','SUCCEEDED','FAILED','UNKNOWN','REFUNDED')", name="ck_pay_status"),)

class GatewayCharge(Base):
    """The mock provider's own records. SeatRush code reads them only through gateway.py."""
    __tablename__ = "gateway_charges"
    reference: Mapped[str] = col(primary_key=True)
    amount_inr: Mapped[int | None]  # empty when cancelled before any charge
    status: Mapped[str]
    created_at: Mapped[datetime] = col(server_default=func.now())
    __table_args__ = (
        Check("status IN ('SUCCEEDED','FAILED','CANCELLED')", name="ck_charge_status"),)