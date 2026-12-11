"""Проверки продукционной экспертной системы ЛР № 6."""

import shutil

import pytest

from src import expert_system
from src.expert_rules import RULES_PATH, add_rule, load_rules

from src.expert_system import collect_facts, run_expert_system


@pytest.mark.parametrize(
    ("matrix", "expected_ids", "expected_zeros"),
    [
        pytest.param(
            [[1, 2], [3, 4]], ["R1"], 0, id="no-zeros",
        ),
        pytest.param(
            [[0, 0], [0, 0]], ["R2"], 4, id="all-zeros",
        ),
        pytest.param(
            [[1, 0, 2], [3, 4, 5], [6, 7, 8]],
            ["R3", "R6"], 1, id="upper-regions",
        ),
        pytest.param(
            [[1, 2, 3], [4, 5, 6], [7, 0, 8]],
            ["R4", "R7"], 1, id="lower-regions",
        ),
        pytest.param(
            [[0, 1], [2, 0]], ["R5", "R8"], 2, id="equal-counts",
        ),
        pytest.param(
            [[0]], ["R2", "R9"], 1, id="single-zero",
        ),
        pytest.param(
            [[7]], ["R1", "R9"], 0, id="single-nonzero",
        ),
    ],
)
def test_rules_match_matrix(matrix, expected_ids, expected_zeros):
    facts = collect_facts(matrix)
    recommendations, explanations = run_expert_system(facts)

    assert facts["zero_count"] == expected_zeros
    assert facts["total_count"] == len(matrix) ** 2
    assert [
        item.split(":", 1)[0] for item in explanations
    ] == expected_ids
    assert len(recommendations) == len(expected_ids)
    assert all(item.strip() for item in recommendations)


def test_recommendations_and_explanations_contain_actual_values():
    matrix = [
        [1, 0, 2],
        [3, 4, 5],
        [6, 7, 8],
    ]

    recommendations, explanations = run_expert_system(
        collect_facts(matrix)
    )

    assert recommendations == [
        "Нули преобладают выше главной диагонали. "
        "Выделите верхнюю область на схеме.",
        "Нули преобладают выше побочной диагонали. "
        "Выделите область i + j < n - 1.",
    ]
    assert explanations == [
        "R3: Всего нулей (1) > 0; "
        "Всего нулей (1) < Число элементов (9); "
        "Нули выше главной (1) > Нули ниже главной (0).",
        "R6: Всего нулей (1) > 0; "
        "Всего нулей (1) < Число элементов (9); "
        "Нули выше побочной (1) > Нули ниже побочной (0).",
    ]


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("{", id="broken-json"),
        pytest.param("{}", id="wrong-root"),
        pytest.param("[]", id="empty-database"),
        pytest.param('[{"id": "R1"}]', id="missing-fields"),
        pytest.param(
            '[{"id": "X", "conditions": ['
            '{"fact": "dim", "operator": "?", "value": 1}'
            '], "recommendation": "Проверка"}]',
            id="unknown-operator",
        ),
        pytest.param(
            '[{"id": "X", "conditions": ['
            '{"fact": "dim", "operator": "==", "value": true}'
            '], "recommendation": "Проверка"}]',
            id="boolean-instead-of-integer",
        ),
    ],
)
def test_load_rules_rejects_invalid_database(tmp_path, content):
    path = tmp_path / "rules.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError):
        load_rules(path)


def test_added_rule_is_saved_and_used(tmp_path, monkeypatch):
    path = tmp_path / "rules.json"
    shutil.copyfile(RULES_PATH, path)
    original = load_rules(path)
    new_rule = {
        "id": "R100",
        "conditions": [
            {"fact": "dim", "operator": "==", "value": 2},
            {"fact": "zero_count", "operator": "==", "value": 1},
        ],
        "recommendation": "Выделите единственный ноль матрицы 2 x 2.",
    }

    add_rule(new_rule, path)
    assert load_rules(path) == original + [new_rule]

    monkeypatch.setattr(
        expert_system, "load_rules", lambda: load_rules(path)
    )
    recommendations, explanations = run_expert_system(
        collect_facts([[0, 1], [2, 3]])
    )
    assert recommendations[-1] == new_rule["recommendation"]
    assert explanations[-1] == (
        "R100: Размер матрицы (2) == 2; Всего нулей (1) == 1."
    )

    # Одного выполненного условия недостаточно для срабатывания.
    for matrix in ([[0]], [[1, 2], [3, 4]]):
        recommendations, explanations = run_expert_system(
            collect_facts(matrix)
        )
        assert new_rule["recommendation"] not in recommendations
        assert not any(item.startswith("R100:") for item in explanations)


def test_duplicate_id_does_not_change_file(tmp_path):
    path = tmp_path / "rules.json"
    shutil.copyfile(RULES_PATH, path)
    duplicate = load_rules(path)[0]
    before = path.read_bytes()

    with pytest.raises(ValueError, match="Повтор идентификатора"):
        add_rule(duplicate, path)

    assert path.read_bytes() == before
