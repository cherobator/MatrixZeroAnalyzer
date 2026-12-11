"""Экспертная оценка распределения нулей в квадратной матрице."""

from src.input_module import create_matrix_payload
from src.matrix_zero_analyzer import analyze_payload


def collect_facts(matrix):
    """Проверяет матрицу и собирает факты для применения правил."""
    payload = create_matrix_payload(matrix)
    facts = analyze_payload(payload)
    facts["zero_count"] = sum(
        value == 0
        for row in payload["matrix_data"]
        for value in row
    )
    return facts


def run_expert_system(facts):
    """Возвращает рекомендации и объяснения сработавших правил."""
    zero_count = facts["zero_count"]
    total = facts["dim"] ** 2

    # R1 и R2: особые случаи не требуют сравнения областей.
    if zero_count == 0:
        return [
            "Нулей нет. Выделение нулей на схеме не требуется."
        ], [f"R1: число нулей {zero_count} == 0."]

    if zero_count == total:
        return [
            "Матрица полностью нулевая. "
            "Отметьте всю матрицу как особый случай."
        ], [f"R2: число нулей {zero_count} == числу элементов {total}."]

    recommendations = []
    applied_rules = []
    above_main = facts["zeros_above_main"]
    below_main = facts["zeros_below_main"]
    above_sec = facts["zeros_above_secondary"]
    below_sec = facts["zeros_below_secondary"]

    # R3–R5: сравнение областей относительно главной диагонали.
    if above_main > below_main:
        applied_rules.append(
            f"R3: 0 < {zero_count} < {total}; "
            f"выше главной {above_main} > {below_main} ниже главной."
        )
        recommendations.append(
            "Нули преобладают выше главной диагонали. "
            "Выделите верхнюю область на схеме."
        )
    elif above_main < below_main:
        applied_rules.append(
            f"R4: 0 < {zero_count} < {total}; "
            f"выше главной {above_main} < {below_main} ниже главной."
        )
        recommendations.append(
            "Нули преобладают ниже главной диагонали. "
            "Выделите нижнюю область на схеме."
        )
    else:
        applied_rules.append(
            f"R5: 0 < {zero_count} < {total}; "
            f"выше главной {above_main} == {below_main} ниже главной."
        )
        recommendations.append(
            "Количества нулей по обе стороны главной диагонали равны. "
            "Сравните их расположение на схеме."
        )

    # R6–R8: сравнение областей относительно побочной диагонали.
    if above_sec > below_sec:
        applied_rules.append(
            f"R6: 0 < {zero_count} < {total}; "
            f"выше побочной {above_sec} > {below_sec} ниже побочной."
        )
        recommendations.append(
            "Нули преобладают выше побочной диагонали. "
            "Выделите область i + j < n - 1."
        )
    elif above_sec < below_sec:
        applied_rules.append(
            f"R7: 0 < {zero_count} < {total}; "
            f"выше побочной {above_sec} < {below_sec} ниже побочной."
        )
        recommendations.append(
            "Нули преобладают ниже побочной диагонали. "
            "Выделите область i + j > n - 1."
        )
    else:
        applied_rules.append(
            f"R8: 0 < {zero_count} < {total}; "
            f"выше побочной {above_sec} == {below_sec} ниже побочной."
        )
        recommendations.append(
            "Количества нулей по обе стороны побочной диагонали равны. "
            "Сравните их расположение на схеме."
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
    except (ValueError, OverflowError) as error:
        print(f"Ошибка ввода: {error}")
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
