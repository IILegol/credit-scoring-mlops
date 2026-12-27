from datetime import datetime, timedelta, timezone

from airflow.sdk import DAG, task


default_args = {
    "owner": "ml-team",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


with DAG(
    dag_id="credit_scoring_retraining",
    default_args=default_args,
    description="Scheduled and drift-triggered model retraining",
    start_date=datetime(
        2026, 1, 1, tzinfo=timezone.utc
    ),
    schedule="*/15 * * * *",
    catchup=False,
    max_active_runs=1,
    tags=[
        "mlops",
        "credit-scoring",
        "retraining",
        "drift",
    ],
) as dag:

    @task(
        task_id="check_data_and_drift",
        execution_timeout=timedelta(minutes=10),
    )
    def check_data_and_drift():

        import json
        import os
        import subprocess
        from pathlib import Path

        root = Path(os.environ["PROJECT_ROOT"])

        subprocess.run(
            [
                str(root / ".venv-drift/bin/python"),
                str(
                    root
                    / "scripts/orchestration/retraining_pipeline.py"
                ),
                "check",
            ],
            cwd=root,
            check=True,
        )

        decision = json.loads(
            (
                root / ".retraining-state/decision.json"
            ).read_text(encoding="utf-8")
        )

        return {
            "retrain": decision["retrain"],
            "reasons": decision["reasons"],
            "new_samples": decision["new_samples"],
        }

    @task.short_circuit(
        task_id="should_retrain"
    )
    def should_retrain(decision):

        print("Training decision:", decision)

        return decision["retrain"]

    @task(
        task_id="retrain_model",
        execution_timeout=timedelta(minutes=30),
    )
    def retrain_model():

        import json
        import os
        import subprocess
        from pathlib import Path

        root = Path(os.environ["PROJECT_ROOT"])

        subprocess.run(
            [
                str(root / ".venv312/bin/python"),
                str(
                    root
                    / "scripts/orchestration/retraining_pipeline.py"
                ),
                "train",
            ],
            cwd=root,
            check=True,
        )

        state = json.loads(
            (
                root / ".retraining-state/last_training.json"
            ).read_text(encoding="utf-8")
        )

        print("Model version:", state["version"])

        return state["version"]

    decision = check_data_and_drift()

    gate = should_retrain(decision)

    training = retrain_model()

    gate >> training
