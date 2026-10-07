from alembic import context
from sqlalchemy import create_engine

from app.db import url

engine = create_engine(url().replace("postgresql://", "postgresql+psycopg://", 1))
with engine.connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
