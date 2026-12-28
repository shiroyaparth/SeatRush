import os

_PUBLIC_SECRETS = {"dev-only-secret-change-before-deploying-it"}  # was committed to Git

def require_jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 32 or secret in _PUBLIC_SECRETS:
        raise RuntimeError("JWT_SECRET must be a private random value of at least 32 characters")
    return secret

def mock_payments_allowed() -> bool:
    """The mock gateway takes no money, so it must be switched on deliberately."""
    return os.getenv("ALLOW_MOCK_PAYMENTS") == "true"

def webhook_secret() -> str | None:
    secret = os.getenv("PAYMENT_WEBHOOK_SECRET", "")
    return secret if len(secret) >= 32 else None