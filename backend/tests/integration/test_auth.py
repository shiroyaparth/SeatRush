import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import app

BACKEND = Path(__file__).resolve().parents[2]
LEAKED = "dev-only-secret-change-before-deploying-it"

@pytest.mark.parametrize("secret", [None, "too-short", LEAKED])
def test_app_refuses_to_start_with_an_unsafe_jwt_secret(secret):
    env = {k: v for k, v in os.environ.items() if k != "JWT_SECRET"}
    if secret:
        env["JWT_SECRET"] = secret
    result = subprocess.run([sys.executable, "-c", "import app.main"],
                            cwd=BACKEND, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "JWT_SECRET must be" in result.stderr

def test_token_signed_with_the_old_public_secret_is_rejected():
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    token = jwt.encode({"sub": "1", "exp": exp}, LEAKED, algorithm="HS256")
    response = TestClient(app).get("/reservations", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_null_character_in_email_is_rejected_cleanly(client):
    account = {"email": "a\u0000@b.com", "password": "12345678"}
    assert client.post("/register", json=account).status_code == 422
    login = {"username": "a\u0000@b.com", "password": "12345678"}
    assert client.post("/login", data=login).status_code == 401

def test_login_issues_a_working_token_only_for_the_right_password(client):
    account = {"email": "a@b.com", "password": "right-password"}
    assert client.post("/register", json=account).status_code == 201
    wrong = {"username": "a@b.com", "password": "wrong-password"}
    assert client.post("/login", data=wrong).status_code == 401
    right = {"username": "a@b.com", "password": "right-password"}
    token = client.post("/login", data=right).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/reservations", headers=headers).status_code == 200
    
@pytest.mark.parametrize("body", [
    b'{"email":"\\ud800@b.com","password":"12345678"}',
    b'{"email":"a@b.com","password":"\\ud8001234567"}',
])
def test_invalid_unicode_in_registration_returns_422(client, body):
    headers = {"Content-Type": "application/json"}
    assert client.post("/register", content=body, headers=headers).status_code == 422