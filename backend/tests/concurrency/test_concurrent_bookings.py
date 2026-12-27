from concurrent.futures import ThreadPoolExecutor
from fastapi import HTTPException
from app import booking

def attempt(user, section, quantity):
    try:
        return booking.hold(user, section, quantity)
    except HTTPException:
        return None


def test_100_simultaneous_users_cannot_oversell_a_section(world, counts):
    section, users = world
    with ThreadPoolExecutor(30) as pool:
        won = list(pool.map(lambda u: attempt(u, section, 5), users))
    assert sum(r is not None for r in won) == 2
    assert counts(section) == (0, 10, 0)


def test_simultaneous_requests_from_one_user_create_only_one_hold(world, counts):
    section, users = world
    with ThreadPoolExecutor(10) as pool:
        won = list(pool.map(lambda _: attempt(users[0], section, 1), range(10)))
    assert sum(r is not None for r in won) == 1
    assert counts(section) == (9, 1, 0)
