"""Login throttling. Attempts are counted before the password check, so parallel guesses count."""
import hashlib
import os

import redis
from fastapi import HTTPException

WINDOW = 15 * 60  # seconds
PER_ACCOUNT = 5   # per client address and email
PER_ADDRESS = 30  # per client address, across all emails

store = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                             socket_connect_timeout=1, socket_timeout=1)

def _keys(address: str, email: str) -> tuple[str, str]:
    account = hashlib.sha256(f"{address}|{email.lower()}".encode()).hexdigest()
    return f"login:account:{account}", f"login:address:{address}"

def count_login_attempt(address: str, email: str) -> None:
    try:
        for key, limit in zip(_keys(address, email), (PER_ACCOUNT, PER_ADDRESS)):
            count, _, ttl = (store.pipeline()
                             .incr(key).expire(key, WINDOW, nx=True).ttl(key).execute())
            if count > limit:
                raise HTTPException(429, "Too many login attempts. Try again later.",
                                    headers={"Retry-After": str(ttl)})
    except redis.RedisError:  # without the counter, guessing would be unlimited
        raise HTTPException(503, "Login is temporarily unavailable")

def login_succeeded(address: str, email: str) -> None:
    account, per_address = _keys(address, email)
    try:
        store.pipeline().delete(account).decr(per_address).execute()
    except redis.RedisError:
        pass  # the counters expire on their own

HOLDS, HOLD_WINDOW = 20, 60                     # per user per minute
REGISTRATIONS, REGISTRATION_WINDOW = 10, 3600   # per client address per hour

def limit(name: str, maximum: int, window: int) -> None:
    """For booking and registration. Unlike login, allow the request if Redis is down."""
    try:
        count, _, ttl = (store.pipeline()
                         .incr(name).expire(name, window, nx=True).ttl(name).execute())
    except redis.RedisError:
        return  # the database still enforces every booking rule
    if count > maximum:
        raise HTTPException(429, "Too many requests. Try again later.",
                            headers={"Retry-After": str(ttl)})