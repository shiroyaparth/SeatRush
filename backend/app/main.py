from typing import Literal
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from . import auth, booking
from .db import Session
from .models import Concert, Reservation, TicketSection, User

app = FastAPI(title="SeatRush")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/concerts/{concert_id}/sections")
def sections(concert_id: int):
    booking.expire()
    with Session() as s:
        if not s.get(Concert, concert_id):
            raise HTTPException(404, "Concert not found")
        rows = s.scalars(select(TicketSection).where(TicketSection.concert_id == concert_id)
                         .order_by(TicketSection.id))
        keys = ("id", "code", "name", "price_inr", "total", "available", "held", "sold")
        return [{k: getattr(r, k) for k in keys} for r in rows]

class Account(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)

class Hold(BaseModel):
    section_id: int
    quantity: int = Field(ge=1, le=10)

class Pay(BaseModel):
    outcome: Literal["success", "fail", "timeout"] = "success"

@app.post("/register", status_code=201)
def register(a: Account):
    try:
        with Session.begin() as s:
            s.add(User(email=a.email.lower(), password_hash=auth.hash_password(a.password)))
    except IntegrityError:
        raise HTTPException(409, "Email already registered")

@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    with Session() as s:
        u = s.scalar(select(User).where(User.email == form.username.lower()))
    if not u or not auth.check_password(form.password, u.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"access_token": auth.make_token(u.id), "token_type": "bearer"}

@app.post("/reservations", status_code=201)
def reserve(h: Hold, user: int = Depends(auth.current_user)):
    return {"reservation_id": booking.hold(user, h.section_id, h.quantity)}

@app.post("/reservations/{reservation_id}/pay")
def pay(reservation_id: int, body: Pay, user: int = Depends(auth.current_user),
        idempotency_key: str = Header(min_length=8, max_length=64)):
    return booking.pay(user, reservation_id, idempotency_key, body.outcome)

@app.get("/reservations")
def my_bookings(user: int = Depends(auth.current_user)):
    booking.expire()
    with Session() as s:
        rows = s.scalars(select(Reservation).where(Reservation.user_id == user).order_by(Reservation.id))
        return [{"id": r.id, "quantity": r.quantity, "status": r.status, "expires_at": r.expires_at}
                for r in rows]
