"""Продукционная экспертная система выбора способа обработки матрицы."""

import argparse
from pathlib import Path

from src.input_module import create_matrix_payload
from src.expert_rules import RULES_PATH, add_rule, input_rule, load_rules, validate_rules


def matrix_facts(values):
    """Получить факты из проверенной квадратной матрицы, а не из оценок пользователя."""
    payload = create_matrix_payload(values)
    cells = [value for row in payload["matrix_data"] for value in row]
    return {
        "size": payload["matrix_size"],
        "zero_ratio": sum(value == 0 for value in cells) / len(cells),
        "integer_values": all(value.is_integer() for value in cells),
    }


def matches(actual, operation, expected):
    """Операции правил задаются данными; исполнение произвольного кода не требуется."""
    if operation == "eq":
        return actual == expected
    if operation == "ne":
        return actual != expected
    if operation == "lt":
        return actual < expected
    if operation == "le":
        return actual <= expected
    if operation == "gt":
        return actual > expected
    if operation == "ge":
        return actual >= expected
    raise ValueError(f"Неизвестная операция: {operation}")


def run_expert_system(values, rules=None):
    """Прямой вывод до неподвижной точки; каждое правило срабатывает один раз."""
    rules = load_rules() if rules is None else rules
    validate_rules(rules)
    facts = matrix_facts(values)
    recommendations, applied_rules = [], []
    fired = set()
    while True:
        changed = False
        for rule in rules:
            if rule["id"] in fired:
                continue
            conditions = rule["conditions"]
            if not all(c["fact"] in facts and matches(
                    facts[c["fact"]], c["op"], c["value"]) for c in conditions):
                continue
            # Факты неизменяемы после установления: конфликт не затирается молча.
            for name, value in rule["set"].items():
                if name in facts and facts[name] != value:
                    raise ValueError(f"Конфликт факта {name}: правило {rule['id']}")
            reason = "; ".join(
                f"{c['fact']}={facts[c['fact']]} {c['op']} {c['value']}"
                for c in conditions
            )
            facts.update(rule["set"])
            fired.add(rule["id"])
            applied_rules.append(f"{rule['id']} ({rule['name']}): {reason}")
            if rule["recommendation"]:
                recommendations.append(rule["recommendation"])
            changed = True
        if not changed:
            break
    return {"facts": facts, "recommendations": recommendations, "applied_rules": applied_rules}


def read_matrix():
    size = int(input("Размер квадратной матрицы n: "))
    if size <= 0:
        raise ValueError("Размер должен быть положительным.")
    return [list(map(float, input(f"Строка {i + 1}: ").split())) for i in range(size)]


def print_result(result, explain=False):
    print("Рекомендации:")
    for recommendation in result["recommendations"]:
        print("-", recommendation)
    if explain:
        print("Цепочка сработавших правил:")
        for step in result["applied_rules"]:
            print("*", step)


def analyze_saved_matrix(matrix_id, database_path=None, rules=None):
    """Передать реальные ячейки записи ЛР 5 в механизм вывода."""
    from src.database import DB_PATH, make_engine
    from src.matrix_repository import load_matrix

    path = Path(database_path) if database_path is not None else DB_PATH
    if not path.is_file():
        raise ValueError(f"База данных не найдена: {path}")
    engine = make_engine(path)
    try:
        saved = load_matrix(engine, matrix_id)
        if saved is None:
            raise ValueError(f"Матрица id={matrix_id} не найдена.")
        return saved, run_expert_system(saved["values"], rules)
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix-id", type=int, help="Идентификатор записи из SQLite ЛР 5")
    parser.add_argument("--database", type=Path, help="Путь к существующей базе SQLite")
    parser.add_argument("--rules", type=Path, default=RULES_PATH, help="Файл базы знаний")
    parser.add_argument("--input", action="store_true", help="Ввод матрицы без меню")
    args = parser.parse_args()
    print("Экспертная система MatrixZeroAnalyzer")
    try:
        if args.matrix_id is not None:
            saved, result = analyze_saved_matrix(
                args.matrix_id, args.database, load_rules(args.rules),
            )
            print(f"SQLite: id={saved['id']}, {saved['title']}")
            print("Исходные факты:", matrix_facts(saved["values"]))
            print_result(result, explain=True)
        elif args.input:
            print_result(run_expert_system(read_matrix(), load_rules(args.rules)), explain=True)
        else:
            run_menu(args.rules, args.database)
    except (ValueError, OSError, EOFError) as exc:
        print(f"Ошибка: {exc}")
        return 1
    return 0


def run_menu(rules_path, database_path=None):
    """Интерактивная работа с матрицами и пополнение базы знаний."""
    while True:
        print("\n1 — Ввести матрицу; 2 — Прочитать из SQLite")
        print("3 — Показать правила; 4 — Добавить правило; 0 — Выход")
        choice = input("Выбор: ").strip()
        if choice == "0":
            return
        try:
            if choice == "1":
                print_result(run_expert_system(read_matrix(), load_rules(rules_path)), True)
            elif choice == "2":
                matrix_id = int(input("ID матрицы: "))
                saved, result = analyze_saved_matrix(
                    matrix_id, database_path, load_rules(rules_path),
                )
                print(f"SQLite: id={saved['id']}, {saved['title']}")
                print_result(result, True)
            elif choice == "3":
                for rule in load_rules(rules_path):
                    print(rule["id"], rule["name"], rule["conditions"], "->", rule["set"])
                    if rule["recommendation"]:
                        print(" ", rule["recommendation"])
            elif choice == "4":
                add_rule(input_rule(), rules_path)
                print("Правило сохранено. Оно доступно при следующем анализе.")
            else:
                print("Выберите пункт от 0 до 4.")
        except (ValueError, OSError) as error:
            print(f"Ошибка: {error}")


if __name__ == "__main__":
    raise SystemExit(main())
