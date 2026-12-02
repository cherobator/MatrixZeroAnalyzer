"""Соединение с SQLite для команд Alembic."""

from alembic import context

from src.database import DB_PATH, Base, make_engine


def run_migrations(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Этим миграциям требуется подключение к SQLite.")

shared = context.config.attributes.get("connection")
if shared is not None:
    run_migrations(shared)
else:
    options = context.get_x_argument(as_dictionary=True)
    database = options.get("db_path", DB_PATH)
    engine = make_engine(database)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            run_migrations(connection)
    finally:
        engine.dispose()
