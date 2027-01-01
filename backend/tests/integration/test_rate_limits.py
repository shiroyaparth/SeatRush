import redis

from app import auth, ratelimit

def reserve(client, user_id, section_id):
    return client.post("/reservations", json={"section_id": section_id, "quantity": 1},
                       headers={"Authorization": f"Bearer {auth.make_token(user_id)}"})

def test_one_user_is_limited_without_affecting_others(client, world):
    section, users = world
    codes = [reserve(client, users[0], section).status_code for _ in range(ratelimit.HOLDS)]
    assert codes == [201] + [409] * (ratelimit.HOLDS - 1)
    blocked = reserve(client, users[0], section)
    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= ratelimit.HOLD_WINDOW
    assert reserve(client, users[1], section).status_code == 201

def test_one_address_cannot_register_unlimited_accounts(client):
    def register(i):
        return client.post("/register", json={"email": f"{i}@x.com", "password": "12345678"})

    codes = [register(i).status_code for i in range(11)]
    assert codes == [201] * 10 + [429]

def test_booking_continues_when_redis_is_down(client, world, monkeypatch):
    monkeypatch.setattr(ratelimit, "store", redis.Redis(port=1, socket_connect_timeout=0.1))
    section, users = world
    assert reserve(client, users[0], section).status_code == 201