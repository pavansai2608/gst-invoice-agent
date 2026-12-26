"""Database connection."""

import logging

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from backend.config import Settings

logger = logging.getLogger(__name__)


def build_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        hide_parameters=True,  # keep invoice values out of database error messages
        connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
    )


def database_is_up(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        logger.error("Database check failed: %s", type(error).__name__)
        return False
    return True
