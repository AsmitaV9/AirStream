"""OPTIONAL and UNTESTED. For Airflow 3 on Linux/WSL; set AIRSTREAM_HOME and AIRSTREAM_PYTHON."""
import os
from datetime import datetime

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

with DAG("airstream_daily", start_date=datetime(2026, 1, 1), schedule="@daily", catchup=False, max_active_runs=1):
    BashOperator(task_id="run_pipeline", retries=2,
                 bash_command=f'cd "{os.environ.get("AIRSTREAM_HOME", ".")}" && '
                              f'"{os.environ.get("AIRSTREAM_PYTHON", "python")}" -m airstream run')
