import json
import tempfile

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import retraining_pipeline as pipeline


ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "reports/retraining/trigger_validation.json"

RANDOM_STATE = 42

rng = np.random.default_rng(RANDOM_STATE)


def run_experiment():

    with np.load(
        pipeline.BASE_DATA,
        allow_pickle=False,
    ) as data:

        features = data["X_test"].copy()
        labels = data["y_test"].copy()

    indices = rng.permutation(len(features))

    features = features[indices]
    labels = labels[indices]

    results = []

    with tempfile.TemporaryDirectory() as temporary:

        sandbox = Path(temporary)

        pipeline.STATE_DIR = sandbox / "state"
        pipeline.STATE_DIR.mkdir()

        pipeline.STATE_FILE = (
            pipeline.STATE_DIR / "last_training.json"
        )

        original_root = pipeline.ROOT

        def execute_case(
            name,
            sample_count,
            days_since_training,
            expected_trigger=None,
            drift=False,
            concept=False,
        ):

            with tempfile.TemporaryDirectory(
                dir=original_root / "data/incoming"
            ) as incoming:

                pipeline.INCOMING = Path(incoming)

                state = {
                    "last_training": (
                        datetime.now(timezone.utc)
                        - timedelta(days=days_since_training)
                    ).isoformat(),
                    "processed_batches": [],
                }

                pipeline.save_json(
                    pipeline.STATE_FILE,
                    state,
                )

                if sample_count:

                    x = features[:sample_count].copy()
                    y = labels[:sample_count].copy()

                    if drift:

                        for column in [
                            0, 1, 8, 9, 10, 11, 12, 13
                        ]:
                            x[:, column] += 1.5

                    if concept:
                        y = rng.permutation(y)

                    np.savez_compressed(
                        pipeline.INCOMING / "experiment.npz",
                        X=x,
                        y=y,
                    )

                print(f"\n========== {name} ==========")

                decision = pipeline.check_triggers()

                if expected_trigger is None:

                    passed = not decision["retrain"]

                else:

                    passed = (
                        decision["retrain"]
                        and expected_trigger
                        in decision["reasons"]
                    )

                results.append({
                    "scenario": name,
                    "sample_count": sample_count,
                    "days_since_training": days_since_training,
                    "expected_trigger": expected_trigger,
                    "actual_triggers": decision["reasons"],
                    "drift": decision["drift"],
                    "retrain": decision["retrain"],
                    "passed": bool(passed),
                })

                print(
                    "Scenario result:",
                    "PASSED" if passed else "CHECK",
                )

        execute_case(
            "NO_NEW_DATA",
            sample_count=0,
            days_since_training=1,
        )

        execute_case(
            "SCHEDULED_RETRAINING",
            sample_count=0,
            days_since_training=8,
            expected_trigger="scheduled_retraining",
        )

        execute_case(
            "NEW_DATA",
            sample_count=1200,
            days_since_training=1,
            expected_trigger="new_data",
        )

        execute_case(
            "DATA_DRIFT",
            sample_count=600,
            days_since_training=1,
            expected_trigger="data_drift",
            drift=True,
        )

        execute_case(
            "CONCEPT_DRIFT",
            sample_count=900,
            days_since_training=1,
            expected_trigger="concept_drift",
            concept=True,
        )

    report = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "experiment_type": "isolated_trigger_validation",
        "random_state": RANDOM_STATE,
        "total_scenarios": len(results),
        "passed_scenarios": sum(
            item["passed"] for item in results
        ),
        "scenarios": results,
        "status": (
            "SUCCESS"
            if all(item["passed"] for item in results)
            else "REVIEW_REQUIRED"
        ),
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        json.dumps(
            report,
            indent=4,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    print("\n========== TRIGGER SUMMARY ==========")

    for item in results:

        status = "OK" if item["passed"] else "CHECK"

        print(
            f"[{status}] {item['scenario']}"
            f" | Retrain: {item['retrain']}"
            f" | Reasons: {item['actual_triggers']}"
        )

    print("\nPassed:", report["passed_scenarios"])
    print("Total:", report["total_scenarios"])
    print("Status:", report["status"])
    print("Report:", OUTPUT)


if __name__ == "__main__":
    run_experiment()
