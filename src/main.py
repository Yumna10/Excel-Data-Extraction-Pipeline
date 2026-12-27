
import logging
from pathlib import Path

import pandas as pd

from excel_reader import iter_workbooks
from arabic_cleaning import clean_dataframe
from transformations import transform_all
from validation import run_validation


def setup_logging(log_dir):
    log_dir.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "pipeline.log", encoding="utf-8"),
            logging.StreamHandler()
        ],
        force=True
    )

    return logging.getLogger(__name__)


def main():
    project_dir = Path(__file__).resolve().parent.parent

    input_dir = project_dir / "input"
    output_dir = project_dir / "output"
    output_file = output_dir / "Sample_Output.csv"
    log_dir = project_dir / "logs"

    logger = setup_logging(log_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("DATA EXTRACTION PIPELINE STARTED")

    total_records = 0
    processed_files = 0
    first_file = True

    try:
        for file_path, sheets in iter_workbooks(input_dir):
            logger.info("Processing workbook: %s", file_path.name)

            cleaned_sheets = {
                name: clean_dataframe(df)
                for name, df in sheets.items()
            }

            result = transform_all(cleaned_sheets)

            logger.info("Extracted records: %d", len(result))

            report = run_validation(result)

            if not (report["status"] == "PASS").all():
                raise ValueError(
                    f"Validation failed for {file_path.name}"
                )

            result.to_csv(
                output_file,
                index=False,
                encoding="utf-8-sig" if first_file else "utf-8",
                mode="w" if first_file else "a",
                header=first_file
            )

            total_records += len(result)
            processed_files += 1
            first_file = False

            del sheets, cleaned_sheets, result

            logger.info("Completed workbook: %s", file_path.name)

        if processed_files == 0:
            raise FileNotFoundError("No Excel workbooks found.")

        logger.info("Pipeline completed successfully.")
        logger.info("Workbooks processed: %d", processed_files)
        logger.info("Total records exported: %d", total_records)
        logger.info("Output file: %s", output_file)

    except Exception:
        logger.exception("Pipeline failed.")
        raise


if __name__ == "__main__":
    main()
