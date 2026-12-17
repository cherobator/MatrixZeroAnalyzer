"""Синхронизация сохранённых матриц с CRM."""

import argparse
import logging
from pathlib import Path

from PIL import Image, ImageDraw
from sqlalchemy.exc import SQLAlchemyError

from src.crm_client import (
    attach_image,
    call_crm,
    create_deal,
    load_config,
    prepare_image,
    setup_logging,
)
from src.expert_database import analyze_saved_matrix


ROOT = Path(__file__).resolve().parents[1]
IMAGE_DIR = ROOT / "matrix_images"


def create_matrix_image(matrix_id, values):
    """Формирует PNG-изображение сохранённой матрицы."""
    cell_size = 60
    size = len(values) * cell_size

    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)

    for i, row in enumerate(values):
        for j, value in enumerate(row):
            x = j * cell_size
            y = i * cell_size

            color = "#93c5fd" if value == 0 else "#e2e8f0"

            draw.rectangle(
                (x, y, x + cell_size - 1, y + cell_size - 1),
                fill=color,
                outline="white"
            )

            draw.text(
                (x + cell_size // 2, y + cell_size // 2),
                f"{value:g}",
                fill="black",
                anchor="mm"
            )

    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    path = IMAGE_DIR / f"crm_matrix_{matrix_id}.png"

    image.save(path, format="PNG")
    return path


def prepare_matrix_data(matrix_id):
    """Получает данные из SQLite и результаты экспертного анализа."""
    saved, facts, recommendations, _ = analyze_saved_matrix(matrix_id)

    path = create_matrix_image(matrix_id, saved["values"])

    comments = (
        f"Размер матрицы: {facts['dim']} x {facts['dim']}\n"
        f"Количество нулей: {facts['zero_count']}\n"
        f"Результаты анализа: {saved['counts']}\n"
        f"Рекомендации: {' '.join(recommendations)}"
    )

    return {
        "title": saved["title"],
        "origin_id": f"matrix_{matrix_id}",
        "comments": comments,
        "image_path": path
    }


def find_deal(url, origin_id):
    """Ищет существующую сделку по идентификатору матрицы."""
    data = {
        "filter": {
            "ORIGIN_ID": origin_id
        }
    }

    result = call_crm(url, "crm.deal.list", data)

    if not isinstance(result, list):
        raise ValueError("Некорректный результат поиска.")

    if result:
        return result[0]

    return None


def sync_matrix(matrix_id):
    """Передаёт сохранённую матрицу в CRM без дублирования."""
    url = load_config()
    data = prepare_matrix_data(matrix_id)

    print("Данные получены из SQLite.")
    print("Название:", data["title"])
    print("Идентификатор:", data["origin_id"])

    logging.info("Начало синхронизации матрицы № %s", matrix_id)

    existing = find_deal(url, data["origin_id"])

    if existing and existing.get("IMAGE"):
        logging.info(
            "Дубликат предотвращён. Сделка № %s",
            existing["ID"]
        )

        print(f"Сделка № {existing['ID']} уже существует.")
        print("Повторное создание сделки отменено.")
        return existing["ID"]

    content = prepare_image(data["image_path"])

    if existing:
        deal_id = existing["ID"]
        print(f"Восстановление вложения сделки № {deal_id}")
    else:
        deal_id = create_deal(
            url,
            data["title"],
            data["origin_id"],
            data["comments"]
        )

        print(f"Создана сделка № {deal_id}")

    attach_image(
        url,
        deal_id,
        data["image_path"].name,
        content
    )

    logging.info(
        "Матрица № %s передана в сделку № %s",
        matrix_id,
        deal_id
    )

    print("Изображение прикреплено.")
    print("Синхронизация успешно завершена.")

    return deal_id


def main():
    """Запускает синхронизацию матрицы с CRM."""
    parser = argparse.ArgumentParser(
        description="Синхронизация матриц SQLite с CRM."
    )

    parser.add_argument("matrix_id", type=int, help="ID матрицы")
    args = parser.parse_args()

    setup_logging()

    try:
        sync_matrix(args.matrix_id)

    except (ValueError, OSError, SQLAlchemyError) as error:
        logging.error("Ошибка синхронизации: %s", error)
        print(f"Ошибка синхронизации: {error}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
