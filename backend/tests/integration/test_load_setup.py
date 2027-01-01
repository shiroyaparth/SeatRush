import csv

import pytest

from loadtest import prepare

@pytest.mark.parametrize("name", ["seatrush", "seatrush_test"])
def test_load_setup_refuses_any_other_database(name):
    with pytest.raises(SystemExit):
        prepare.require_load_database(name)

def test_load_setup_creates_users_with_working_tokens(client, tmp_path):
    path = tmp_path / "users.csv"
    prepare.create_users(3, path)
    tokens = [row["token"] for row in csv.DictReader(path.open())]
    assert len(set(tokens)) == 3
    for token in tokens:
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/reservations", headers=headers).status_code == 200