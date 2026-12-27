from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from .db import Session
from .models import Concert, TicketSection

app = FastAPI(title="SeatRush")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/concerts/{concert_id}/sections")
def sections(concert_id: int):
    with Session() as s:
        if not s.get(Concert, concert_id):
            raise HTTPException(404, "Concert not found")
        rows = s.scalars(select(TicketSection).where(TicketSection.concert_id == concert_id)
                         .order_by(TicketSection.id))
        keys = ("id", "code", "name", "price_inr", "total", "available", "held", "sold")
        return [{k: getattr(r, k) for k in keys} for r in rows]
