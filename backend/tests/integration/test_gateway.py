import pytest

from app import gateway

def test_the_same_reference_is_charged_only_once():
    assert gateway.charge("r1", 100, "success") == "SUCCEEDED"
    assert gateway.charge("r1", 100, "fail") == "SUCCEEDED"
    assert gateway.lookup("r1") == "SUCCEEDED"

def test_cancel_blocks_a_later_charge():
    assert gateway.cancel("r1") == "CANCELLED"
    assert gateway.charge("r1", 100) == "CANCELLED"

def test_cancel_cannot_undo_a_successful_charge():
    gateway.charge("r1", 100)
    assert gateway.cancel("r1") == "SUCCEEDED"

@pytest.mark.parametrize("outcome, recorded", [("timeout", "SUCCEEDED"), ("timeout_lost", None)])
def test_a_timeout_hides_whether_the_charge_happened(outcome, recorded):
    with pytest.raises(gateway.GatewayTimeout):
        gateway.charge("r1", 100, outcome)
    assert gateway.lookup("r1") == recorded