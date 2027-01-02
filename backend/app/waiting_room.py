"""A first-come, first-served queue in Redis. It controls access, never ticket ownership."""
import os

import redis

TTL = 24 * 60 * 60  # seconds; unused queues clean themselves up

store = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"),
                             socket_connect_timeout=1, socket_timeout=1)

# Runs atomically inside Redis, so arrival order cannot be shuffled by parallel requests.
JOIN = """
if not redis.call('ZSCORE', KEYS[1], ARGV[1]) then
    redis.call('ZADD', KEYS[1], redis.call('INCR', KEYS[2]), ARGV[1])
end
redis.call('EXPIRE', KEYS[1], ARGV[2])
redis.call('EXPIRE', KEYS[2], ARGV[2])
return redis.call('ZRANK', KEYS[1], ARGV[1]) + 1
"""

def keys(concert_id: int) -> tuple[str, str]:
    return f"queue:{concert_id}", f"queue:{concert_id}:sequence"

def join(concert_id: int, user_id: int) -> int:
    """Returns the position, starting at 1. Joining again keeps the place."""
    return store.eval(JOIN, 2, *keys(concert_id), user_id, TTL)

def position(concert_id: int, user_id: int) -> int | None:
    rank = store.zrank(keys(concert_id)[0], user_id)
    return None if rank is None else rank + 1