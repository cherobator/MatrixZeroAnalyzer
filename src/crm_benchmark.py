"""Оценка времени автоматической передачи данных в CRM."""

import logging
from contextlib import redirect_stdout
from io import StringIO
from statistics import mean
from threading import Thread
from time import perf_counter
from unittest.mock import patch

from werkzeug.serving import make_server

from src.crm_mock_server import app, deals
from src.crm_sync import sync_matrix


def measure_performance(count=100):
    """Измеряет время синхронизации матриц с локальной CRM."""
    times = []

    server = make_server("127.0.0.1", 0, app)
    url = f"http://127.0.0.1:{server.server_port}/rest/1/test"

    thread = Thread(target=server.serve_forever)
    thread.start()

    logging.getLogger("werkzeug").setLevel(logging.ERROR)

    try:
        with patch("src.crm_sync.load_config", return_value=url):
            for number in range(1, count + 1):
                deals.clear()
                matrix_id = 1 if number % 2 else 2

                with redirect_stdout(StringIO()):
                    start = perf_counter()
                    sync_matrix(matrix_id)
                    elapsed = perf_counter() - start

                if len(deals) != 1 or not deals[0]["IMAGE"]:
                    raise ValueError("Ошибка передачи данных.")

                times.append(elapsed)

                if number % 10 == 0:
                    print(f"Обработано заявок: {number}")

    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    return times


def main():
    """Выводит результаты измерения времени."""
    print("Оценка эффективности интеграции с CRM")
    print("Количество заявок: 100")
    print("-" * 45)

    times = measure_performance()

    print("-" * 45)
    print("Результаты измерения:")
    print(f"Успешных операций: {len(times)}")
    print(f"Минимальное время: {min(times):.6f} с")
    print(f"Максимальное время: {max(times):.6f} с")
    print(f"Среднее время: {mean(times):.6f} с")
    print(f"Общее время на 100 заявок: {sum(times):.4f} с")


if __name__ == "__main__":
    main()
