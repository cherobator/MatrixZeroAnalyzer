"""Автоматические тесты интеграции с CRM."""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

from src.crm_client import attach_image, call_crm, create_deal
from src.crm_sync import find_deal, sync_matrix


TEST_URL = "http://127.0.0.1:8080/rest/1/test"


def make_response(result):
    """Формирует имитацию успешного ответа CRM."""
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"result": result}
    return response


@patch("src.crm_client.requests.post")
def test_create_deal(mock_post):
    """Проверяет создание сделки в CRM."""
    mock_post.return_value = make_response(15)

    deal_id = create_deal(
        TEST_URL,
        "Тестовая матрица",
        "matrix_1"
    )

    assert deal_id == 15
    mock_post.assert_called_once()

    data = mock_post.call_args.kwargs["json"]

    assert data["fields"]["TITLE"] == "Тестовая матрица"
    assert data["fields"]["ORIGIN_ID"] == "matrix_1"
    assert mock_post.call_args.args[0] == f"{TEST_URL}/crm.deal.add.json"


@patch("src.crm_client.requests.post")
def test_attach_image(mock_post):
    """Проверяет прикрепление изображения к сделке."""
    mock_post.return_value = make_response(True)

    result = attach_image(
        TEST_URL,
        15,
        "matrix.png",
        "dGVzdA=="
    )

    assert result is True
    mock_post.assert_called_once()

    data = mock_post.call_args.kwargs["json"]

    assert data["id"] == 15
    assert data["fields"]["UF_CRM_IMAGE"]["fileData"] == [
        "matrix.png", "dGVzdA=="
    ]
    assert mock_post.call_args.args[0] == f"{TEST_URL}/crm.deal.update.json"


@patch("src.crm_client.requests.post")
def test_connection_error(mock_post):
    """Проверяет обработку недоступности CRM."""
    mock_post.side_effect = requests.ConnectionError(
        "Сервер недоступен"
    )

    with pytest.raises(ValueError, match="Ошибка запроса к CRM"):
        call_crm(TEST_URL, "crm.deal.add", {})

    mock_post.assert_called_once()


@patch("src.crm_client.requests.post")
def test_find_deal(mock_post):
    """Проверяет поиск существующей сделки."""
    mock_post.return_value = make_response([
        {
            "ID": 3,
            "TITLE": "Тестовая матрица",
            "ORIGIN_ID": "matrix_1"
        }
    ])

    result = find_deal(TEST_URL, "matrix_1")

    assert result["ID"] == 3
    assert result["ORIGIN_ID"] == "matrix_1"

    data = mock_post.call_args.kwargs["json"]

    assert data["filter"]["ORIGIN_ID"] == "matrix_1"
    assert mock_post.call_args.args[0] == f"{TEST_URL}/crm.deal.list.json"


@patch("src.crm_sync.attach_image")
@patch("src.crm_sync.create_deal")
@patch("src.crm_sync.prepare_matrix_data")
@patch("src.crm_sync.load_config")
@patch("src.crm_client.requests.post")
def test_duplicate_deal(
    mock_post,
    mock_config,
    mock_data,
    mock_create,
    mock_attach
):
    """Проверяет защиту от повторного создания сделки."""
    mock_config.return_value = TEST_URL

    mock_data.return_value = {
        "title": "Тестовая матрица",
        "origin_id": "matrix_1",
        "comments": "Результат анализа",
        "image_path": Path("matrix.png")
    }

    mock_post.return_value = make_response([
        {
            "ID": 3,
            "ORIGIN_ID": "matrix_1",
            "IMAGE": {"filename": "matrix.png"}
        }
    ])

    result = sync_matrix(1)

    assert result == 3

    mock_post.assert_called_once()
    mock_create.assert_not_called()
    mock_attach.assert_not_called()
