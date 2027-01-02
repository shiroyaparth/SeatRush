from loadtest.errors import describe

def test_errors_that_differ_only_by_address_group_together():
    first = ConnectionError("pool <object at 0x7f1a2b> refused")
    second = ConnectionError("pool <object at 0x9c3d4e> refused")
    assert describe(first) == describe(second)
    assert describe(first).startswith("ConnectionError: ")
    assert "refused" in describe(first)

def test_long_messages_keep_the_cause_at_the_end():
    assert describe(ConnectionError("x" * 500 + " actual cause")).endswith("actual cause")