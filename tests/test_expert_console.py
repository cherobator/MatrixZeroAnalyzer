"""Проверки пользовательских сценариев консоли экспертной системы."""

import sys

from src.expert_rules import RULES_PATH, load_rules
from src.expert_system import main, run_menu
from src.database import Base, make_engine
from src.matrix_repository import save_matrix


def answer_from(monkeypatch, answers):
    answers = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))


def test_menu_adds_rule_and_analyzes_matrix(tmp_path, monkeypatch, capsys):
    path = tmp_path / "rules.json"
    path.write_bytes(RULES_PATH.read_bytes())
    answer_from(monkeypatch, [
        "3", "4", "R9", "Один элемент", "1", "size", "eq", "1", "{}",
        "Все счётчики равны нулю.", "1", "1", "2", "0",
    ])
    run_menu(path)
    output = capsys.readouterr().out
    assert "Правило сохранено" in output
    assert "R9 (Один элемент)" in output
    assert "Все счётчики равны нулю." in output
    assert len(load_rules(path)) == 9


def test_menu_recovers_after_invalid_input(tmp_path, monkeypatch, capsys):
    path = tmp_path / "rules.json"
    path.write_bytes(RULES_PATH.read_bytes())
    answer_from(monkeypatch, ["9", "1", "0", "4", "R9", "Ошибка", "0", "0"])
    run_menu(path)
    output = capsys.readouterr().out
    assert "Выберите пункт" in output
    assert "Размер должен быть положительным" in output
    assert "Нужно хотя бы одно условие" in output
    assert len(load_rules(path)) == 8


def test_cli_and_menu_read_sqlite(tmp_path, monkeypatch, capsys):
    path = tmp_path / "test.sqlite3"
    engine = make_engine(path)
    try:
        Base.metadata.create_all(engine)
        matrix_id = save_matrix(engine, "Матрица консоли", [[0]])
    finally:
        engine.dispose()
    monkeypatch.setattr(sys, "argv", [
        "expert_system", "--database", str(path), "--matrix-id", str(matrix_id),
    ])
    assert main() == 0
    assert "Матрица консоли" in capsys.readouterr().out
    answer_from(monkeypatch, ["2", str(matrix_id), "0"])
    run_menu(RULES_PATH, path)
    assert "R3 (Нулевая матрица)" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["expert_system", "--input"])
    answer_from(monkeypatch, ["1", "0.5"])
    assert main() == 0
    assert "R8" in capsys.readouterr().out
    answer_from(monkeypatch, ["-1"])
    assert main() == 1
    assert "Ошибка" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["expert_system"])
    answer_from(monkeypatch, ["0"])
    assert main() == 0
