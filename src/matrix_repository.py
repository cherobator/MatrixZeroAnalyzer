"""Запись и чтение матриц и результатов анализа."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import AnalysisResult, Base, Matrix, MatrixCell, make_engine
from src.input_module import create_matrix_payload
from src.matrix_zero_analyzer import analyze_payload
from src.report import format_report


def save_matrix(engine, title, values):
    """Сохранить матрицу, её ячейки и расчёт в одной транзакции."""
    payload = create_matrix_payload(values)
    result = analyze_payload(payload)
    result.pop("dim")

    with Session(engine) as session, session.begin():
        matrix = Matrix(title=title, size=payload["matrix_size"])
        session.add(matrix)
        session.flush()
        matrix_id = matrix.id

        cells = [
            MatrixCell(
                matrix_id=matrix_id,
                row_index=row_index,
                col_index=col_index,
                value=value,
            )
            for row_index, row in enumerate(payload["matrix_data"])
            for col_index, value in enumerate(row)
        ]
        session.add_all(cells)
        session.add(AnalysisResult(matrix_id=matrix_id, **result))

    return matrix_id


def load_matrix(engine, matrix_id):
    """Восстановить матрицу из ячеек и прочитать сохранённый результат."""
    with Session(engine) as session:
        matrix = session.get(Matrix, matrix_id)
        if matrix is None:
            return None

        query = (
            select(MatrixCell.value)
            .where(MatrixCell.matrix_id == matrix_id)
            .order_by(MatrixCell.row_index, MatrixCell.col_index)
        )
        cells = session.scalars(query).all()
        size = matrix.size
        result = session.get(AnalysisResult, matrix_id)

        return {
            "id": matrix.id,
            "title": matrix.title,
            "values": [cells[i:i + size] for i in range(0, len(cells), size)],
            "counts": (
                result.zeros_above_main,
                result.zeros_below_main,
                result.zeros_above_secondary,
                result.zeros_below_secondary,
            ),
        }


if __name__ == "__main__":
    engine = make_engine()
    Base.metadata.create_all(engine)
    values = [
        [0, 0, 0, 0],
        [1, 0, 0, 0],
        [1, 0, 0, 1],
        [1, 1, 1, 1],
    ]
    matrix_id = save_matrix(engine, "Тестовая матрица 4 x 4", values)
    print(f"Запись в SQLite: id={matrix_id}")

    saved = load_matrix(engine, matrix_id)
    print(f"Чтение из SQLite: {saved['title']}")
    for row in saved["values"]:
        print(row)
    print(format_report(saved["counts"]))
