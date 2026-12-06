import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)


def run_migrations(engine: Engine) -> None:
    """
    Safely apply additive, non-destructive schema migrations on existing databases
    without deleting, dropping, or resetting any records.
    """
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    if "users" in existing_tables:
        user_columns = {col["name"] for col in inspector.get_columns("users")}
        if "role" not in user_columns:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'")
                )
            logger.info("Applied safe migration: added 'role' column to 'users' table.")

    if "therapist_connections" in existing_tables:
        conn_columns = {col["name"] for col in inspector.get_columns("therapist_connections")}
        if "share_full_report" not in conn_columns:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE therapist_connections "
                        "ADD COLUMN share_full_report BOOLEAN NOT NULL DEFAULT 0"
                    )
                )
            logger.info(
                "Applied safe migration: added 'share_full_report' column to 'therapist_connections' table."
            )
