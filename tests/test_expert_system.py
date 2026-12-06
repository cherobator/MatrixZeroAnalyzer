"""Пять модульных проверок правил и отдельная проверка интеграции ЛР 6."""

from copy import deepcopy

import pytest

from src.expert_rules import RULES_PATH, add_rule, load_rules, validate_rules
from src.expert_system import analyze_saved_matrix, matrix_facts, run_expert_system
from src.database import Base, make_engine
from src.matrix_repository import save_matrix


def rule_ids(result):
    return {step.split()[0] for step in result["applied_rules"]}


def test_zero_and_sparse_boundaries():
    zero = run_expert_system([[0, 0], [0, 0]])
    assert zero["facts"]["method"] == "zero_formula"
    assert rule_ids(zero) == {"R1", "R3", "R7"}
    # Ровно 15 из 25 нулей: нижняя граница разреженности включена.
    boundary = [[0] * 5 for _ in range(3)] + [[1] * 5 for _ in range(2)]
    assert run_expert_system(boundary)["facts"]["method"] == "sparse"
    boundary[0][0] = 1
    assert run_expert_system(boundary)["facts"]["method"] == "nested_loops"


def test_size_boundary_and_fractional_values():
    for size, method in ((10, "nested_loops"), (11, "vectorized")):
        result = run_expert_system([[0.5] * size for _ in range(size)])
        assert result["facts"]["method"] == method
        assert "R8" in rule_ids(result)
        assert "R7" not in rule_ids(result)


def test_forward_chaining_and_conflict():
    rules = list(reversed(load_rules()))
    result = run_expert_system([[1, 2], [3, 4]], rules)
    assert result["facts"]["method"] == "nested_loops"
    assert rule_ids(result) == {"R1", "R5", "R7"}
    assert any("size_class=small" in step for step in result["applied_rules"])
    conflicting = deepcopy(rules[-1])
    conflicting.update(id="conflict", set={"size_class": "large"})
    with pytest.raises(ValueError, match="Конфликт"):
        run_expert_system([[1]], rules + [conflicting])


def test_add_rule_persists_and_duplicate_keeps_file(tmp_path):
    path = tmp_path / "rules.json"
    path.write_bytes(RULES_PATH.read_bytes())
    rule = {
        "id": "R9", "name": "Один элемент",
        "conditions": [{"fact": "size", "op": "eq", "value": 1}],
        "set": {}, "recommendation": "Все диагональные счётчики равны нулю.",
    }
    add_rule(rule, path)
    assert rule_ids(run_expert_system([[2]], load_rules(path))) == {"R1", "R5", "R7", "R9"}
    before = path.read_bytes()
    with pytest.raises(ValueError, match="Повтор"):
        add_rule(rule, path)
    assert path.read_bytes() == before


def test_invalid_data_and_rules():
    for values in ([], [[1, 2]], [[True]], [[float("nan")]], [[float("inf")]]):
        with pytest.raises(ValueError):
            matrix_facts(values)
    for field, value in (("fact", "unknown"), ("op", "execute"), ("value", "ten")):
        rules = deepcopy(load_rules())
        rules[0]["conditions"][0][field] = value
        with pytest.raises(ValueError):
            validate_rules(rules)


def test_saved_matrix_integration(tmp_path):
    path = tmp_path / "lab5.sqlite3"
    engine = make_engine(path)
    try:
        Base.metadata.create_all(engine)
        matrix_id = save_matrix(engine, "Проверка ЭС", [[0, 0], [0, 0.5]])
    finally:
        engine.dispose()
    before = path.read_bytes()
    saved, result = analyze_saved_matrix(matrix_id, path)
    assert saved["title"] == "Проверка ЭС"
    assert result["facts"]["zero_ratio"] == 0.75
    assert rule_ids(result) == {"R1", "R4", "R8"}
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="не найдена"):
        analyze_saved_matrix(999, path)
