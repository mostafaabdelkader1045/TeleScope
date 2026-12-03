from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys

from airflow.sdk import dag, task


PROJECT_DIR = Path(
    os.getenv("TELESCOPE_PROJECT_DIR", "/opt/airflow/telescope_project")
)


@dag(
    dag_id="telescope_data_transformation",
    start_date=datetime(2026, 11, 24),
    schedule=None,
    catchup=False,
    tags=["telescope", "data-transformation"],
)
def telescope_data_transformation():

    @task
    def run_offers_transformation():

        raw_data_path = Path(os.environ["RAW_DATA_PATH"])

        if not PROJECT_DIR.is_dir():
            raise FileNotFoundError(
                f"Project directory not found: {PROJECT_DIR}"
            )

        if not raw_data_path.is_file():
            raise FileNotFoundError(
                f"Offers data not found: {raw_data_path}"
            )

        subprocess.run(
            [
                sys.executable,
                "-m",
                "src.data_transformation.offers_transformation",
            ],
            cwd=PROJECT_DIR,
            check=True,
        )

    @task
    def run_reviews_transformation():

        input_dir = Path(os.environ["TELESCOPE_INPUT_DIR"])
        output_dir = Path(os.environ["TELESCOPE_OUTPUT_DIR"])

        if not PROJECT_DIR.is_dir():
            raise FileNotFoundError(
                f"Project directory not found: {PROJECT_DIR}"
            )

        if not input_dir.is_dir():
            raise FileNotFoundError(
                f"Reviews input directory not found: {input_dir}"
            )

        output_dir.mkdir(parents=True, exist_ok=True)

        subprocess.run(
            [
                sys.executable,
                "-m",
                "src.data_transformation.reviews_transformation",
            ],
            cwd=PROJECT_DIR,
            check=True,
        )

    offers_task = run_offers_transformation()
    reviews_task = run_reviews_transformation()

    offers_task >> reviews_task


telescope_data_transformation()