import hashlib
import hmac
from typing import Literal
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import redis

from fastapi import (
    Depends, FastAPI, Header, HTTPException, Path, Request, Response, Query
)
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from . import auth, booking, cache, config, ratelimit , waiting_room
from .db import Session
from .models import Concert, Reservation, TicketSection, User , Payment, ReservationItem
import json

app = FastAPI(title="SeatRush")
MAX_ID = 2**31 - 1

@app.exception_handler(RequestValidationError)
def invalid_request(request, error: RequestValidationError):
    """Never echo the input: it may hold a password or text that cannot be encoded."""
    details = [{"loc": e["loc"], "msg": e["msg"]} for e in error.errors()]
    return JSONResponse({"detail": details}, status_code=422)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/concerts/{concert_id}/sections")
def sections(concert_id: int = Path(ge=1, le=MAX_ID)):
    body = cache.get(concert_id)

    if body is None:
        rows = booking.list_sections(concert_id)

        if rows is None:
            raise HTTPException(404, "Concert not found")

        body = json.dumps(rows)
        cache.put(concert_id, body)

    return Response(body, media_type="application/json")

class Account(BaseModel):
    email: str = Field(pattern=r"^[^@\s\x00]+@[^@\s\x00]+$")
    password: str = Field(min_length=8, max_length=128)

class Hold(BaseModel):
    section_id: int = Field(ge=1, le=MAX_ID)
    quantity: int = Field(ge=1, le=10)

class Pay(BaseModel):
    outcome: Literal["success", "fail", "timeout", "timeout_lost"] = "success"

@app.post("/register", status_code=201)
def register(request: Request, a: Account):
    ratelimit.limit(f"register:{request.client.host}",
                    ratelimit.REGISTRATIONS, ratelimit.REGISTRATION_WINDOW)
    try:
        with Session.begin() as s:
            s.add(User(email=a.email.lower(), password_hash=auth.hash_password(a.password)))
    except IntegrityError:
        raise HTTPException(409, "Email already registered")

@app.post("/login")
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
):
    address = request.client.host
    ratelimit.count_login_attempt(address, form.username)

    if "\x00" in form.username:
        raise HTTPException(401, "Wrong email or password")

    with Session() as s:
        u = s.scalar(select(User).where(User.email == form.username.lower()))

    if not u or not auth.check_password(form.password, u.password_hash):
        raise HTTPException(401, "Wrong email or password")

    ratelimit.login_succeeded(address, form.username)

    return {
        "access_token": auth.make_token(u.id),
        "token_type": "bearer",
    }
@app.post("/reservations", status_code=201)
def reserve(h: Hold, user: int = Depends(auth.current_user)):
    ratelimit.limit(f"hold:{user}", ratelimit.HOLDS, ratelimit.HOLD_WINDOW)
    return {"reservation_id": booking.hold(user, h.section_id, h.quantity)}

@app.post("/reservations/{reservation_id}/pay")
def pay(
    body: Pay,
    response: Response,
    reservation_id: int = Path(ge=1, le=MAX_ID),
    user: int = Depends(auth.current_user),
    idempotency_key: str = Header(min_length=8, max_length=64),
):
    if not config.mock_payments_allowed():
        raise HTTPException(503, "No payment provider is configured")

    result = booking.pay(
        user,
        reservation_id,
        idempotency_key,
        body.outcome,
    )

    if result["booking"] == "CONFIRMING":
        response.status_code = 202

    return result
@app.get("/reservations")
def my_bookings(user: int = Depends(auth.current_user)):
    booking.expire()
    with Session() as s:
        rows = s.scalars(select(Reservation).where(Reservation.user_id == user).order_by(Reservation.id))
        return [{"id": r.id, "quantity": r.quantity, "status": r.status, "expires_at": r.expires_at}
                for r in rows]
class Notice(BaseModel):
    reference: str = Field(max_length=100, pattern=r"^[^\x00]+$")


async def raw_body(request: Request) -> bytes:
    return await request.body()


@app.post("/webhooks/payment", status_code=204)
def payment_webhook(
    body: bytes = Depends(raw_body),
    x_signature: str = Header(),
):
    secret = config.webhook_secret()

    if not secret:
        raise HTTPException(503, "Webhook is not configured")

    expected = hmac.new(
        secret.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(
        x_signature.encode(),
        expected.encode(),
    ):
        raise HTTPException(401, "Bad signature")

    try:
        notice = Notice.model_validate_json(body)
    except ValidationError:
        raise HTTPException(422, "Invalid notification")

    booking.check_payment(notice.reference)

@app.get("/reservations/{reservation_id}")
def reservation_status(reservation_id: int = Path(ge=1, le=MAX_ID),
                       user: int = Depends(auth.current_user)):
    """Read-only, so clients can poll it cheaply while a payment is unresolved."""
    with Session() as s:
        r = s.get(Reservation, reservation_id)
        if not r or r.user_id != user:  # same answer, so IDs reveal nothing
            raise HTTPException(404, "Booking not found")
        overdue = s.scalar(select(Reservation.expires_at <= func.now()).where(Reservation.id == r.id))
        payment = s.scalar(select(Payment.status).where(Payment.reservation_id == r.id)
                           .order_by(Payment.id.desc()).limit(1))
        items = s.scalars(select(ReservationItem).where(ReservationItem.reservation_id == r.id))
        return {"id": r.id, "quantity": r.quantity, "expires_at": r.expires_at,
                "status": "EXPIRED" if r.status == "HELD" and overdue else r.status,
                "payment": payment,
                "items": [{"section_id": i.section_id, "quantity": i.quantity} for i in items]}


class Join(BaseModel):
    concert_id: int = Field(ge=1, le=MAX_ID)


@app.exception_handler(redis.RedisError)
def redis_unavailable(request, error):
    return JSONResponse(
        {"detail": "The waiting room is temporarily unavailable"},
        status_code=503
    )


@app.post("/queue/join")
def join_queue(body: Join, user: int = Depends(auth.current_user)):
    with Session() as s:
        if not s.get(Concert, body.concert_id):
            raise HTTPException(404, "Concert not found")

    return {"position": waiting_room.join(body.concert_id, user)}


@app.get("/queue/status")
def queue_status(
    concert_id: int = Query(ge=1, le=MAX_ID),
    user: int = Depends(auth.current_user)
):
    """Redis only, so thousands of people can poll without touching PostgreSQL."""
    position = waiting_room.position(concert_id, user)

    if position is None:
        raise HTTPException(404, "You are not in the queue")

    return {"position": position}