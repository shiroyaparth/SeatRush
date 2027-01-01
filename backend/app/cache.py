"""Short-lived copy of the section listing. It never decides who gets a ticket."""

import os
import redis

TTL_MS = 1000

store = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    socket_connect_timeout=0.2,
    socket_timeout=0.2,
)

def key(concert_id: int) -> str:
    return f"sections:{concert_id}"

def get(concert_id: int) -> bytes | None:
    try:
        return store.get(key(concert_id))
    except redis.RedisError:
        return None

def put(concert_id: int, body: str) -> None:
    try:
        store.set(key(concert_id), body, px=TTL_MS)
    except redis.RedisError:
        pass
