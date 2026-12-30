from app.db import pool_settings

def test_connection_pool_is_configurable(monkeypatch):
    monkeypatch.setenv("DB_POOL_SIZE", "10")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "5")
    assert pool_settings() == {"pool_size": 10, "max_overflow": 5}