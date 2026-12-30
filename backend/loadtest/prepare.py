"""Reset the load database and write one token per virtual user.

Tokens skip /login, so the login limit stays strict. They expire after one hour.
"""
import argparse
import csv
from pathlib import Path

from sqlalchemy import insert, text

from app.auth import make_token
from app.db import Session, engine
from app.models import Base, User
from app.seed import seed

TOKENS = Path(__file__).with_name("users.csv")

def require_load_database(name: str) -> None:
    if not name.endswith("_load"):
        raise SystemExit(f"Refusing to erase '{name}': the database name must end with _load")

def create_users(count: int, path: Path) -> None:
    rows = [{"email": f"load-{i}@load.test", "password_hash": "!"} for i in range(count)]  # no password
    with Session.begin() as s:
        ids = s.scalars(insert(User).returning(User.id), rows).all()
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["token"])
        writer.writerows([make_token(user_id)] for user_id in ids)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=1000)
    count = parser.parse_args().users
    require_load_database(engine.url.database)
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    seed()
    create_users(count, TOKENS)
    print(f"{count} users ready")

if __name__ == "__main__":
    main()