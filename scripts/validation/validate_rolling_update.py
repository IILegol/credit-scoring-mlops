import json
import time
import http.client
from pathlib import Path
from statistics import mean

# Настройки тестирования
API_HOST = "127.0.0.1"
API_PORT = 8080
API_PATH = "/predict"

DURATION = 90
INTERVAL = 0.5

BASE_DIR = Path(__file__).resolve().parents[2]
REPORT_PATH = BASE_DIR / "reports" / "rolling_update_results.json"

# Демонстрационные данные
payload = {
    "features": {
        "LIMIT_BAL": 200000,
        "AGE": 35,
        "PAY_0": 0,
        "PAY_2": 0,
        "PAY_3": 0,
        "PAY_4": 0,
        "PAY_5": 0,
        "PAY_6": 0,
        "BILL_AMT1": 50000,
        "BILL_AMT2": 45000,
        "BILL_AMT3": 40000,
        "BILL_AMT4": 35000,
        "BILL_AMT5": 30000,
        "BILL_AMT6": 25000,
        "PAY_AMT1": 5000,
        "PAY_AMT2": 5000,
        "PAY_AMT3": 5000,
        "PAY_AMT4": 5000,
        "PAY_AMT5": 5000,
        "PAY_AMT6": 5000
    }
}

successful = 0
failed = 0
latencies = []
errors = []

print("========== ROLLING UPDATE TEST ==========")

start_time = time.monotonic()

while time.monotonic() - start_time < DURATION:
    request_start = time.monotonic()

    try:
        connection = http.client.HTTPConnection(
            API_HOST,
            API_PORT,
            timeout=3
        )

        try:
            connection.request(
                "POST",
                API_PATH,
                body=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )

            response = connection.getresponse()

            if response.status != 200:
                raise ValueError(f"HTTP {response.status}")

            result = json.loads(response.read())

            probability = result["default_probability"]

            if (
                result["prediction"] != 0
                or result["risk_level"] != "low"
                or abs(probability - 0.0297572096) > 0.00001
            ):
                raise ValueError("Unexpected prediction")

        finally:
            connection.close()

        latency = (time.monotonic() - request_start) * 1000

        successful += 1
        latencies.append(latency)

        print(
            f"[OK] Request {successful + failed} | "
            f"HTTP 200 | "
            f"Latency: {latency:.2f} ms"
        )

    except Exception as error:
        failed += 1

        errors.append({
            "time_sec": round(time.monotonic() - start_time, 2),
            "error": str(error)
        })

        print(f"[ERROR] {error}")

    time.sleep(INTERVAL)

total = successful + failed

availability = successful / total * 100 if total else 0

results = {
    "duration_seconds": round(time.monotonic() - start_time, 2),
    "total_requests": total,
    "successful_requests": successful,
    "failed_requests": failed,
    "availability_percent": round(availability, 2),
    "mean_latency_ms": round(mean(latencies), 2) if latencies else None,
    "max_latency_ms": round(max(latencies), 2) if latencies else None,
    "errors": errors
}

REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

with open(REPORT_PATH, "w", encoding="utf-8") as file:
    json.dump(results, file, indent=4, ensure_ascii=False)

print("\n========== RESULTS ==========")
print(f"Всего запросов: {total}")
print(f"Успешных запросов: {successful}")
print(f"Ошибок: {failed}")
print(f"Доступность: {availability:.2f}%")

if latencies:
    print(f"Средняя задержка: {mean(latencies):.2f} ms")
    print(f"Максимальная задержка: {max(latencies):.2f} ms")

print(f"\nРезультаты сохранены: {REPORT_PATH}")