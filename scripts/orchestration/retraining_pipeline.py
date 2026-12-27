import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]

BASE_DATA = ROOT / "data/processed/credit_data.npz"

INCOMING = ROOT / "data/incoming"
MODELS = ROOT / "models/retrained"
REPORTS = ROOT / "reports/retraining"
STATE_DIR = ROOT / ".retraining-state"

STATE_FILE = STATE_DIR / "last_training.json"

TRAIN_PYTHON = ROOT / ".venv312/bin/python"
DRIFT_PYTHON = ROOT / ".venv-drift/bin/python"

TRAINING_SCRIPT = ROOT / "scripts/model_training/train_model.py"
ONNX_SCRIPT = ROOT / "scripts/model_training/onnx_conversion.py"

MIN_NEW_SAMPLES = 1000
MIN_DRIFT_SAMPLES = 300
RETRAINING_INTERVAL_DAYS = 7
DRIFT_THRESHOLD = 0.30

for directory in [INCOMING, MODELS, REPORTS, STATE_DIR]:
    directory.mkdir(parents=True, exist_ok=True)


def save_json(path, data):

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        ) + "\n",
        encoding="utf-8",
    )

    temporary.replace(path)


def load_state():

    if not STATE_FILE.exists():
        return {
            "last_training": None,
            "processed_batches": [],
        }

    return json.loads(
        STATE_FILE.read_text(encoding="utf-8")
    )


def file_hash(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def read_batch(path):

    with np.load(path, allow_pickle=False) as data:

        features = np.asarray(
            data["X"],
            dtype=np.float32,
        )

        labels = np.asarray(
            data["y"],
            dtype=np.float32,
        ).reshape(-1)

    if features.ndim != 2 or features.shape[1] != 20:
        raise ValueError(f"Invalid feature shape: {path.name}")

    if len(features) != len(labels):
        raise ValueError(f"Invalid label count: {path.name}")

    if not len(labels):
        raise ValueError(f"Empty batch: {path.name}")

    if not np.isfinite(features).all():
        raise ValueError(f"Invalid features: {path.name}")

    if not np.isin(labels, [0, 1]).all():
        raise ValueError(f"Invalid labels: {path.name}")

    return features, labels


def find_batches():

    batches = {}

    for path in sorted(INCOMING.glob("*.npz")):

        digest = file_hash(path)

        if digest in batches:
            continue

        features, labels = read_batch(path)

        batches[digest] = {
            "path": str(path.relative_to(ROOT)),
            "samples": len(labels),
        }

    return batches


def merge_batches(batches):

    x_parts = []
    y_parts = []

    for digest, item in batches.items():

        path = ROOT / item["path"]

        if file_hash(path) != digest:
            raise RuntimeError(
                f"Batch changed: {path.name}"
            )

        features, labels = read_batch(path)

        x_parts.append(features)
        y_parts.append(labels)

    return np.concatenate(x_parts), np.concatenate(y_parts)


def analyze_drift(batches):

    result = {
        "data_drift": False,
        "concept_drift": False,
        "performance_decay": False,
        "drift_share": None,
        "status": "INSUFFICIENT_DATA",
    }

    sample_count = sum(
        item["samples"]
        for item in batches.values()
    )

    if sample_count < MIN_DRIFT_SAMPLES:
        return result

    sys.path.insert(
        0,
        str(ROOT / "monitoring/drift"),
    )

    import pandas as pd
    import data_drift
    import concept_performance

    x_new, y_new = merge_batches(batches)

    reference, historical = data_drift.load_data()

    current = pd.DataFrame(
        x_new,
        columns=reference.columns,
    )

    data_drift.REPORT_DIR = STATE_DIR

    summary = data_drift.calculate_drift(
        reference,
        current,
        "incoming_data_drift",
    )

    result["drift_share"] = summary["drift_share"]

    result["data_drift"] = (
        summary["drift_share"] >= DRIFT_THRESHOLD
    )

    result["status"] = "DATA_DRIFT_EVALUATED"

    if len(np.unique(y_new)) < 2:
        return result

    with np.load(BASE_DATA, allow_pickle=False) as data:
        y_ref = data["y_test"].astype(int).reshape(-1)

    session = concept_performance.create_session()

    p_ref = concept_performance.predict(
        session,
        historical.to_numpy(),
    )

    p_new = concept_performance.predict(
        session,
        x_new,
    )

    evaluation = concept_performance.evaluate(
        "incoming_labeled_data",
        y_ref,
        p_ref,
        y_new.astype(int),
        p_new,
    )

    result["concept_drift"] = evaluation[
        "concept_drift"
    ]["concept_drift_signal"]

    result["performance_decay"] = evaluation[
        "performance_decay"
    ]["performance_decay"]

    result["status"] = "EVALUATED"

    return result


def check_triggers():

    state = load_state()
    batches = find_batches()

    processed = set(state["processed_batches"])

    missing = processed - set(batches)

    if missing:
        raise RuntimeError(
            "Previously used batches are missing. "
            "Keep incoming NPZ files for cumulative retraining."
        )

    new_batches = {
        key: value
        for key, value in batches.items()
        if key not in processed
    }

    new_samples = sum(
        item["samples"]
        for item in new_batches.values()
    )

    now = datetime.now(timezone.utc)

    if state["last_training"] is None:
        scheduled = True
    else:
        last = datetime.fromisoformat(
            state["last_training"]
        )

        scheduled = (
            now - last
            >= timedelta(days=RETRAINING_INTERVAL_DAYS)
        )

    drift = analyze_drift(new_batches)

    reasons = []

    if scheduled:
        reasons.append("scheduled_retraining")

    if new_samples >= MIN_NEW_SAMPLES:
        reasons.append("new_data")

    if drift["data_drift"]:
        reasons.append("data_drift")

    if drift["concept_drift"]:
        reasons.append("concept_drift")

    if drift["performance_decay"]:
        reasons.append("performance_decay")

    decision = {
        "checked_at": now.isoformat(),
        "scheduled": scheduled,
        "new_samples": new_samples,
        "new_batches": len(new_batches),
        "all_batches": batches,
        "drift": drift,
        "reasons": reasons,
        "retrain": bool(reasons),
    }

    save_json(
        STATE_DIR / "decision.json",
        decision,
    )

    print("\n========== TRIGGER DECISION ==========")

    print(json.dumps(
        decision,
        indent=4,
        ensure_ascii=False,
    ))

    return decision


def retrain():

    decision_path = STATE_DIR / "decision.json"

    decision = json.loads(
        decision_path.read_text(encoding="utf-8")
    )

    if not decision["retrain"]:
        print("Retraining not required")
        return

    state = load_state()

    if (
        state["last_training"]
        and state["last_training"] >= decision["checked_at"]
    ):
        print("Decision already processed")
        return

    version = datetime.now(timezone.utc).strftime(
        "v%Y%m%d_%H%M%S_%f"
    )

    destination = MODELS / version

    print("\n========== RETRAINING ==========")
    print("Version:", version)
    print("Reasons:", decision["reasons"])

    with tempfile.TemporaryDirectory(
        dir=STATE_DIR
    ) as temporary:

        workspace = Path(temporary)

        scripts = workspace / "scripts/model_training"
        processed = workspace / "data/processed"

        scripts.mkdir(parents=True)
        processed.mkdir(parents=True)

        shutil.copy2(
            TRAINING_SCRIPT,
            scripts / "train_model.py",
        )

        shutil.copy2(
            ONNX_SCRIPT,
            scripts / "onnx_conversion.py",
        )

        with np.load(
            BASE_DATA,
            allow_pickle=False,
        ) as data:

            x_train = data["X_train"].copy()
            y_train = data["y_train"].copy()
            x_test = data["X_test"].copy()
            y_test = data["y_test"].copy()

        if decision["all_batches"]:

            x_new, y_new = merge_batches(
                decision["all_batches"]
            )

            x_train = np.concatenate(
                [x_train, x_new]
            )

            y_train = np.concatenate(
                [y_train, y_new]
            )

        np.savez_compressed(
            processed / "credit_data.npz",
            X_train=x_train,
            y_train=y_train,
            X_test=x_test,
            y_test=y_test,
        )

        environment = os.environ.copy()

        environment["OMP_NUM_THREADS"] = "2"
        environment["MKL_NUM_THREADS"] = "2"
        environment["OPENBLAS_NUM_THREADS"] = "2"

        subprocess.run(
            [
                str(TRAIN_PYTHON),
                str(scripts / "train_model.py"),
            ],
            cwd=workspace,
            env=environment,
            check=True,
        )

        subprocess.run(
            [
                str(TRAIN_PYTHON),
                str(scripts / "onnx_conversion.py"),
            ],
            cwd=workspace,
            env=environment,
            check=True,
        )

        original = workspace / "models/original"
        onnx = workspace / "models/onnx"

        metrics = json.loads(
            (original / "training_metrics.json").read_text(
                encoding="utf-8"
            )
        )

        staging = workspace / "candidate"
        staging.mkdir()

        shutil.copy2(
            original / "credit_scoring_model.pth",
            staging,
        )

        shutil.copy2(
            original / "training_metrics.json",
            staging,
        )

        shutil.copy2(
            onnx / "credit_scoring_model.onnx",
            staging,
        )

        shutil.copy2(
            ROOT / "data/processed/scaler.joblib",
            staging,
        )

        shutil.copy2(
            ROOT / "data/processed/feature_names.json",
            staging,
        )

        finished = datetime.now(timezone.utc).isoformat()

        report = {
            "version": version,
            "finished_at": finished,
            "trigger_reasons": decision["reasons"],
            "training_samples": len(x_train),
            "test_samples": len(x_test),
            "new_samples": decision["new_samples"],
            "processed_batches": list(
                decision["all_batches"]
            ),
            "metrics": metrics,
            "onnx_sha256": file_hash(
                staging / "credit_scoring_model.onnx"
            ),
            "production_model_replaced": False,
            "status": "SUCCESS",
        }

        save_json(
            staging / "metadata.json",
            report,
        )

        staging.rename(destination)

        save_json(
            REPORTS / f"{version}.json",
            report,
        )

        save_json(
            STATE_FILE,
            {
                "last_training": finished,
                "version": version,
                "processed_batches": list(
                    decision["all_batches"]
                ),
            },
        )

        print("\n========== RETRAINING RESULTS ==========")

        print(json.dumps(
            report,
            indent=4,
            ensure_ascii=False,
        ))

        print("Candidate model saved:", destination)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=["check", "train"],
    )

    args = parser.parse_args()

    if args.action == "check":
        check_triggers()
    else:
        retrain()


if __name__ == "__main__":
    main()
