"""Локальный эмулятор CRM для проекта MatrixZeroAnalyzer."""

import base64
from io import BytesIO

from flask import Flask, jsonify, request
from PIL import Image


app = Flask(__name__)
deals = []


@app.get("/")
def show_deals():
    """Показывает список созданных сделок."""
    return jsonify({
        "status": "CRM Mock Server is running",
        "total": len(deals),
        "deals": deals
    })


def add_deal(fields):
    """Создаёт новую сделку."""
    if not fields.get("TITLE"):
        return jsonify({"error": "Не указано название сделки"}), 400

    deal = {
        "ID": len(deals) + 1,
        "TITLE": fields["TITLE"],
        "ORIGIN_ID": fields.get("ORIGIN_ID"),
        "COMMENTS": fields.get("COMMENTS", ""),
        "IMAGE": None
    }

    deals.append(deal)
    print(f"Создана сделка № {deal['ID']}")

    return jsonify({"result": deal["ID"]})


def update_deal(data):
    """Прикрепляет изображение к существующей сделке."""
    deal_id = data.get("id")
    fields = data.get("fields", {})

    for deal in deals:
        if deal["ID"] == deal_id:
            try:
                name, content = fields["UF_CRM_IMAGE"]["fileData"]
                image_data = base64.b64decode(content, validate=True)

                with Image.open(BytesIO(image_data)) as image:
                    image.verify()

                deal["IMAGE"] = {
                    "filename": name,
                    "size": len(image_data),
                    "content": content
                }

                print(f"К сделке № {deal_id} прикреплён файл {name}")
                return jsonify({"result": True})

            except (KeyError, ValueError, TypeError, OSError):
                return jsonify({"error": "Ошибка изображения"}), 400

    return jsonify({"error": "Сделка не найдена"}), 404


def find_deals(data):
    """Ищет сделки по идентификатору матрицы."""
    origin_id = data.get("filter", {}).get("ORIGIN_ID")

    result = [
        deal for deal in deals
        if deal["ORIGIN_ID"] == origin_id
    ]

    return jsonify({"result": result})


@app.post("/rest/1/test/<method>.json")
def webhook(method):
    """Обрабатывает запросы входящего вебхука."""
    data = request.get_json()

    if not isinstance(data, dict):
        return jsonify({"error": "Некорректные данные"}), 400

    if method == "crm.deal.add":
        return add_deal(data.get("fields", {}))

    if method == "crm.deal.update":
        return update_deal(data)

    if method == "crm.deal.list":
        return find_deals(data)

    return jsonify({"error": "Неизвестный метод"}), 404


if __name__ == "__main__":
    app.json.ensure_ascii = False

    print("Запуск локального эмулятора CRM")
    print("Просмотр сделок: http://127.0.0.1:8080/")

    app.run(host="127.0.0.1", port=8080, threaded=False)
