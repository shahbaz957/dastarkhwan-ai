import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

# Load backend/.env no matter which folder the app is started from
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:password@localhost:5432/dastarkhwan",
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_order_schedule_schema() -> None:
    """Apply the additive column needed by scheduled-pickup orders."""
    inspector = inspect(engine)
    if "orders" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("orders")}
    if "start_preparing_at" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE orders ADD COLUMN start_preparing_at VARCHAR")
            )


def ensure_order_session_schema() -> None:
    """Apply the additive session ownership column for customer order access."""
    inspector = inspect(engine)
    if "orders" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("orders")}
    if "session_id" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE orders ADD COLUMN session_id VARCHAR"))


def ensure_inventory_block_schema() -> None:
    """Apply the additive inventory-block availability metadata column."""
    inspector = inspect(engine)
    if "inventory_blocks" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("inventory_blocks")}
    if "prior_available" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE inventory_blocks ADD COLUMN prior_available BOOLEAN NOT NULL DEFAULT TRUE")
            )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()