export PROJECT_ROOT="$(git rev-parse --show-toplevel)"

export AIRFLOW_HOME="$HOME/airflow-credit-scoring"

export AIRFLOW__CORE__DAGS_FOLDER="$PROJECT_ROOT/scripts/orchestration"

export AIRFLOW__CORE__LOAD_EXAMPLES=False

export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=True

export AIRFLOW__CORE__PARALLELISM=2

export AIRFLOW__CORE__MAX_ACTIVE_TASKS_PER_DAG=1

export AIRFLOW__API__PORT=8082

export AIRFLOW__API__HOST=127.0.0.1

export OMP_NUM_THREADS=2
export MKL_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2

source "$PROJECT_ROOT/.venv-airflow/bin/activate"

export AIRFLOW__CORE__EXECUTION_API_SERVER_URL="http://127.0.0.1:8082/execution/"

export AIRFLOW__API__BASE_URL="http://127.0.0.1:8082"
