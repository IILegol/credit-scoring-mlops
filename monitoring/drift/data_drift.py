import json
from pathlib import Path

import numpy as np
import pandas as pd

from evidently import Report
from evidently.presets import DataDriftPreset


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports" / "drift"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42
DRIFT_SHARE = 0.30


def load_data():

    with np.load(
        DATA_DIR / "credit_data.npz",
        allow_pickle=False,
    ) as data:

        keys = {
            key.lower(): key
            for key in data.files
        }

        train = data[keys["x_train"]]
        test = data[keys["x_test"]]

    features = json.loads(
        (DATA_DIR / "feature_names.json").read_text(
            encoding="utf-8"
        )
    )

    if isinstance(features, dict):
        features = features.get(
            "feature_names",
            features.get("features"),
        )

    if not isinstance(features, list):
        raise ValueError("Invalid feature names")

    if train.shape[1] != len(features):
        raise ValueError("Training feature count mismatch")

    if test.shape[1] != len(features):
        raise ValueError("Test feature count mismatch")

    reference = pd.DataFrame(
        train,
        columns=features,
    )

    current = pd.DataFrame(
        test,
        columns=features,
    )

    if not np.isfinite(train).all():
        raise ValueError("Invalid training values")

    if not np.isfinite(test).all():
        raise ValueError("Invalid test values")

    return reference, current


def simulate_data_drift(reference, current):

    shifted = current.copy()

    rng = np.random.default_rng(RANDOM_STATE)

    selected_features = [
        "LIMIT_BAL",
        "AGE",
        "BILL_AMT1",
        "BILL_AMT2",
        "BILL_AMT3",
        "BILL_AMT4",
        "BILL_AMT5",
        "BILL_AMT6",
    ]

    for feature in selected_features:

        if feature not in shifted.columns:
            raise ValueError(
                f"Feature not found: {feature}"
            )

        std = float(reference[feature].std())

        noise = rng.normal(
            loc=0.0,
            scale=0.05 * std,
            size=len(shifted),
        )

        shifted[feature] = (
            shifted[feature].astype(float)
            + 0.8 * std
            + noise
        )

    return shifted, selected_features


def calculate_drift(reference, current, scenario):

    print(f"\n========== {scenario.upper()} ==========")

    report = Report([
        DataDriftPreset(
            columns=list(reference.columns),
            drift_share=DRIFT_SHARE,
        )
    ])

    snapshot = report.run(
        current_data=current,
        reference_data=reference,
    )

    html_path = REPORT_DIR / f"{scenario}.html"

    snapshot.save_html(str(html_path))

    result = snapshot.dict()

    drift_metric = next(
        (
            metric for metric in result["metrics"]
            if "DriftedColumnsCount"
            in metric.get("metric_name", "")
        ),
        None,
    )

    if drift_metric is None:

        print("Available metrics:")

        for metric in result["metrics"]:
            print(metric.get("metric_name"))

        raise RuntimeError(
            "DriftedColumnsCount metric not found"
        )

    values = drift_metric["value"]

    count = int(values["count"])
    share = float(values["share"])

    summary = {
        "scenario": scenario,
        "reference_size": len(reference),
        "current_size": len(current),
        "total_features": len(reference.columns),
        "drifted_features_count": count,
        "drift_share": round(share, 6),
        "drift_percent": round(share * 100, 2),
        "threshold": DRIFT_SHARE,
        "dataset_drift_detected": share >= DRIFT_SHARE,
    }

    print("Reference samples:", len(reference))
    print("Current samples:", len(current))
    print("Total features:", len(reference.columns))
    print("Drifted features:", count)
    print(f"Drift share: {share:.2%}")
    print("Dataset drift:", summary["dataset_drift_detected"])
    print("HTML report:", html_path.name)

    return summary


def main():

    print("========== DATA DRIFT MONITORING ==========")

    reference, current = load_data()

    print("Reference shape:", reference.shape)
    print("Current shape:", current.shape)

    baseline = calculate_drift(
        reference,
        current,
        "data_drift_baseline",
    )

    shifted, features = simulate_data_drift(
        reference,
        current,
    )

    simulated = calculate_drift(
        reference,
        shifted,
        "data_drift_simulated",
    )

    results = {
        "library": "Evidently AI",
        "reference_data": "training dataset",
        "current_data": "test dataset",
        "random_state": RANDOM_STATE,
        "experiment_type": "synthetic_distribution_shift",
        "feature_shift_std": 0.8,
        "noise_std": 0.05,
        "modified_features": features,
        "baseline": baseline,
        "simulated": simulated,
        "drift_change_percentage_points": round(
            simulated["drift_percent"]
            - baseline["drift_percent"],
            2,
        ),
    }

    output = REPORT_DIR / "data_drift_summary.json"

    output.write_text(
        json.dumps(
            results,
            indent=4,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    print("\n========== COMPARISON ==========")

    print(
        "Baseline:",
        baseline["drifted_features_count"],
        "/",
        baseline["total_features"],
    )

    print(
        "Simulated:",
        simulated["drifted_features_count"],
        "/",
        simulated["total_features"],
    )

    print(
        "Drift change:",
        results["drift_change_percentage_points"],
        "percentage points",
    )

    print("Summary:", output)

    if (
        not baseline["dataset_drift_detected"]
        and simulated["dataset_drift_detected"]
    ):
        print("Data drift experiment: SUCCESS")
    else:
        print("Data drift experiment: REVIEW REQUIRED")


if __name__ == "__main__":
    main()
