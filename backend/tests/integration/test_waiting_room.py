import pytest
import redis

from app import auth, main, waiting_room
from app.db import Session
from app.models import TicketSection

@pytest.fixture
def concert(world):
    """(concert_id, user_ids) for the private test concert."""
    section, users = world
    with Session() as s:
        return s.get(TicketSection, section).concert_id, users

def bearer(user_id):
    return {"Authorization": f"Bearer {auth.make_token(user_id)}"}

def join(client, concert_id, user_id):
    return client.post("/queue/join", json={"concert_id": concert_id}, headers=bearer(user_id))

def status(client, concert_id, user_id):
    return client.get("/queue/status", params={"concert_id": concert_id}, headers=bearer(user_id))

def test_positions_follow_arrival_order(client, concert):
    concert_id, users = concert
    for user in (users[5], users[2], users[9]):
        join(client, concert_id, user)
    positions = [status(client, concert_id, users[i]).json()["position"] for i in (5, 2, 9)]
    assert positions == [1, 2, 3]

def test_joining_again_keeps_the_same_place(client, concert):
    concert_id, users = concert
    join(client, concert_id, users[0])
    join(client, concert_id, users[1])
    assert join(client, concert_id, users[0]).json() == {"position": 1}

def test_status_does_not_touch_the_database(client, concert, monkeypatch):
    concert_id, users = concert
    join(client, concert_id, users[0])

    def forbidden(*args):
        raise AssertionError("status used the database")

    monkeypatch.setattr(main, "Session", forbidden)
    assert status(client, concert_id, users[0]).status_code == 200

def test_unknown_places_and_concerts_return_404(client, concert):
    concert_id, users = concert
    assert status(client, concert_id, users[0]).status_code == 404  # never joined
    assert join(client, 999_999, users[0]).status_code == 404

def test_queue_requires_login(client, concert):
    assert client.post("/queue/join", json={"concert_id": concert[0]}).status_code == 401

def test_queue_is_unavailable_when_redis_is_down(client, concert, monkeypatch):
    concert_id, users = concert
    monkeypatch.setattr(waiting_room, "store", redis.Redis(port=1, socket_connect_timeout=0.1))
    assert join(client, concert_id, users[0]).status_code == 503
    assert status(client, concert_id, users[0]).status_code == 503