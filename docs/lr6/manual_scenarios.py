"""Пять воспроизводимых контрольных примеров ЛР 6 (запуск из корня проекта)."""

from src.expert_system import run_expert_system


SCENARIOS = [
    ("T1: нулевая 2x2", [[0, 0], [0, 0]], "zero_formula"),
    ("T2: разреженная 3x3", [[1, 0, 0], [0, 2, 0], [0, 0, 3]], "sparse"),
    ("T3: плотная целая 2x2", [[1, 2], [3, 4]], "nested_loops"),
    ("T4: плотная дробная 2x2", [[0.5, 0], [1, 2]], "nested_loops"),
    ("T5: крупная плотная 11x11", [[1] * 11 for _ in range(11)], "vectorized"),
]


if __name__ == "__main__":
    for title, values, expected in SCENARIOS:
        result = run_expert_system(values)
        actual = result["facts"]["method"]
        print(f"{title}: ожидается={expected}, получено={actual}")
        for text in result["recommendations"]:
            print(" ", text)
        assert actual == expected, title
    print("Итог: 5 из 5 контрольных примеров выполнены успешно.")
