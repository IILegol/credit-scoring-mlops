import json

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import numpy as np

from fastapi.testclient import TestClient

from scipy.stats import norm

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    brier_score_loss,
    confusion_matrix,
)

from ab_router import (
    app,
    MODEL_PATHS,
    MODEL_NAMES,
    RANDOM_STATE,
    SAMPLE_SIZE,
    assign_group,
    inference,
)


ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "data/processed/credit_data.npz"

REPORT_DIR = ROOT / "reports/ab_testing"

REPORT_DIR.mkdir(parents=True, exist_ok=True)


def calculate_metrics(group, records):

    labels = np.asarray([
        row["label"] for row in records
    ])

    predictions = np.asarray([
        row["prediction"] for row in records
    ])

    probabilities = np.asarray([
        row["probability"] for row in records
    ])

    latencies = np.asarray([
        row["latency_ms"] for row in records
    ])

    api_latencies = np.asarray([
        row["api_latency_ms"] for row in records
    ])

    return {
        "model": MODEL_NAMES[group],

        "model_size_kb": (
            MODEL_PATHS[group].stat().st_size / 1024
        ),

        "samples": len(records),

        "default_rate": float(labels.mean()),

        "accuracy": float(
            accuracy_score(labels, predictions)
        ),

        "precision": float(
            precision_score(
                labels, predictions, zero_division=0
            )
        ),

        "recall": float(
            recall_score(
                labels, predictions, zero_division=0
            )
        ),

        "f1_score": float(
            f1_score(
                labels, predictions, zero_division=0
            )
        ),

        "roc_auc": float(
            roc_auc_score(labels, probabilities)
        ),

        "brier_score": float(
            brier_score_loss(labels, probabilities)
        ),

        "confusion_matrix": confusion_matrix(
            labels, predictions, labels=[0, 1]
        ).tolist(),

        "correct_predictions": int(
            np.sum(labels == predictions)
        ),

        "mean_inference_ms": float(
            np.mean(latencies)
        ),

        "median_inference_ms": float(
            np.median(latencies)
        ),

        "p95_inference_ms": float(
            np.percentile(latencies, 95)
        ),

        "p99_inference_ms": float(
            np.percentile(latencies, 99)
        ),

        "mean_testclient_ms": float(
            np.mean(api_latencies)
        ),
    }


def compare_accuracy(a, b):

    p_a = a["accuracy"]
    p_b = b["accuracy"]

    n_a = a["samples"]
    n_b = b["samples"]

    pooled = (
        a["correct_predictions"]
        + b["correct_predictions"]
    ) / (n_a + n_b)

    standard_error = np.sqrt(
        pooled * (1 - pooled)
        * (1 / n_a + 1 / n_b)
    )

    difference = p_b - p_a

    if standard_error > 0:
        z_score = difference / standard_error
        p_value = 2 * norm.sf(abs(z_score))
    else:
        z_score = 0.0
        p_value = 1.0

    ci_error = np.sqrt(
        p_a * (1 - p_a) / n_a
        + p_b * (1 - p_b) / n_b
    )

    margin = norm.ppf(0.975) * ci_error

    return {
        "test": "Two-sided two-proportion Z-test",
        "primary_metric": "accuracy",
        "significance_level": 0.05,
        "accuracy_difference_B_minus_A": float(difference),
        "z_score": float(z_score),
        "p_value": float(p_value),
        "statistically_significant": bool(
            p_value < 0.05
        ),
        "confidence_interval_95": [
            float(difference - margin),
            float(difference + margin),
        ],
    }


def main():

    print("========== A/B TESTING ==========")

    with np.load(
        DATA_PATH,
        allow_pickle=False,
    ) as data:

        x = data["X_test"].copy()
        y = data["y_test"].reshape(-1).copy()

    assert x.shape == (SAMPLE_SIZE, 20)
    assert len(y) == SAMPLE_SIZE
    assert np.isfinite(x).all()
    assert np.isin(y, [0, 1]).all()

    print("Dataset shape:", x.shape)
    print("Model A:", MODEL_NAMES["A"])
    print("Model B:", MODEL_NAMES["B"])

    print("\n========== WARMUP ==========")

    for group in ["A", "B"]:

        for i in range(100):
            inference(group, x[i])

        print(f"[OK] Model {group}: 100 warmup requests")

    records = {"A": [], "B": []}

    errors = []

    successful = 0

    with TestClient(app) as client:

        print("\n========== HEALTH ==========")

        health = client.get("/health")

        assert health.status_code == 200

        print(health.json())

        print("\n========== ROUTING VALIDATION ==========")

        for request_id in range(20):

            payload = {
                "request_id": request_id,
                "features": x[request_id].tolist(),
            }

            first = client.post(
                "/predict",
                json=payload,
            )

            second = client.post(
                "/predict",
                json=payload,
            )

            assert first.status_code == 200
            assert second.status_code == 200

            assert (
                first.json()["group"]
                == second.json()["group"]
            )

        print("[OK] Stable request assignment")
        print("[OK] Both models loaded")

        print("\n========== REQUEST PROCESSING ==========")

        start = perf_counter()

        for i in range(SAMPLE_SIZE):

            payload = {
                "request_id": i,
                "features": x[i].tolist(),
            }

            request_start = perf_counter()

            response = client.post(
                "/predict",
                json=payload,
            )

            elapsed_ms = (
                perf_counter() - request_start
            ) * 1000

            if response.status_code != 200:

                errors.append({
                    "request_id": i,
                    "status_code": response.status_code,
                })

                continue

            result = response.json()

            group = result["group"]

            assert group == assign_group(i)
            assert result["request_id"] == i
            assert result["model"] == MODEL_NAMES[group]
            assert 0 <= result["default_probability"] <= 1

            records[group].append({
                "label": int(y[i]),
                "prediction": result["prediction"],
                "probability": result["default_probability"],
                "latency_ms": result["inference_latency_ms"],
                "api_latency_ms": elapsed_ms,
            })

            successful += 1

            if (i + 1) % 1000 == 0:

                print(
                    f"Processed: {i + 1}/{SAMPLE_SIZE}",
                    flush=True,
                )

        duration = perf_counter() - start

    print("\n========== TRAFFIC DISTRIBUTION ==========")

    for group in ["A", "B"]:

        count = len(records[group])

        print(
            f"Group {group}: {count} requests "
            f"({count / SAMPLE_SIZE:.2%})"
        )

    print("Successful requests:", successful)
    print("Failed requests:", len(errors))
    print("Duration:", round(duration, 2), "seconds")

    if errors:
        raise RuntimeError(
            f"Failed requests: {len(errors)}"
        )

    assert len(records["A"]) == 3000
    assert len(records["B"]) == 3000

    a = calculate_metrics("A", records["A"])
    b = calculate_metrics("B", records["B"])

    comparison = compare_accuracy(a, b)

    print("\n========== MODEL COMPARISON ==========")

    print(
        f"{'Metric':<26}"
        f"{'A (FP32)':>15}"
        f"{'B (INT8)':>15}"
    )

    for metric in [
        "samples",
        "model_size_kb",
        "default_rate",
        "accuracy",
        "precision",
        "recall",
        "f1_score",
        "roc_auc",
        "brier_score",
        "mean_inference_ms",
        "median_inference_ms",
        "p95_inference_ms",
        "p99_inference_ms",
        "mean_testclient_ms",
    ]:

        print(
            f"{metric:<26}"
            f"{a[metric]:>15.6f}"
            f"{b[metric]:>15.6f}"
        )

    print("\n========== STATISTICAL TEST ==========")

    difference = comparison[
        "accuracy_difference_B_minus_A"
    ]

    ci = comparison["confidence_interval_95"]

    print(f"Accuracy difference: {difference:.4%}")
    print(f"Z-score: {comparison['z_score']:.6f}")
    print(f"P-value: {comparison['p_value']:.6f}")

    print(
        f"95% CI: [{ci[0]:.4%}, {ci[1]:.4%}]"
    )

    print(
        "Statistically significant:",
        comparison["statistically_significant"],
    )

    size_reduction = (
        1 - b["model_size_kb"] / a["model_size_kb"]
    ) * 100

    speedup = (
        a["median_inference_ms"]
        / b["median_inference_ms"]
    )

    print("\n========== OPTIMIZATION ==========")

    print(f"Model size reduction: {size_reduction:.2f}%")
    print(f"Median inference speedup B/A: {speedup:.3f}x")

    report = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "experiment": "Randomized offline A/B testing",

        "execution": "FastAPI TestClient",

        "dataset": "UCI Credit Card test dataset",

        "random_state": RANDOM_STATE,

        "total_requests": SAMPLE_SIZE,

        "successful_requests": successful,

        "failed_requests": len(errors),

        "availability_percent": (
            successful / SAMPLE_SIZE * 100
        ),

        "duration_seconds": duration,

        "allocation": {
            "A": 0.5,
            "B": 0.5,
        },

        "group_A": a,
        "group_B": b,

        "statistical_test": comparison,

        "model_size_reduction_percent": size_reduction,

        "median_inference_speedup": speedup,

        "status": "SUCCESS",
    }

    output = REPORT_DIR / "ab_test_results.json"

    output.write_text(
        json.dumps(
            report,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        ) + "\n",
        encoding="utf-8",
    )

    print("\n========== RESULTS ==========")
    print("Report:", output)
    print("A/B testing: SUCCESS")


if __name__ == "__main__":
    main()
