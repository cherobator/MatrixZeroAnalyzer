"""Локальный REST API для MatrixZeroAnalyzer."""

from flask import Flask, request, url_for
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import DB_PATH, Matrix, make_engine
from src.database_migrations import upgrade_database
from src.matrix_analytics import analyze_storage
from src.matrix_images import IMAGE_DIR
from src.matrix_interface import create_interface
from src.matrix_repository import (
    delete_matrix, load_matrix, save_matrix, update_matrix,
)


COUNT_NAMES = (
    "zeros_above_main",
    "zeros_below_main",
    "zeros_above_secondary",
    "zeros_below_secondary",
)


def matrix_response(matrix):
    """Преобразовать результат чтения в ответ API."""
    return {
        "id": matrix["id"],
        "title": matrix["title"],
        "values": matrix["values"],
        "counts": dict(zip(COUNT_NAMES, matrix["counts"])),
    }


def matrix_input():
    """Прочитать JSON-объект с названием и элементами матрицы."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValueError("Ожидается JSON-объект.")
    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Укажи название в поле title.")
    return title.strip(), payload.get("values")


def create_app(database_path=DB_PATH, image_dir=IMAGE_DIR):
    app = Flask(__name__)
    app.json.ensure_ascii = False
    engine = make_engine(database_path)
    app.extensions["matrix_database_engine"] = engine
    upgrade_database(engine)

    @app.get("/api/matrices")
    def list_matrices():
        with Session(engine) as session:
            query = select(Matrix.id, Matrix.title, Matrix.size)
            rows = session.execute(query.order_by(Matrix.id)).mappings()
            return {"items": [dict(row) for row in rows]}

    @app.get("/api/matrices/<int:matrix_id>")
    def get_matrix(matrix_id):
        matrix = load_matrix(engine, matrix_id)
        if matrix is None:
            return {"error": "Матрица не найдена."}, 404
        return matrix_response(matrix)

    @app.post("/api/matrices")
    def create_matrix():
        try:
            title, values = matrix_input()
            matrix_id = save_matrix(engine, title, values)
        except (ValueError, OverflowError) as error:
            return {"error": str(error)}, 400

        matrix = load_matrix(engine, matrix_id)
        location = url_for("get_matrix", matrix_id=matrix_id)
        return matrix_response(matrix), 201, {"Location": location}

    def remove_files(filenames):
        for name in filenames:
            try:
                (image_dir / name).unlink(missing_ok=True)
            except OSError:
                app.logger.exception("Не удалось удалить файл %s", name)

    @app.put("/api/matrices/<int:matrix_id>")
    def replace_matrix(matrix_id):
        try:
            title, values = matrix_input()
            files = update_matrix(engine, matrix_id, title, values)
        except (ValueError, OverflowError) as error:
            return {"error": str(error)}, 400
        if files is None:
            return {"error": "Матрица не найдена."}, 404
        remove_files(files)
        return get_matrix(matrix_id)

    @app.delete("/api/matrices/<int:matrix_id>")
    def remove_matrix(matrix_id):
        files = delete_matrix(engine, matrix_id)
        if files is None:
            return {"error": "Матрица не найдена."}, 404
        remove_files(files)
        return "", 204

    @app.get("/api/analytics")
    def analytics():
        return analyze_storage(engine)

    app.register_blueprint(create_interface(engine, image_dir))
    return app
