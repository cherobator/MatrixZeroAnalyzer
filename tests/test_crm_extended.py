"""Дополнительные тесты модулей интеграции с CRM."""

import base64
import json
from io import BytesIO
from unittest.mock import patch

import pytest
import requests
from PIL import Image

from src import crm_client, crm_sync
from src.crm_mock_server import app, deals


@pytest.fixture
def client():
    """Создаёт тестовый клиент локальной CRM."""
    deals.clear()
    with app.test_client() as test_client:
        yield test_client
    deals.clear()


@pytest.fixture
def image_path(tmp_path):
    """Создаёт временное изображение для тестирования."""
    path = tmp_path / "matrix.png"
    image = Image.new("RGB", (1200, 1200), "blue")
    image.save(path)
    return path


def test_load_config(tmp_path):
    """Проверяет загрузку конфигурации."""
    path = tmp_path / "config.json"
    data = {"crm_webhook_url": "http://localhost:8080/"}
    path.write_text(json.dumps(data), encoding="utf-8")

    assert crm_client.load_config(path) == "http://localhost:8080"


@pytest.mark.parametrize("data", [{}, [], {"crm_webhook_url": ""}])
def test_invalid_config(tmp_path, data):
    """Проверяет ошибочную конфигурацию."""
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError):
        crm_client.load_config(path)


def test_prepare_image(image_path):
    """Проверяет уменьшение изображения."""
    content = crm_client.prepare_image(image_path)
    raw = base64.b64decode(content)

    with Image.open(BytesIO(raw)) as image:
        assert image.size == (600, 600)
        assert image.format == "PNG"


def test_missing_image(tmp_path):
    """Проверяет отсутствие изображения."""
    with pytest.raises(FileNotFoundError):
        crm_client.prepare_image(tmp_path / "missing.png")


def test_server_status(client):
    """Проверяет состояние эмулятора."""
    response = client.get("/")

    assert response.status_code == 200
    assert response.get_json()["total"] == 0


def test_server_add_deal(client):
    """Проверяет создание сделки на сервере."""
    response = client.post(
        "/rest/1/test/crm.deal.add.json",
        json={"fields": {"TITLE": "Матрица", "ORIGIN_ID": "matrix_1"}}
    )

    assert response.status_code == 200
    assert response.get_json()["result"] == 1
    assert len(deals) == 1


def test_server_empty_title(client):
    """Проверяет создание сделки без названия."""
    response = client.post(
        "/rest/1/test/crm.deal.add.json",
        json={"fields": {}}
    )

    assert response.status_code == 400


def test_server_search(client):
    """Проверяет поиск по идентификатору."""
    client.post(
        "/rest/1/test/crm.deal.add.json",
        json={"fields": {"TITLE": "Матрица", "ORIGIN_ID": "matrix_1"}}
    )

    response = client.post(
        "/rest/1/test/crm.deal.list.json",
        json={"filter": {"ORIGIN_ID": "matrix_1"}}
    )

    assert len(response.get_json()["result"]) == 1


def test_server_update(client, image_path):
    """Проверяет сохранение изображения в сделке."""
    client.post(
        "/rest/1/test/crm.deal.add.json",
        json={"fields": {"TITLE": "Матрица"}}
    )

    content = crm_client.prepare_image(image_path)

    response = client.post(
        "/rest/1/test/crm.deal.update.json",
        json={
            "id": 1,
            "fields": {
                "UF_CRM_IMAGE": {
                    "fileData": ["matrix.png", content]
                }
            }
        }
    )

    assert response.status_code == 200
    assert deals[0]["IMAGE"]["filename"] == "matrix.png"


def test_server_missing_deal(client):
    """Проверяет обновление отсутствующей сделки."""
    response = client.post(
        "/rest/1/test/crm.deal.update.json",
        json={"id": 999, "fields": {}}
    )

    assert response.status_code == 404


def test_server_invalid_image(client):
    """Проверяет передачу некорректного изображения."""
    client.post(
        "/rest/1/test/crm.deal.add.json",
        json={"fields": {"TITLE": "Матрица"}}
    )

    response = client.post(
        "/rest/1/test/crm.deal.update.json",
        json={"id": 1, "fields": {}}
    )

    assert response.status_code == 400


def test_server_unknown_method(client):
    """Проверяет неизвестный метод API."""
    response = client.post(
        "/rest/1/test/unknown.json",
        json={}
    )

    assert response.status_code == 404


def test_server_invalid_data(client):
    """Проверяет неправильную структуру JSON."""
    response = client.post(
        "/rest/1/test/crm.deal.add.json",
        json=[]
    )

    assert response.status_code == 400


def test_create_matrix_image(tmp_path, monkeypatch):
    """Проверяет формирование изображения матрицы."""
    monkeypatch.setattr(crm_sync, "IMAGE_DIR", tmp_path)

    path = crm_sync.create_matrix_image(
        1, [[0, 1], [1, 0]]
    )

    assert path.exists()

    with Image.open(path) as image:
        assert image.size == (120, 120)


@pytest.fixture
def matrix_data(tmp_path, monkeypatch):
    """Подготавливает тестовые результаты анализа."""
    saved = {
        "title": "Тестовая матрица",
        "values": [[0, 1], [1, 0]],
        "counts": (0, 0, 1, 1)
    }

    facts = {"dim": 2, "zero_count": 2}

    monkeypatch.setattr(crm_sync, "IMAGE_DIR", tmp_path)

    with patch.object(
        crm_sync,
        "analyze_saved_matrix",
        return_value=(saved, facts, ["Проверка матрицы"], [])
    ):
        yield


def test_prepare_matrix_data(matrix_data):
    """Проверяет подготовку данных для CRM."""
    data = crm_sync.prepare_matrix_data(1)

    assert data["origin_id"] == "matrix_1"
    assert data["title"] == "Тестовая матрица"
    assert data["image_path"].exists()
    assert "Количество нулей: 2" in data["comments"]


def test_full_sync(client, matrix_data, monkeypatch):
    """Проверяет полный цикл синхронизации без внешней сети."""
    url = "http://localhost/rest/1/test"

    def send_request(address, json, timeout):
        path = address.replace("http://localhost", "")
        result = client.post(path, json=json)

        response = requests.Response()
        response.status_code = result.status_code
        response._content = result.data
        return response

    monkeypatch.setattr(crm_sync, "load_config", lambda: url)
    monkeypatch.setattr(requests, "post", send_request)

    deal_id = crm_sync.sync_matrix(1)

    assert deal_id == 1
    assert len(deals) == 1
    assert deals[0]["IMAGE"] is not None

    repeated_id = crm_sync.sync_matrix(1)

    assert repeated_id == deal_id
    assert len(deals) == 1
