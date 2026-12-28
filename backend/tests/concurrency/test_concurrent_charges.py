from concurrent.futures import ThreadPoolExecutor

from app import gateway

def test_charge_and_cancel_racing_always_agree_on_the_result():
    with ThreadPoolExecutor(2) as pool:
        for i in range(30):
            charged = pool.submit(gateway.charge, f"r{i}", 100)
            cancelled = pool.submit(gateway.cancel, f"r{i}")
            assert charged.result() == cancelled.result() == gateway.lookup(f"r{i}")