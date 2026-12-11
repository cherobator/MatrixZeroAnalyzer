"""Консольное меню анализа матриц и пополнения базы знаний."""

from src.expert_rules import FACT_NAMES, OPERATORS, add_rule, load_rules
from src.expert_system import main as analyze_matrix


def show_rules():
    """Показывает условия и рекомендации из текущего JSON."""
    rules = load_rules()
    print(f"\nПравил в базе: {len(rules)}")
    for rule in rules:
        print(f"\n{rule['id']}:")
        for condition in rule["conditions"]:
            left = condition["fact"]
            operation = condition["operator"]
            if "other_fact" in condition:
                right = condition["other_fact"]
            else:
                right = condition["value"]
            print(f"  ЕСЛИ {left} {operation} {right}")
        print("  Все условия объединяются через И.")
        print(f"  ТО {rule['recommendation']}")


def input_rule():
    """Запрашивает новое правило без изменения исходного кода."""
    print("\nДоступные факты:")
    for name, description in FACT_NAMES.items():
        print(f"  {name} — {description}")
    print("Операции:", ", ".join(OPERATORS))

    rule_id = input("Идентификатор правила: ").strip()
    count = int(input("Количество условий (объединяются через И): "))
    if count <= 0:
        raise ValueError("Нужно хотя бы одно условие.")

    conditions = []
    for index in range(count):
        print(f"\nУсловие {index + 1}:")
        fact = input("Имя факта слева: ").strip()
        operation = input("Операция сравнения: ").strip()
        kind = input("Справа: 1 — целое число, 2 — другой факт: ").strip()
        condition = {"fact": fact, "operator": operation}
        if kind == "1":
            condition["value"] = int(input("Значение: "))
        elif kind == "2":
            condition["other_fact"] = input("Имя факта справа: ").strip()
        else:
            raise ValueError("Тип правой части должен быть 1 или 2.")
        conditions.append(condition)

    recommendation = input("Рекомендация: ").strip()
    add_rule({
        "id": rule_id,
        "conditions": conditions,
        "recommendation": recommendation,
    })
    print(f"Правило {rule_id} сохранено в rules.json.")


def main():
    """Обрабатывает команды меню до выбора выхода."""
    while True:
        print("\n=== MatrixZeroAnalyzer: экспертная система ===")
        print("1 — Анализировать введённую матрицу")
        print("2 — Показать базу правил")
        print("3 — Добавить правило")
        print("0 — Выход")

        try:
            choice = input("Команда: ").strip()
            if choice == "0":
                return 0
            if choice == "1":
                analyze_matrix()
            elif choice == "2":
                show_rules()
            elif choice == "3":
                input_rule()
            else:
                print("Неизвестная команда. Выберите 0, 1, 2 или 3.")
        except (ValueError, OSError) as error:
            print(f"Ошибка: {error}")
        except EOFError:
            print("\nВвод завершён.")
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
