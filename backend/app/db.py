import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

URL = os.getenv("DATABASE_URL", "postgresql+psycopg://seatrush:seatrush@localhost:5434/seatrush")
def pool_settings() -> dict:
    """Per process: total connections = processes x (pool_size + max_overflow)."""
    return {"pool_size": int(os.getenv("DB_POOL_SIZE", "5")),
            "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "10"))}

engine = create_engine(URL, pool_pre_ping=True, **pool_settings())
Session = sessionmaker(engine, expire_on_commit=False)
