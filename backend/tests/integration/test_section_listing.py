from datetime import datetime, timedelta, timezone

import redis
from sqlalchemy import update

from app import booking, cache
from app.db import Session
from app.models import Reservation, TicketSection


def listing(client, section_id):
    with Session() as s:
        concert_id = s.get(TicketSection, section_id).concert_id

    response = client.get(f"/concerts/{concert_id}/sections")
    assert response.status_code == 200

    row = response.json()[0]
    return concert_id, (row["available"], row["held"], row["sold"])


def test_listing_is_cached_for_at_most_one_second(client, world):
    section, users = world

    concert_id, before = listing(client, section)

    booking.hold(users[0], section, 2)

    assert listing(client, section)[1] == before

    assert 0 < cache.store.pttl(cache.key(concert_id)) <= 1000

    cache.store.delete(cache.key(concert_id))

    assert listing(client, section)[1] == (8, 2, 0)


def test_overdue_hold_is_listed_as_available_without_a_write(
    client, world, counts
):
    section, users = world

    reservation = booking.hold(users[0], section, 2)

    with Session.begin() as s:
        s.execute(
            update(Reservation)
            .where(Reservation.id == reservation)
            .values(
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
            )
        )

    assert listing(client, section)[1] == (10, 0, 0)

    assert counts(section) == (8, 2, 0)


def test_listing_works_when_redis_is_down(client, world, monkeypatch):
    monkeypatch.setattr(
        cache,
        "store",
        redis.Redis(port=1, socket_connect_timeout=0.1),
    )

    assert listing(client, world[0])[1] == (10, 0, 0)
