"""Страница проекта и маршруты для изображений матриц."""

from io import BytesIO
from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint, render_template, request, send_from_directory, url_for,
)
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import Matrix, MatrixImage
from src.matrix_images import save_preview


IMAGE_TYPES = {".png": "image/png", ".svg": "image/svg+xml"}


def normalize_image(stream):
    """Проверить формат и преобразовать изображение в PNG."""
    try:
        with Image.open(stream, formats=("PNG", "JPEG")) as image:
            if image.width > 2048 or image.height > 2048:
                raise ValueError("Максимальный размер — 2048×2048.")
            result = BytesIO()
            mode = "RGBA" if "A" in image.getbands() else "RGB"
            normalized = ImageOps.exif_transpose(image).convert(mode)
            normalized.info.clear()
            normalized.save(result, format="PNG")
            return result.getvalue()
    except (OSError, Image.DecompressionBombError) as error:
        message = "Загрузи корректное изображение PNG или JPEG."
        raise ValueError(message) from error


def create_interface(engine, image_dir):
    interface = Blueprint("interface", __name__)

    def image_data(image_id, filename):
        kind = "Схема нулей" if filename.endswith(".svg") else "Загрузка"
        return {
            "id": image_id,
            "kind": kind,
            "url": url_for(".get_image", image_id=image_id),
        }

    @interface.get("/")
    def index():
        return render_template("matrix_workspace.html")

    @interface.get("/api/matrices/<int:matrix_id>/images")
    def list_images(matrix_id):
        with Session(engine) as session:
            if session.get(Matrix, matrix_id) is None:
                return {"error": "Матрица не найдена."}, 404
            query = (
                select(MatrixImage)
                .where(MatrixImage.matrix_id == matrix_id)
                .order_by(MatrixImage.id)
            )
            return {"items": [
                image_data(image.id, image.file_path)
                for image in session.scalars(query)
            ]}

    @interface.post("/api/matrices/<int:matrix_id>/images")
    def upload_image(matrix_id):
        request.max_content_length = 6 * 1024 * 1024
        upload = request.files.get("image")
        if upload is None:
            return {"error": "Выбери файл PNG или JPEG."}, 400

        with Session(engine) as session:
            if session.get(Matrix, matrix_id) is None:
                return {"error": "Матрица не найдена."}, 404
        try:
            content = normalize_image(upload.stream)
        except ValueError as error:
            return {"error": str(error)}, 400

        image_dir.mkdir(parents=True, exist_ok=True)
        path = image_dir / f"{uuid4().hex}.png"
        try:
            path.write_bytes(content)
            with Session(engine) as session, session.begin():
                image = MatrixImage(matrix_id=matrix_id, file_path=path.name)
                session.add(image)
                session.flush()
                image_id = image.id
        except IntegrityError:
            path.unlink(missing_ok=True)
            return {"error": "Не удалось связать файл с матрицей."}, 409
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return image_data(image_id, path.name), 201

    @interface.post("/api/matrices/<int:matrix_id>/preview")
    def create_preview(matrix_id):
        try:
            image_id = save_preview(engine, matrix_id, image_dir)
        except ValueError as error:
            return {"error": str(error)}, 404
        return image_data(image_id, ".svg"), 201

    @interface.get("/api/images/<int:image_id>")
    def get_image(image_id):
        with Session(engine) as session:
            image = session.get(MatrixImage, image_id)
            if image is None:
                return {"error": "Изображение не найдено."}, 404
            mime = IMAGE_TYPES.get(Path(image.file_path).suffix)
            if mime is None:
                return {"error": "Изображение не найдено."}, 404
            response = send_from_directory(
                image_dir, image.file_path, mimetype=mime
            )
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response

    return interface
