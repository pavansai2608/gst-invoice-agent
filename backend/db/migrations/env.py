"""Alembic environment: uses the same settings as the app."""

from alembic import context

from backend.config import get_settings
from backend.db.models import Base
from backend.db.session import build_engine

with build_engine(get_settings()).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
