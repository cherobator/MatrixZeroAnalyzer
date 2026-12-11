"""Загрузка и проверка внешней базы продукционных правил."""

import json
from pathlib import Path


RULES_PATH = Path(__file__).resolve().parents[1] / "rules.json"

FACT_NAMES = {
    "dim": "Размер матрицы",
    "total_count": "Число элементов",
    "zero_count": "Всего нулей",
    "zeros_above_main": "Нули выше главной",
    "zeros_below_main": "Нули ниже главной",
    "zeros_above_secondary": "Нули выше побочной",
    "zeros_below_secondary": "Нули ниже побочной",
}

OPERATORS = ("==", "!=", ">", "<", ">=", "<=")


def validate_condition(condition):
    """Проверяет одно сравнение факта с числом или другим фактом."""
    if not isinstance(condition, dict):
        raise ValueError("Условие должно быть объектом JSON.")

    fields = set(condition)
    if fields not in (
        {"fact", "operator", "value"},
        {"fact", "operator", "other_fact"},
    ):
        raise ValueError(
            "Условие должно содержать fact, operator и "
            "ровно одно поле: value или other_fact."
        )

    fact = condition["fact"]
    if not isinstance(fact, str) or fact not in FACT_NAMES:
        raise ValueError("Неизвестный факт в условии.")

    if condition["operator"] not in OPERATORS:
        raise ValueError("Неизвестная операция сравнения.")

    if "other_fact" in condition:
        other = condition["other_fact"]
        if not isinstance(other, str) or other not in FACT_NAMES:
            raise ValueError("Неизвестный факт для сравнения.")
    else:
        value = condition["value"]
        if type(value) is not int or value < 0:
            raise ValueError(
                "Значение для сравнения должно быть целым и неотрицательным."
            )


def validate_rules(rules):
    """Проверяет структуру базы и уникальность идентификаторов."""
    if not isinstance(rules, list) or not rules:
        raise ValueError("База правил должна быть непустым списком.")

    identifiers = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {
            "id", "conditions", "recommendation",
        }:
            raise ValueError(
                "Правило должно содержать id, conditions и recommendation."
            )

        rule_id = rule["id"]
        if not isinstance(rule_id, str) or not rule_id.strip():
            raise ValueError("Идентификатор правила должен быть непустым.")
        if rule_id != rule_id.strip():
            raise ValueError("Уберите пробелы по краям идентификатора.")
        if rule_id in identifiers:
            raise ValueError(f"Повтор идентификатора: {rule_id}.")
        identifiers.add(rule_id)

        recommendation = rule["recommendation"]
        if not isinstance(recommendation, str) or not recommendation.strip():
            raise ValueError(f"{rule_id}: рекомендация должна быть непустой.")

        conditions = rule["conditions"]
        if not isinstance(conditions, list) or not conditions:
            raise ValueError(f"{rule_id}: нужен непустой список условий.")
        for condition in conditions:
            validate_condition(condition)


def load_rules(path=RULES_PATH):
    """Читает JSON и возвращает проверенную базу правил."""
    with Path(path).open(encoding="utf-8") as stream:
        rules = json.load(stream)
    validate_rules(rules)
    return rules


def add_rule(rule, path=RULES_PATH):
    """Добавляет правило после проверки всей дополненной базы."""
    rules = load_rules(path)
    rules.append(rule)
    validate_rules(rules)

    content = json.dumps(rules, ensure_ascii=False, indent=2) + "\n"
    Path(path).write_text(content, encoding="utf-8")
