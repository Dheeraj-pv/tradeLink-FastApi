import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Add the app directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import your Base and models
from app.core.config import settings
from app.core.database import Base

# Interpret the config file for Python logging
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set the URL directly from settings - THIS BYPASSES THE INTERPOLATION ISSUE
config.set_main_option("sqlalchemy.url", settings.DATABASE_SYNC_URL)

# This is the metadata that Alembic will use
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
