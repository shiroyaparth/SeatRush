"""Shared fixtures. Tests run only against a dedicated PostgreSQL test database."""
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url

# Must run before anything imports app.db, which reads DATABASE_URL once.
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://seatrush:seatrush@localhost:5434/seatrush_test",
)
if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
    raise RuntimeError("Refusing to run: the test database name must end with _test")
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest
import redis
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, select, text

from app.db import Session, engine
from app.models import Base, Concert, Payment, Reservation, ReservationItem, TicketSection, User
from app.seed import seed
os.environ["JWT_SECRET"] = "test-only-jwt-secret-never-used-outside-pytest"
os.environ["ALLOW_MOCK_PAYMENTS"] = "true"
os.environ["PAYMENT_WEBHOOK_SECRET"] = "test-only-webhook-secret-never-used-outside-pytest"
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15")
if not TEST_REDIS_URL.endswith("/15"):
    raise RuntimeError("Refusing to run: tests may only use Redis database 15")
os.environ["REDIS_URL"] = TEST_REDIS_URL
BACKEND = Path(__file__).resolve().parents[1]

@pytest.fixture(scope="session", autouse=True)
def schema():
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(config, "head")

@pytest.fixture(autouse=True)
def empty_database(schema):
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

@pytest.fixture
def seeded():
    seed()

@pytest.fixture
def world():
    """A private concert with 10 tickets and 100 users, removed afterwards."""
    tag = uuid.uuid4().hex
    with Session.begin() as s:
        c = Concert(name=tag, venue="test", starts_at=datetime.now(timezone.utc))
        users = [User(email=f"{i}-{tag}@test", password_hash="x") for i in range(100)]
        s.add_all([c, *users]); s.flush()
        sec = TicketSection(concert_id=c.id, code="t", name="t", price_inr=100, total=10, available=10)
        s.add(sec)
    ids = [u.id for u in users]
    yield sec.id, ids
    with Session.begin() as s:
        res = select(Reservation.id).where(Reservation.concert_id == c.id)
        for model in (Payment, ReservationItem):
            s.execute(delete(model).where(model.reservation_id.in_(res)))
        for model in (Reservation, TicketSection):
            s.execute(delete(model).where(model.concert_id == c.id))
        s.execute(delete(Concert).where(Concert.id == c.id))
        s.execute(delete(User).where(User.id.in_(ids)))

@pytest.fixture
def counts():
    """Return a function giving (available, held, sold) for a section."""
    def read(section_id):
        with Session() as s:
            x = s.get(TicketSection, section_id)
            return x.available, x.held, x.sold
    return read

@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app, raise_server_exceptions=False)

@pytest.fixture(autouse=True)
def empty_redis():
    redis.Redis.from_url(TEST_REDIS_URL).flushdb()