"""Файловый предпросмотр матрицы и метаданные в SQLite."""

from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from src.database import MatrixImage, MatrixTag, Tag, make_engine
from src.matrix_repository import load_matrix


IMAGE_DIR = Path(__file__).resolve().parents[1] / "matrix_images"


def save_preview(engine, matrix_id, directory=IMAGE_DIR):
    """Сохранить SVG с сеткой нулевых и ненулевых ячеек."""
    matrix = load_matrix(engine, matrix_id)
    if matrix is None:
        raise ValueError(f"Матрица {matrix_id} не найдена.")

    values = matrix["values"]
    cell_size = 40
    side = len(values) * cell_size
    rectangles = []
    for row_index, row in enumerate(values):
        for col_index, value in enumerate(row):
            x = col_index * cell_size
            y = row_index * cell_size
            color = "#2563eb" if value == 0 else "#e2e8f0"
            rectangles.append(
                f'<rect x="{x}" y="{y}" width="40" height="40" '
                f'fill="{color}" stroke="#fff"/>'
            )

    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{uuid4().hex}.svg"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{side}" height="{side}" viewBox="0 0 {side} {side}">\n'
        + "\n".join(rectangles)
        + "\n</svg>\n"
    )
    try:
        path.write_text(svg, encoding="utf-8")
        with Session(engine) as session, session.begin():
            image = MatrixImage(matrix_id=matrix_id, file_path=path.name)
            session.add(image)
            session.flush()
            return image.id
    except Exception:
        path.unlink(missing_ok=True)
        raise


def add_tag(engine, matrix_id, name):
    """Присвоить матрице существующую либо новую метку."""
    with Session(engine) as session, session.begin():
        new_tag = insert(Tag).values(name=name).on_conflict_do_nothing()
        session.execute(new_tag)
        tag_id = session.scalar(select(Tag.id).where(Tag.name == name))
        assignment = insert(MatrixTag).values(
            matrix_id=matrix_id, tag_id=tag_id
        )
        session.execute(assignment.on_conflict_do_nothing())


if __name__ == "__main__":
    engine = make_engine()
    matrix_id = 1
    image_id = save_preview(engine, matrix_id)
    add_tag(engine, matrix_id, "Тестовая")

    with Session(engine) as session:
        image = session.get(MatrixImage, image_id)
        path = IMAGE_DIR / image.file_path
        tags = session.scalars(
            select(Tag.name)
            .join(MatrixTag, Tag.id == MatrixTag.tag_id)
            .where(MatrixTag.matrix_id == matrix_id)
        ).all()
        print(f"Матрица: id={image.matrix_id}")
        print(f"Файл из SQLite: matrix_images/{image.file_path}")
        print(f"Файл на диске: {path.is_file()}, {path.stat().st_size} байт")
        print(f"Метки из SQLite: {', '.join(tags)}")
