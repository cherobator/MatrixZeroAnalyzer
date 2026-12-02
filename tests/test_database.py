"""Проверки SQLite, файлового хранилища и REST API для ЛР № 5."""

from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import (
    AnalysisResult, Base, Matrix, MatrixCell, MatrixImage, MatrixTag, Tag,
    make_engine,
)
from src.matrix_images import add_tag
from src.matrix_repository import delete_matrix, load_matrix, save_matrix
from src.web import create_app


VALUES = [[0, 7], [0, 0]]
API = "/api/matrices"


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "test.sqlite3"


@pytest.fixture
def engine(database_path):
    engine = make_engine(database_path)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def image_dir(tmp_path):
    return tmp_path / "images"


@pytest.fixture
def client(database_path, image_dir):
    app = create_app(database_path, image_dir)
    app.testing = True
    try:
        with app.test_client() as client:
            yield client
    finally:
        app.extensions["matrix_database_engine"].dispose()


def row_count(engine, table):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(table))


def create_entry(client):
    response = client.post(API, json={"title": "Проверка", "values": VALUES})
    assert response.status_code == 201
    return response


def upload_image(client, url, image_format="PNG"):
    image = BytesIO()
    Image.new("RGB", (4, 4), "green").save(image, format=image_format)
    image.seek(0)
    return client.post(
        url + "/images",
        data={"image": (image, f"test.{image_format.lower()}")},
    )


def test_matrix_persists_in_new_engine(engine, database_path):
    matrix_id = save_matrix(engine, "Проверка", VALUES)
    other_engine = make_engine(database_path)
    try:
        assert load_matrix(other_engine, matrix_id) == {
            "id": matrix_id,
            "title": "Проверка",
            "values": VALUES,
            "counts": (0, 1, 1, 1),
        }
    finally:
        other_engine.dispose()


def test_invalid_matrix_does_not_create_rows(engine):
    with pytest.raises(ValueError):
        save_matrix(engine, "Ошибка", [[0, 7]])
    for table in (Matrix, MatrixCell, AnalysisResult):
        assert row_count(engine, table) == 0


def test_foreign_key_rejects_an_orphan_cell(engine):
    with pytest.raises(IntegrityError):
        with Session(engine) as session, session.begin():
            session.add(MatrixCell(
                matrix_id=999, row_index=0, col_index=0, value=1.0,
            ))
    assert row_count(engine, MatrixCell) == 0


def test_cell_primary_key_is_unique(engine):
    matrix_id = save_matrix(engine, "Проверка", VALUES)
    with pytest.raises(IntegrityError):
        with Session(engine) as session, session.begin():
            session.add(MatrixCell(
                matrix_id=matrix_id, row_index=0, col_index=0, value=9.0,
            ))
    assert row_count(engine, MatrixCell) == 4


def test_tags_are_reused_and_links_cascade(engine):
    first = save_matrix(engine, "Первая", VALUES)
    second = save_matrix(engine, "Вторая", [[0]])
    add_tag(engine, first, "Тестовая")
    add_tag(engine, first, "Тестовая")
    add_tag(engine, second, "Тестовая")
    assert row_count(engine, Tag) == 1
    assert row_count(engine, MatrixTag) == 2

    assert delete_matrix(engine, first) == []
    assert row_count(engine, MatrixTag) == 1
    assert row_count(engine, Tag) == 1
    assert row_count(engine, MatrixCell) == 1
    assert row_count(engine, AnalysisResult) == 1


def test_api_creates_lists_and_reads_matrix(client):
    response = create_entry(client)
    data = response.get_json()
    assert data["counts"] == {
        "zeros_above_main": 0,
        "zeros_below_main": 1,
        "zeros_above_secondary": 1,
        "zeros_below_secondary": 1,
    }
    assert client.get(response.headers["Location"]).get_json() == data
    assert client.get(API).get_json() == {
        "items": [{"id": data["id"], "title": "Проверка", "size": 2}],
    }


@pytest.mark.parametrize("data", [
    {"title": "", "values": VALUES},
    {"title": "Ошибка", "values": [[0, 1]]},
    {"title": "Ошибка", "values": [[True]]},
])
def test_api_rejects_invalid_input(client, data):
    assert client.post(API, json=data).status_code == 400
    assert client.get(API).get_json() == {"items": []}


def test_api_updates_size_counts_and_removes_old_preview(client, image_dir):
    url = create_entry(client).headers["Location"]
    preview = client.post(url + "/preview")
    assert preview.status_code == 201
    assert preview.get_json()["kind"] == "Схема нулей"
    preview_url = preview.get_json()["url"]
    with client.get(preview_url) as response:
        assert response.mimetype == "image/svg+xml"
        assert b"<svg" in response.data
    assert upload_image(client, url).status_code == 201

    response = client.put(url, json={"title": "Обновление", "values": [[0]]})
    assert response.status_code == 200
    assert response.get_json()["values"] == [[0.0]]
    assert set(response.get_json()["counts"].values()) == {0}
    assert [path.suffix for path in image_dir.iterdir()] == [".png"]
    items = client.get(url + "/images").get_json()["items"]
    assert [item["kind"] for item in items] == ["Загрузка"]


def test_api_delete_removes_files_and_related_rows(
    client, database_path, image_dir,
):
    url = create_entry(client).headers["Location"]
    assert client.post(url + "/preview").status_code == 201
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.delete(url).status_code == 404
    assert not list(image_dir.iterdir())

    engine = make_engine(database_path)
    try:
        for table in (Matrix, MatrixCell, AnalysisResult, MatrixImage):
            assert row_count(engine, table) == 0
    finally:
        engine.dispose()


@pytest.mark.parametrize("image_format", ["PNG", "JPEG"])
def test_image_upload_saves_a_png(client, image_dir, image_format):
    url = create_entry(client).headers["Location"]
    response = upload_image(client, url, image_format)
    assert response.status_code == 201
    with client.get(response.get_json()["url"]) as image:
        assert image.status_code == 200
        assert image.mimetype == "image/png"
        assert image.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert [file.suffix for file in image_dir.iterdir()] == [".png"]


def test_image_upload_rejects_non_image(client, image_dir):
    url = create_entry(client).headers["Location"]
    response = client.post(
        url + "/images", data={"image": (BytesIO(b"bad"), "bad.png")}
    )
    assert response.status_code == 400
    assert client.get(url + "/images").get_json() == {"items": []}
    assert not image_dir.exists()


def test_home_page_has_the_workspace(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b'id="matrix-form"' in response.data
    assert b'id="gallery"' in response.data
