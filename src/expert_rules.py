"""Чтение, проверка и пополнение базы продукционных правил."""

import json
import math
from pathlib import Path


RULES_PATH = Path(__file__).resolve().parents[1] / "rules.json"
FACT_TYPES = {
    "size": int, "zero_ratio": float, "integer_values": bool,
    "size_class": str, "method": str,
}
OPERATIONS = {"eq", "ne", "lt", "le", "gt", "ge"}


def check_value(fact, value):
    """Проверить значение известного факта."""
    if fact not in FACT_TYPES:
        raise ValueError(f"Неизвестный факт: {fact}")
    expected = FACT_TYPES[fact]
    valid = type(value) is expected
    if expected is float:
        valid = type(value) in (int, float) and math.isfinite(value)
    if not valid:
        raise ValueError(f"Неверный тип значения факта {fact}.")
    if fact == "size" and value < 1:
        raise ValueError("Размер должен быть положительным.")
    if fact == "zero_ratio" and not 0 <= value <= 1:
        raise ValueError("Доля нулей должна находиться от 0 до 1.")
    if expected is str and not value.strip():
        raise ValueError("Строковое значение не должно быть пустым.")


def validate_rules(rules):
    """Проверить всю базу перед использованием и записью."""
    if not isinstance(rules, list) or not rules:
        raise ValueError("База правил должна быть непустым списком.")
    identifiers = set()
    for rule in rules:
        fields = {"id", "name", "conditions", "set", "recommendation"}
        if not isinstance(rule, dict) or set(rule) != fields:
            raise ValueError("Неверный состав полей правила.")
        for field in ("id", "name", "recommendation"):
            if not isinstance(rule[field], str):
                raise ValueError(f"Поле {field} должно быть строкой.")
        if not rule["id"].strip() or not rule["name"].strip():
            raise ValueError("Идентификатор и название обязательны.")
        if rule["id"] in identifiers:
            raise ValueError(f"Повтор идентификатора: {rule['id']}")
        identifiers.add(rule["id"])
        if not isinstance(rule["conditions"], list) or not rule["conditions"]:
            raise ValueError("Нужно хотя бы одно условие.")
        for condition in rule["conditions"]:
            if not isinstance(condition, dict) or set(condition) != {"fact", "op", "value"}:
                raise ValueError("Условие должно содержать fact, op, value.")
            fact, operation = condition["fact"], condition["op"]
            if not isinstance(fact, str) or not isinstance(operation, str):
                raise ValueError("Факт и операция должны быть строками.")
            check_value(fact, condition["value"])
            if operation not in OPERATIONS:
                raise ValueError(f"Неизвестная операция: {operation}")
            if FACT_TYPES[fact] in (str, bool) and operation not in {"eq", "ne"}:
                raise ValueError("Для строк и логических значений доступны eq и ne.")
        if not isinstance(rule["set"], dict):
            raise ValueError("Поле set должно быть объектом JSON.")
        for fact, value in rule["set"].items():
            if fact not in {"size_class", "method"}:
                raise ValueError("Правило может устанавливать только size_class и method.")
            check_value(fact, value)
        if not rule["set"] and not rule["recommendation"].strip():
            raise ValueError("Правило должно устанавливать факт или давать рекомендацию.")


def load_rules(path=RULES_PATH):
    rules = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_rules(rules)
    return rules


def add_rule(rule, path=RULES_PATH):
    """Добавить правило после проверки; заменить файл готовой записью."""
    path = Path(path)
    rules = load_rules(path) + [rule]
    validate_rules(rules)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.write_text(
            json.dumps(rules, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def input_rule():
    """Собрать правило из полей меню без редактирования исходного кода."""
    identifier = input("ID нового правила: ").strip()
    name = input("Название: ").strip()
    print("Факты:", ", ".join(FACT_TYPES))
    count = int(input("Количество условий (И): "))
    if count < 1:
        raise ValueError("Нужно хотя бы одно условие.")
    conditions = []
    for _ in range(count):
        fact = input("Факт: ").strip()
        operation = input("Операция (eq/ne/lt/le/gt/ge): ").strip()
        value = json.loads(input('Значение JSON (число, true/false или "строка"): '))
        conditions.append({"fact": fact, "op": operation, "value": value})
    assignments = json.loads(input('Новые факты JSON (например {}): '))
    recommendation = input("Рекомендация: ").strip()
    return {
        "id": identifier, "name": name, "conditions": conditions,
        "set": assignments, "recommendation": recommendation,
    }
