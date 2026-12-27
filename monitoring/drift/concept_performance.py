import argparse
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort

from scipy.special import expit
from scipy.stats import fisher_exact

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    brier_score_loss,
    log_loss,
)


ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "data/processed/credit_data.npz"

MODEL_PATH = (
    ROOT / "models/onnx/credit_scoring_model.onnx"
)

REPORT_DIR = ROOT / "reports/drift"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

RANDOM_STATE = 42

DECISION_THRESHOLD = 0.5
ROC_AUC_DROP_THRESHOLD = 0.05
F1_DROP_THRESHOLD = 0.05
SIGNIFICANCE_LEVEL = 0.05
MIN_RATE_CHANGE = 0.05
MIN_GROUP_SIZE = 30

RISK_BINS = [0.0, 0.1, 0.2, 0.4, 0.6, 1.0]


def create_session():

    return ort.InferenceSession(
        str(MODEL_PATH),
        providers=["CPUExecutionProvider"],
    )


def predict(session, features):

    inputs = session.get_inputs()[0].name

    logits = session.run(
        None,
        {
            inputs: np.asarray(
                features,
                dtype=np.float32,
            )
        },
    )[0]

    probabilities = expit(
        np.asarray(logits, dtype=np.float64).reshape(-1)
    )

    if len(probabilities) != len(features):
        raise ValueError("Prediction size mismatch")

    if not np.isfinite(probabilities).all():
        raise ValueError("Invalid probabilities")

    return probabilities


def validate_data(features, labels):

    if features.ndim != 2 or features.shape[1] != 20:
        raise ValueError("Expected 20 input features")

    if len(features) != len(labels):
        raise ValueError("Inconsistent sample size")

    if not np.isfinite(features).all():
        raise ValueError("Invalid feature values")

    if not np.isin(labels, [0, 1]).all():
        raise ValueError("Invalid labels")

    if len(np.unique(labels)) != 2:
        raise ValueError("Both classes are required")


def calculate_metrics(labels, probabilities):

    predictions = (
        probabilities >= DECISION_THRESHOLD
    ).astype(int)

    return {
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
        "log_loss": float(
            log_loss(labels, probabilities)
        ),
    }


def simulate_concept_drift(labels, fraction):

    result = labels.copy()

    rng = np.random.default_rng(RANDOM_STATE)

    size = int(len(labels) * fraction)

    indices = rng.permutation(len(labels))[:size]

    result[indices] = rng.permutation(
        labels[indices]
    )

    if result.sum() != labels.sum():
        raise RuntimeError("Class balance changed")

    return result


def detect_concept_drift(
    reference_y,
    reference_p,
    current_y,
    current_p,
):

    groups = []

    number_of_tests = len(RISK_BINS) - 1

    corrected_alpha = (
        SIGNIFICANCE_LEVEL / number_of_tests
    )

    for index in range(number_of_tests):

        low = RISK_BINS[index]
        high = RISK_BINS[index + 1]

        ref_mask = (
            (reference_p >= low)
            & (reference_p < high)
        )

        cur_mask = (
            (current_p >= low)
            & (current_p < high)
        )

        if index == number_of_tests - 1:
            ref_mask = reference_p >= low
            cur_mask = current_p >= low

        ref_labels = reference_y[ref_mask]
        cur_labels = current_y[cur_mask]

        if min(len(ref_labels), len(cur_labels)) < MIN_GROUP_SIZE:
            continue

        ref_rate = float(ref_labels.mean())
        cur_rate = float(cur_labels.mean())

        table = [
            [
                int(ref_labels.sum()),
                int(len(ref_labels) - ref_labels.sum()),
            ],
            [
                int(cur_labels.sum()),
                int(len(cur_labels) - cur_labels.sum()),
            ],
        ]

        _, p_value = fisher_exact(
            table,
            alternative="two-sided",
        )

        change = abs(cur_rate - ref_rate)

        detected = (
            p_value < corrected_alpha
            and change >= MIN_RATE_CHANGE
        )

        groups.append({
            "risk_interval": [low, high],
            "reference_size": len(ref_labels),
            "current_size": len(cur_labels),
            "reference_default_rate": ref_rate,
            "current_default_rate": cur_rate,
            "absolute_change": change,
            "p_value": float(p_value),
            "drift_detected": bool(detected),
        })

    if not groups:
        raise ValueError("Insufficient samples in risk groups")

    return {
        "method": "Fisher exact test by predicted risk group",
        "multiple_testing": "Bonferroni",
        "corrected_alpha": corrected_alpha,
        "minimum_rate_change": MIN_RATE_CHANGE,
        "tested_groups": len(groups),
        "drifted_groups": sum(
            group["drift_detected"]
            for group in groups
        ),
        "concept_drift_signal": any(
            group["drift_detected"]
            for group in groups
        ),
        "groups": groups,
    }


def detect_performance_decay(reference, current):

    auc_drop = (
        reference["roc_auc"] - current["roc_auc"]
    )

    f1_drop = (
        reference["f1_score"] - current["f1_score"]
    )

    accuracy_drop = (
        reference["accuracy"] - current["accuracy"]
    )

    return {
        "roc_auc_drop": auc_drop,
        "f1_drop": f1_drop,
        "accuracy_drop": accuracy_drop,
        "roc_auc_threshold": ROC_AUC_DROP_THRESHOLD,
        "f1_threshold": F1_DROP_THRESHOLD,
        "performance_decay": bool(
            auc_drop >= ROC_AUC_DROP_THRESHOLD
            or f1_drop >= F1_DROP_THRESHOLD
        ),
    }


def evaluate(
    name,
    reference_y,
    reference_p,
    current_y,
    current_p,
):

    reference_metrics = calculate_metrics(
        reference_y, reference_p
    )

    current_metrics = calculate_metrics(
        current_y, current_p
    )

    concept = detect_concept_drift(
        reference_y,
        reference_p,
        current_y,
        current_p,
    )

    performance = detect_performance_decay(
        reference_metrics,
        current_metrics,
    )

    return {
        "scenario": name,
        "sample_size": len(current_y),
        "default_rate": float(current_y.mean()),
        "metrics": current_metrics,
        "concept_drift": concept,
        "performance_decay": performance,
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--current",
        type=Path,
        help="NPZ with standardized X and observed y",
    )

    args = parser.parse_args()

    print("========== MODEL MONITORING ==========")

    session = create_session()

    print("Model:", MODEL_PATH.name)
    print("Providers:", session.get_providers())

    with np.load(DATA_PATH, allow_pickle=False) as data:

        features = data["X_test"].copy()
        labels = data["y_test"].reshape(-1).copy()

    validate_data(features, labels)

    labels = labels.astype(int)

    probabilities = predict(session, features)

    full_metrics = calculate_metrics(
        labels, probabilities
    )

    print("\n========== FULL TEST DATASET ==========")
    print("Samples:", len(labels))

    for name, value in full_metrics.items():
        print(f"{name}: {value:.6f}")

    rng = np.random.default_rng(RANDOM_STATE)

    indices = rng.permutation(len(labels))

    midpoint = len(labels) // 2

    reference_idx = indices[:midpoint]
    current_idx = indices[midpoint:]

    reference_y = labels[reference_idx]
    reference_p = probabilities[reference_idx]

    current_y = labels[current_idx]
    current_p = probabilities[current_idx]

    reference_metrics = calculate_metrics(
        reference_y, reference_p
    )

    print("\n========== REFERENCE DATA ==========")
    print("Reference samples:", len(reference_y))
    print("Current samples:", len(current_y))

    for name, value in reference_metrics.items():
        print(f"{name}: {value:.6f}")

    results = []

    if args.current:

        with np.load(
            args.current,
            allow_pickle=False,
        ) as data:

            x_new = data["X"]
            y_new = data["y"].reshape(-1)

        validate_data(x_new, y_new)

        new_probabilities = predict(session, x_new)

        results.append(
            evaluate(
                "observed_data",
                reference_y,
                reference_p,
                y_new.astype(int),
                new_probabilities,
            )
        )

        mode = "observed_labeled_batch"

    else:

        scenarios = {
            "baseline": 0.0,
            "weak_drift": 0.10,
            "moderate_drift": 0.20,
            "strong_drift": 0.30,
            "severe_drift": 0.50,
        }

        for name, fraction in scenarios.items():

            changed_y = simulate_concept_drift(
                current_y, fraction
            )

            result = evaluate(
                name,
                reference_y,
                reference_p,
                changed_y,
                current_p,
            )

            result["permutation_fraction"] = fraction

            result["actual_changed_labels"] = int(
                np.sum(changed_y != current_y)
            )

            result["actual_changed_fraction"] = float(
                np.mean(changed_y != current_y)
            )

            results.append(result)

        mode = "synthetic_concept_drift"

    print("\n========== PERFORMANCE COMPARISON ==========")

    print(
        f"{'Scenario':<18}"
        f"{'Accuracy':>11}"
        f"{'Precision':>12}"
        f"{'Recall':>10}"
        f"{'F1':>10}"
        f"{'ROC-AUC':>11}"
    )

    for result in results:

        m = result["metrics"]

        print(
            f"{result['scenario']:<18}"
            f"{m['accuracy']:>11.4f}"
            f"{m['precision']:>12.4f}"
            f"{m['recall']:>10.4f}"
            f"{m['f1_score']:>10.4f}"
            f"{m['roc_auc']:>11.4f}"
        )

    print("\n========== DRIFT DETECTION ==========")

    for result in results:

        concept = result["concept_drift"]
        decay = result["performance_decay"]

        print(f"\n{result['scenario'].upper()}")

        print(
            "Default rate:",
            f"{result['default_rate']:.4f}",
        )

        if "actual_changed_labels" in result:

            print(
                "Changed labels:",
                result["actual_changed_labels"],
            )

        print(
            "Drifted groups:",
            concept["drifted_groups"],
            "/",
            concept["tested_groups"],
        )

        print(
            "Concept drift signal:",
            concept["concept_drift_signal"],
        )

        print(
            "ROC-AUC drop:",
            f"{decay['roc_auc_drop']:.4f}",
        )

        print(
            "F1 drop:",
            f"{decay['f1_drop']:.4f}",
        )

        print(
            "Performance decay:",
            decay["performance_decay"],
        )

    report = {
        "mode": mode,
        "model": MODEL_PATH.name,
        "random_state": RANDOM_STATE,
        "decision_threshold": DECISION_THRESHOLD,
        "reference_size": len(reference_y),
        "full_test_metrics": full_metrics,
        "reference_metrics": reference_metrics,
        "scenarios": results,
    }

    filename = (
        "observed_performance.json"
        if args.current
        else "concept_performance_summary.json"
    )

    output = REPORT_DIR / filename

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

    if not args.current:

        first = results[0]
        last = results[-1]

        checks = {
            "baseline_no_concept_signal":
                not first["concept_drift"]["concept_drift_signal"],

            "baseline_no_performance_decay":
                not first["performance_decay"]["performance_decay"],

            "severe_concept_signal":
                last["concept_drift"]["concept_drift_signal"],

            "severe_performance_decay":
                last["performance_decay"]["performance_decay"],

            "class_balance_preserved":
                all(
                    item["default_rate"] == first["default_rate"]
                    for item in results
                ),
        }

        for name, passed in checks.items():
            print(f"[{'OK' if passed else 'CHECK'}] {name}")

        print(
            "Experiment:",
            "SUCCESS" if all(checks.values())
            else "REVIEW REQUIRED",
        )


if __name__ == "__main__":
    main()
