"""Статистика и учебный прогноз доли нулей в матрицах."""

import argparse

import pandas as pd
from sklearn.linear_model import LinearRegression
from sqlalchemy import case, func, select

from src.database import Base, Matrix, MatrixCell, make_engine
from src.matrix_repository import save_matrix


MIN_SAMPLES = 3


def analyze_storage(engine):
    """Рассчитать долю нулей, статистику по размерам и прогноз."""
    zeros = func.sum(case((MatrixCell.value == 0, 1), else_=0))
    query = (
        select(Matrix.id, Matrix.size, zeros.label("zero_count"))
        .join(MatrixCell, MatrixCell.matrix_id == Matrix.id)
        .group_by(Matrix.id, Matrix.size)
        .order_by(Matrix.id)
    )
    with engine.connect() as connection:
        data = pd.read_sql(query, connection)

    n = len(data)
    if n == 0:
        return {
            "matrix_count": 0, "mean_zero_percent": None,
            "by_size": [], "forecast_percent": None,
        }

    data["zero_percent"] = 100 * data["zero_count"] / data["size"].pow(2)
    shares = data["zero_percent"]
    summary = (
        data.groupby("size", as_index=False)
        .agg(
            matrix_count=("id", "count"),
            mean_zero_percent=("zero_percent", "mean"),
        )
        .round({"mean_zero_percent": 2})
    )

    forecast = None
    if n >= MIN_SAMPLES:
        positions = [[step] for step in range(1, n + 1)]
        model = LinearRegression().fit(positions, shares)
        value = float(model.predict([[n + 1]])[0])
        forecast = round(min(100.0, max(0.0, value)), 2)

    return {
        "matrix_count": n,
        "mean_zero_percent": round(float(shares.mean()), 2),
        "by_size": summary.to_dict(orient="records"),
        "forecast_percent": forecast,
    }


def demo_engine():
    """Подготовить контрольную выборку во временной SQLite-базе."""
    engine = make_engine(":memory:")
    Base.metadata.create_all(engine)
    for index, values in enumerate((
        [[1, 2], [3, 4]],
        [[0, 2], [3, 4]],
        [[0, 0], [3, 4]],
    ), start=1):
        save_matrix(engine, f"Демо {index}", values)
    return engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="пример")
    demo = parser.parse_args().demo

    engine = demo_engine() if demo else make_engine()
    try:
        stats = analyze_storage(engine)
    finally:
        engine.dispose()

    source = "демо SQLite в памяти" if demo else "сохранённые матрицы SQLite"
    print(f"Источник: {source}")
    print(f"Матриц: {stats['matrix_count']}")
    if stats["mean_zero_percent"] is not None:
        print(f"Средняя доля нулей: {stats['mean_zero_percent']:.2f} %")
    for row in stats["by_size"]:
        size = row["size"]
        print(
            f"{size} x {size}: {row['matrix_count']} матр., "
            f"средняя доля нулей {row['mean_zero_percent']:.2f} %"
        )
    forecast = stats["forecast_percent"]
    if forecast is None:
        print(f"Прогноз: требуется не менее {MIN_SAMPLES} матриц.")
    else:
        print(f"Учебный прогноз для следующей матрицы: {forecast:.2f} %")


if __name__ == "__main__":
    main()
