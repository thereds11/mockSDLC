from logging.config import fileConfig
from sqlalchemy import create_engine
from alembic import context
import os
import sys

# Add app to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)) + "/..")

from app.db import Base, DATABASE_URL  # type: ignore
from app import models  # noqa: import models so tables are registered

config = context.config
fileConfig(config.config_file_name)

target_metadata = Base.metadata

def run_migrations_offline():
    url = DATABASE_URL
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    engine = create_engine(DATABASE_URL)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
