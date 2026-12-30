
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from config import DATABASE_URL


# --------------------------------------------------
# PostgreSQL CONNECTION POOL
# --------------------------------------------------

engine = create_engine(
    DATABASE_URL,

    # Detect and replace stale connections.
    pool_pre_ping=True,

    # Recycle connections periodically.
    pool_recycle=300,

    # Keep the pool small for Render's limited resources.
    pool_size=3,
    max_overflow=2,

    # Avoid waiting indefinitely for a connection.
    pool_timeout=30,

    # Connection establishment timeout.
    connect_args={
        "connect_timeout": 10,
    },
)


# --------------------------------------------------
# DATABASE SESSION
# --------------------------------------------------

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


# --------------------------------------------------
# DECLARATIVE BASE
# --------------------------------------------------

class Base(DeclarativeBase):
    pass


# --------------------------------------------------
# FASTAPI DATABASE DEPENDENCY
# --------------------------------------------------

def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()
