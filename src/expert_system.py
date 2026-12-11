"""Экспертная оценка распределения нулей в квадратной матрице."""

import operator

from src.expert_rules import FACT_NAMES, load_rules
from src.input_module import create_matrix_payload
from src.matrix_zero_analyzer import analyze_payload


def collect_facts(matrix):
    """Проверяет матрицу и собирает факты для применения правил."""
    payload = create_matrix_payload(matrix)
    facts = analyze_payload(payload)
    facts["total_count"] = facts["dim"] ** 2
    facts["zero_count"] = sum(
        value == 0
        for row in payload["matrix_data"]
        for value in row
    )
    return facts


def run_expert_system(facts):
    """Применяет правила из JSON и объясняет выполненные условия."""
    comparisons = {
        "==": operator.eq,
        "!=": operator.ne,
        ">": operator.gt,
        "<": operator.lt,
        ">=": operator.ge,
        "<=": operator.le,
    }
    recommendations = []
    applied_rules = []

    for rule in load_rules():
        explanation = []
        for condition in rule["conditions"]:
            left_name = condition["fact"]
            left = facts[left_name]
            operation = condition["operator"]

            if "other_fact" in condition:
                right_name = condition["other_fact"]
                right = facts[right_name]
                right_text = f"{FACT_NAMES[right_name]} ({right})"
            else:
                right = condition["value"]
                right_text = str(right)

            if not comparisons[operation](left, right):
                break

            explanation.append(
                f"{FACT_NAMES[left_name]} ({left}) "
                f"{operation} {right_text}"
            )
        else:
            recommendations.append(rule["recommendation"])
            applied_rules.append(
                f"{rule['id']}: " + "; ".join(explanation) + "."
            )

    return recommendations, applied_rules


def input_matrix():
    """Читает размер и строки квадратной матрицы."""
    size = int(input("Размер квадратной матрицы: "))
    if size <= 0:
        raise ValueError("Размер матрицы должен быть положительным.")

    matrix = []
    for index in range(size):
        row = [
            float(value)
            for value in input(f"Строка {index + 1}: ").split()
        ]
        if len(row) != size:
            raise ValueError(f"В каждой строке должно быть {size} чисел.")
        matrix.append(row)
    return matrix


def main():
    """Запускает консольную экспертную систему."""
    print("=== Оценка распределения нулей в матрице ===")
    try:
        facts = collect_facts(input_matrix())
        recommendations, applied_rules = run_expert_system(facts)
    except (ValueError, OverflowError, OSError) as error:
        print(f"Ошибка анализа: {error}")
        return 1
    except EOFError:
        print("Ошибка ввода: данные закончились раньше времени.")
        return 1

    print(f"\nРазмер: {facts['dim']} x {facts['dim']}")
    print(f"Всего нулей: {facts['zero_count']}")
    print(
        "Главная диагональ — выше / ниже: "
        f"{facts['zeros_above_main']} / {facts['zeros_below_main']}"
    )
    print(
        "Побочная диагональ — выше / ниже: "
        f"{facts['zeros_above_secondary']} / "
        f"{facts['zeros_below_secondary']}"
    )
    print("\nРекомендации:")
    for recommendation in recommendations:
        print(f"- {recommendation}")
    print("\nПочему получен такой результат:")
    for explanation in applied_rules:
        print(f"- {explanation}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
