"""Mock payment provider. It commits in its own transaction, like a real remote service."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from .db import Session
from .models import GatewayCharge as Charge

class GatewayTimeout(Exception):
    """No answer: the charge may or may not have happened."""

def _record(reference: str, status: str, amount_inr: int | None = None) -> str:
    """The first record for a reference wins. Returns the status that is stored."""
    with Session.begin() as s:
        s.execute(insert(Charge)
                  .values(reference=reference, status=status, amount_inr=amount_inr)
                  .on_conflict_do_nothing())
        return s.scalar(select(Charge.status).where(Charge.reference == reference))

def charge(reference: str, amount_inr: int, outcome: str = "success") -> str:
    if outcome == "timeout_lost":
        raise GatewayTimeout
    status = _record(reference, "FAILED" if outcome == "fail" else "SUCCEEDED", amount_inr)
    if outcome == "timeout":
        raise GatewayTimeout
    return status

def lookup(reference: str) -> str | None:
    with Session() as s:
        return s.scalar(select(Charge.status).where(Charge.reference == reference))

def cancel(reference: str) -> str:
    """Block future charges. If one was already recorded, returns its real status."""
    return _record(reference, "CANCELLED")