import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

URL = os.getenv("DATABASE_URL", "postgresql+psycopg://seatrush:seatrush@localhost:5434/seatrush")
engine = create_engine(URL, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)
