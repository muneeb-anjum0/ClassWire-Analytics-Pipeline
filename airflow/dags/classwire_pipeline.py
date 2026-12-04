"""Run the synthetic ClassWire batch once per logical day."""
from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="classwire_synthetic_pipeline",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule_interval="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["synthetic", "classwire"],
) as dag:
    migrate = BashOperator(task_id="migrate", bash_command="/opt/classwire/bin/classwire-workflow migrate --date {{ ds }}")
    ingest = BashOperator(task_id="ingest", bash_command="/opt/classwire/bin/classwire-workflow ingest --date {{ ds }}")
    transform = BashOperator(task_id="transform", bash_command="/opt/classwire/bin/classwire-workflow transform --date {{ ds }} --project-dir /opt/classwire-project/dbt")
    migrate >> ingest >> transform
