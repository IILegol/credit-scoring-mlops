import http.client
import json
import math
import os
import sys
import time
from datetime import datetime, timezone


ENVIRONMENT = os.getenv("ENVIRONMENT", "staging")

RELEASE_SHA = os.getenv("RELEASE_SHA", "local")

BACKEND_HOST = os.getenv("BACKEND_HOST", "backend-service")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))

FRONTEND_HOST = os.getenv("FRONTEND_HOST", "frontend-service")
FRONTEND_PORT = int(os.getenv("FRONTEND_PORT", "8501"))

TIMEOUT = 10

EXPECTED_PROBABILITY = 0.029757209601345407

FEATURES = {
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


def send_request(host, port, path, payload=None):
    connection = http.client.HTTPConnection(
        host,
        port,
        timeout=TIMEOUT
    )

    start = time.perf_counter()

    try:
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request(
                "POST",
                path,
                body=json.dumps(payload),
                headers={"Content-Type": "application/json"}
            )

        response = connection.getresponse()
        content = response.read().decode("utf-8")

        latency = (time.perf_counter() - start) * 1000

        if response.status != 200:
            raise RuntimeError(
                f"HTTP {response.status} for {path}"
            )

        return content, round(latency, 2)

    finally:
        connection.close()


def check_backend():
    content, latency = send_request(
        BACKEND_HOST,
        BACKEND_PORT,
        "/health"
    )

    result = json.loads(content)

    if result.get("status") != "healthy":
        raise RuntimeError("Backend is unhealthy")

    if result.get("model") != "loaded":
        raise RuntimeError("Model is not loaded")

    return {
        "status": "PASSED",
        "model": result["model"],
        "latency_ms": latency
    }


def check_frontend():
    content, latency = send_request(
        FRONTEND_HOST,
        FRONTEND_PORT,
        "/_stcore/health"
    )

    if content.strip().lower() != "ok":
        raise RuntimeError("Frontend is unhealthy")

    return {
        "status": "PASSED",
        "latency_ms": latency
    }


def check_prediction():
    content, latency = send_request(
        BACKEND_HOST,
        BACKEND_PORT,
        "/predict",
        {"features": FEATURES}
    )

    result = json.loads(content)

    probability = result["default_probability"]

    if not 0 <= probability <= 1:
        raise RuntimeError("Invalid probability")

    if result["prediction"] != 0:
        raise RuntimeError("Unexpected prediction")

    if result["risk_level"] != "low":
        raise RuntimeError("Unexpected risk level")

    if not math.isclose(
        probability,
        EXPECTED_PROBABILITY,
        abs_tol=0.00001
    ):
        raise RuntimeError("Reference prediction mismatch")

    return {
        "status": "PASSED",
        "default_probability": probability,
        "prediction": result["prediction"],
        "risk_level": result["risk_level"],
        "latency_ms": latency
    }


def main():
    print("========== DEPLOYMENT MONITORING ==========")
    print(f"Environment: {ENVIRONMENT}")

    checks = {
        "backend_health": check_backend,
        "frontend_health": check_frontend,
        "model_prediction": check_prediction
    }

    report = {
        "environment": ENVIRONMENT,
        "release_sha": RELEASE_SHA,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": {}
    }

    failed = 0

    for name, check in checks.items():
        try:
            result = check()
            report["checks"][name] = result

            print(
                f"[OK] {name}: "
                f"{result['latency_ms']} ms"
            )

        except Exception as error:
            failed += 1

            report["checks"][name] = {
                "status": "FAILED",
                "error": str(error)
            }

            print(f"[ERROR] {name}: {error}")

    report["total_checks"] = len(checks)
    report["passed_checks"] = len(checks) - failed
    report["failed_checks"] = failed

    report["status"] = (
        "SUCCESS" if failed == 0 else "FAILED"
    )

    print("\n========== MONITORING REPORT ==========")

    print(
        json.dumps(
            report,
            indent=4,
            ensure_ascii=False
        )
    )

    if failed:
        sys.exit(1)

    print("\nDeployment monitoring successful!")


if __name__ == "__main__":
    main()