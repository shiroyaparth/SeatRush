from app import auth, ratelimit
from app.db import Session
from app.models import User

def add_user(email):
    with Session.begin() as s:
        s.add(User(email=email, password_hash=auth.hash_password("right-password")))

def login(client, email, password="wrong-password"):
    return client.post("/login", data={"username": email, "password": password})

def test_sixth_attempt_is_blocked_even_with_the_right_password(client):
    add_user("a@x.com")
    assert [login(client, "a@x.com").status_code for _ in range(5)] == [401] * 5
    blocked = login(client, "a@x.com", "right-password")
    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= ratelimit.WINDOW

def test_successful_login_resets_the_account_counter(client):
    add_user("a@x.com")
    for _ in range(3):
        for _ in range(4):
            login(client, "a@x.com")
        assert login(client, "a@x.com", "right-password").status_code == 200

def test_one_address_cannot_try_unlimited_accounts(client):
    codes = [login(client, f"{i}@x.com").status_code for i in range(31)]
    assert codes == [401] * 30 + [429]

def test_login_is_closed_when_redis_is_unreachable(client, monkeypatch):
    import redis
    monkeypatch.setattr(ratelimit, "store", redis.Redis(port=1, socket_connect_timeout=0.1))
    assert login(client, "a@x.com").status_code == 503