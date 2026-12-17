"""Модуль интеграции MatrixZeroAnalyzer с CRM."""

import argparse
import base64
import json
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]


def load_config(path=ROOT / "config.json"):
    """Загружает адрес вебхука из файла конфигурации."""
    with open(path, "r", encoding="utf-8") as file:
        config = json.load(file)

    if not isinstance(config, dict):
        raise ValueError("Некорректный формат конфигурации.")

    url = config.get("crm_webhook_url")

    if not isinstance(url, str) or not url.strip():
        raise ValueError("Не указан адрес CRM.")

    return url.strip().rstrip("/")


def call_crm(url, method, data):
    """Отправляет запрос к CRM и проверяет результат."""
    try:
        response = requests.post(
            f"{url}/{method}.json",
            json=data,
            timeout=10
        )
        response.raise_for_status()
        result = response.json()

    except requests.RequestException:
        raise ValueError("Ошибка соединения с CRM.") from None

    if not isinstance(result, dict):
        raise ValueError("Некорректный ответ CRM.")

    if "error" in result or "result" not in result:
        raise ValueError(result.get("error", "Ошибка CRM."))

    return result["result"]


def prepare_image(path):
    """Обрабатывает изображение и преобразует его в Base64."""
    if not path.is_file():
        raise FileNotFoundError(f"Файл не найден: {path}")

    with Image.open(path) as image:
        image.thumbnail((600, 600))
        image = image.convert("RGB")

        buffer = BytesIO()
        image.save(buffer, format="PNG")

    return base64.b64encode(buffer.getvalue()).decode("ascii")


def create_deal(url, title, origin_id):
    """Создаёт сделку для передачи результата анализа."""
    data = {
        "fields": {
            "TITLE": title,
            "ORIGIN_ID": origin_id,
            "COMMENTS": "Результат анализа матрицы"
        }
    }

    deal_id = call_crm(url, "crm.deal.add", data)

    if type(deal_id) is not int or deal_id <= 0:
        raise ValueError("Не получен ID сделки.")

    return deal_id


def attach_image(url, deal_id, filename, content):
    """Прикрепляет обработанное изображение к сделке."""
    data = {
        "id": deal_id,
        "fields": {
            "UF_CRM_IMAGE": {
                "fileData": [filename, content]
            }
        }
    }

    result = call_crm(url, "crm.deal.update", data)

    if result is not True:
        raise ValueError("Изображение не прикреплено.")

    return result


def main():
    """Запускает передачу изображения в CRM."""
    parser = argparse.ArgumentParser(
        description="Передача изображения матрицы в CRM."
    )

    parser.add_argument("path", type=Path, help="Путь к изображению")
    args = parser.parse_args()

    try:
        url = load_config()
        content = prepare_image(args.path)

        print("Конфигурация загружена.")
        print("Изображение обработано.")

        deal_id = create_deal(
            url,
            f"Анализ матрицы {args.path.stem}",
            args.path.stem
        )

        print(f"Создана сделка № {deal_id}")

        attach_image(
            url,
            deal_id,
            args.path.stem + ".png",
            content
        )

        print("Изображение успешно прикреплено.")
        print("Передача данных завершена.")

    except (ValueError, OSError) as error:
        print(f"Ошибка: {error}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
