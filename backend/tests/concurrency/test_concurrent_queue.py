from concurrent.futures import ThreadPoolExecutor

from app import waiting_room

def test_simultaneous_joins_get_unique_positions():
    users = range(1, 101)
    with ThreadPoolExecutor(30) as pool:
        list(pool.map(lambda user: waiting_room.join(1, user), users))
    assert sorted(waiting_room.position(1, user) for user in users) == list(users)