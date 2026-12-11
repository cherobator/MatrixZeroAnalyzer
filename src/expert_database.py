"""Применение экспертных правил к матрицам из хранилища ЛР № 5."""

import argparse
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from src.database import DB_PATH, make_engine
from src.expert_system import collect_facts, run_expert_system
from src.matrix_repository import load_matrix


def analyze_saved_matrix(matrix_id, database_path=DB_PATH):
    """Читает сохранённую матрицу и получает экспертные заключения."""
    if type(matrix_id) is not int or matrix_id <= 0:
        raise ValueError("ID матрицы должен быть положительным целым числом.")

    database_path = Path(database_path)
    if not database_path.is_file():
        raise FileNotFoundError(f"База не найдена: {database_path}")

    engine = make_engine(database_path)
    try:
        saved = load_matrix(engine, matrix_id)
    finally:
        engine.dispose()

    if saved is None:
        raise ValueError(f"Матрица с ID {matrix_id} не найдена.")

    facts = collect_facts(saved["values"])
    recommendations, explanations = run_expert_system(facts)
    return saved, facts, recommendations, explanations


def main():
    """Запускает анализ записи SQLite по её идентификатору."""
    parser = argparse.ArgumentParser(
        description="Экспертный анализ матрицы из SQLite."
    )
    parser.add_argument("matrix_id", type=int, help="ID сохранённой матрицы")
    args = parser.parse_args()

    try:
        saved, facts, recommendations, explanations = analyze_saved_matrix(
            args.matrix_id
        )
    except (ValueError, OSError, SQLAlchemyError) as error:
        print(f"Ошибка анализа записи: {error}")
        return 1

    print(f"Источник: {DB_PATH.name}")
    print(f"ID: {saved['id']}; название: {saved['title']}")
    print("Матрица:")
    for row in saved["values"]:
        print(" ".join(f"{value:g}" for value in row))

    print(f"Размер: {facts['dim']} x {facts['dim']}")
    print(f"Всего нулей: {facts['zero_count']}")
    print("Сохранённые счётчики:", saved["counts"])

    print("\nРекомендации:")
    for recommendation in recommendations:
        print(f"- {recommendation}")

    print("\nПочему получен такой результат:")
    for explanation in explanations:
        print(f"- {explanation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
