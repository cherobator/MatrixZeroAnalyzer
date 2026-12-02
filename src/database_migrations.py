"""Запуск миграций при инициализации базы приложения."""

from pathlib import Path

from alembic import command
from alembic.config import Config


def migration_config():
    root = Path(__file__).resolve().parents[1]
    return Config(str(root / "alembic.ini"))


def upgrade_database(engine):
    config = migration_config()
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
