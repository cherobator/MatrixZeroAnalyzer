"""Проверки статистики и миграций базы для уровня 3."""

import pytest
from alembic import command
from sqlalchemy import inspect

from src.database import make_engine
from src.database_migrations import migration_config, upgrade_database
from src.matrix_analytics import analyze_storage, demo_engine
from src.matrix_images import add_tag, save_preview
from src.matrix_repository import load_matrix, save_matrix
from src.web import create_app


INDEX = "ix_matrix_cell_matrix_id_value"


@pytest.fixture
def engine(tmp_path):
    engine = make_engine(tmp_path / "test.sqlite3")
    yield engine
    engine.dispose()


def run_revision(engine, operation, revision):
    config = migration_config()
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        config.attributes["connection"] = connection
        operation(config, revision)


def schema_version(engine):
    with engine.connect() as connection:
        return connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar_one()


def indexes(engine):
    return {entry["name"]: entry["column_names"]
            for entry in inspect(engine).get_indexes("matrix_cell")}


def test_migration_builds_empty_database(engine):
    upgrade_database(engine)
    assert schema_version(engine) == "0002"
    assert indexes(engine)[INDEX] == ["matrix_id", "value"]
    assert set(inspect(engine).get_table_names()) >= {
        "matrix", "matrix_cell", "analysis_result",
        "matrix_image", "tag", "matrix_tag",
    }


def test_migration_adopts_unversioned_database_without_losing_data(
    engine, tmp_path,
):
    run_revision(engine, command.upgrade, "0001")
    matrix_id = save_matrix(engine, "До миграции", [[0, 1], [1, 0]])
    add_tag(engine, matrix_id, "Исходная")
    save_preview(engine, matrix_id, tmp_path)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE alembic_version")

    before = load_matrix(engine, matrix_id)
    upgrade_database(engine)
    assert schema_version(engine) == "0002"
    assert load_matrix(engine, matrix_id) == before
    for table in ("matrix_image", "tag", "matrix_tag"):
        with engine.connect() as connection:
            assert connection.exec_driver_sql(
                f"SELECT COUNT(*) FROM {table}"
            ).scalar_one() == 1
    assert len(list(tmp_path.glob("*.svg"))) == 1


def test_migration_rejects_an_incomplete_schema(engine):
    run_revision(engine, command.upgrade, "0001")
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE matrix_image")
        connection.exec_driver_sql("DROP TABLE alembic_version")
    with pytest.raises(RuntimeError, match="Исходная схема неполная"):
        upgrade_database(engine)
    assert "alembic_version" not in inspect(engine).get_table_names()


def test_index_revision_is_reversible(engine):
    upgrade_database(engine)
    matrix_id = save_matrix(engine, "Сохраняется", [[0]])
    run_revision(engine, command.downgrade, "0001")
    assert schema_version(engine) == "0001"
    assert INDEX not in indexes(engine)
    upgrade_database(engine)
    assert INDEX in indexes(engine)
    assert load_matrix(engine, matrix_id)["values"] == [[0.0]]


def test_analytics_on_empty_database(engine):
    upgrade_database(engine)
    assert analyze_storage(engine) == {
        "matrix_count": 0, "mean_zero_percent": None,
        "by_size": [], "forecast_percent": None,
    }


def test_analytics_uses_equal_weight_and_requires_three_matrices(engine):
    upgrade_database(engine)
    save_matrix(engine, "Первая", [[0]])
    save_matrix(engine, "Вторая", [[0, 1], [2, 3]])
    result = analyze_storage(engine)

    assert result["matrix_count"] == 2
    assert result["mean_zero_percent"] == 62.5
    assert result["forecast_percent"] is None
    assert result["by_size"] == [
        {"size": 1, "matrix_count": 1, "mean_zero_percent": 100.0},
        {"size": 2, "matrix_count": 1, "mean_zero_percent": 25.0},
    ]


def test_demo_forecast_matches_the_control_sample():
    engine = demo_engine()
    try:
        result = analyze_storage(engine)
        assert result["matrix_count"] == 3
        assert result["mean_zero_percent"] == 25.0
        assert result["forecast_percent"] == 75.0
    finally:
        engine.dispose()


def test_analytics_endpoint_returns_json(tmp_path):
    app = create_app(tmp_path / "api.sqlite3", tmp_path / "images")
    try:
        with app.test_client() as client:
            payload = {"title": "Проверка", "values": [[0]]}
            response = client.post("/api/matrices", json=payload)
            assert response.status_code == 201
            stats = client.get("/api/analytics")
            assert stats.status_code == 200
            assert stats.get_json()["matrix_count"] == 1
            assert stats.get_json()["mean_zero_percent"] == 100.0
            assert stats.get_json()["forecast_percent"] is None
    finally:
        app.extensions["matrix_database_engine"].dispose()
