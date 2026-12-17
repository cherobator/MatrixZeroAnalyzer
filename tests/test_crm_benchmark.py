"""Тестирование оценки эффективности интеграции с CRM."""

from unittest.mock import patch

import pytest

from src import crm_benchmark


def test_measure_performance():
    """Проверяет измерение времени обработки заявок."""
    test_deals = []

    def fake_sync(matrix_id):
        test_deals.append({
            "ID": matrix_id,
            "IMAGE": {"filename": "matrix.png"}
        })

    with (
        patch.object(crm_benchmark, "make_server") as server,
        patch.object(crm_benchmark, "Thread"),
        patch.object(crm_benchmark, "logging"),
        patch.object(crm_benchmark, "deals", test_deals),
        patch.object(crm_benchmark, "sync_matrix", side_effect=fake_sync) as sync,
        patch.object(
            crm_benchmark,
            "perf_counter",
            side_effect=[0, 0.25, 1, 1.5]
        )
    ):
        result = crm_benchmark.measure_performance(2)

    assert len(result) == 2
    assert result == [0.25, 0.5]
    assert sync.call_count == 2
    server.return_value.shutdown.assert_called_once()
    server.return_value.server_close.assert_called_once()


def test_measure_error():
    """Проверяет обработку ошибки передачи данных."""
    with (
        patch.object(crm_benchmark, "make_server") as server,
        patch.object(crm_benchmark, "Thread"),
        patch.object(crm_benchmark, "logging"),
        patch.object(crm_benchmark, "deals", []),
        patch.object(crm_benchmark, "sync_matrix")
    ):
        with pytest.raises(ValueError, match="Ошибка передачи данных"):
            crm_benchmark.measure_performance(1)

    server.return_value.shutdown.assert_called_once()
    server.return_value.server_close.assert_called_once()


def test_benchmark_output(capsys):
    """Проверяет правильность вывода статистики."""
    times = [0.01, 0.02, 0.03]

    with patch.object(
        crm_benchmark,
        "measure_performance",
        return_value=times
    ):
        crm_benchmark.main()

    output = capsys.readouterr().out

    assert "Успешных операций: 3" in output
    assert "Минимальное время: 0.010000" in output
    assert "Максимальное время: 0.030000" in output
    assert "Среднее время: 0.020000" in output
    assert "0.0600" in output
