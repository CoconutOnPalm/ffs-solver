#!/usr/bin/env python3
"""Export benchmark result JSON files as spreadsheet-friendly CSV files."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


RESULTS_DIRECTORY = Path(__file__).parent / "results"
OUTPUT_DIRECTORY = RESULTS_DIRECTORY / "csv"
DATASETS = {
    "r0": "R0",
    "TWT-impossible": "TI",
    "TWT-possible": "TP",
}
DATA_CATEGORIES = {
    "bulk-only": "bulk",
    "detail-only": "detail",
    "lizard": "mixed",
}
CSV_COLUMNS = (
    "dataset_category",
    "test_set",
    "test_name",
    "dispatching",
    "improvement",
    "neighborhood",
    "initial_makespan",
    "initial_tardiness",
    "makespan",
    "tardiness",
    "computing_time_seconds",
)
RESULT_COLUMNS = {
    "test_set": "test_set",
    "test_name": "test_name",
    "dispatching": "dispatch",
    "improvement": "improve",
    "neighborhood": "neighborhood",
    "initial_makespan": "initial_makespan",
    "initial_tardiness": "initial_tardiness",
    "makespan": "makespan",
    "tardiness": "tardiness",
    "computing_time_seconds": "computing_time_seconds",
}


def read_tests(path: Path) -> list[dict[str, Any]]:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read benchmark result {path}: {error}") from error
    tests = result.get("tests") if isinstance(result, dict) else None
    if not isinstance(tests, list):
        raise ValueError(f"Benchmark result {path} does not contain a tests list")
    return tests


def export_results() -> int:
    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    files_written = 0

    for test_kind in ("dispatch-test", "improve-test"):
        for target in ("Cmax", "TWT"):
            for directory_name, dataset_name in DATASETS.items():
                dataset_directory = (
                    RESULTS_DIRECTORY
                    / test_kind
                    / f"target-{target}"
                    / "datasets"
                    / directory_name
                )
                source_files = sorted(dataset_directory.glob("*.json"))
                categorized_files = {
                    category: [
                        path
                        for path in source_files
                        if f"-{filename_marker}-" in path.name
                    ]
                    for filename_marker, category in DATA_CATEGORIES.items()
                }

                for category, matches in categorized_files.items():
                    if len(matches) != 1:
                        raise ValueError(
                            f"Expected exactly one {category} JSON file in "
                            f"{dataset_directory}, found {len(matches)}"
                        )

                output_path = (
                    OUTPUT_DIRECTORY
                    / f"{dataset_name}-{target}-"
                    f"{'dispatch' if test_kind == 'dispatch-test' else 'improve'}.csv"
                )
                with output_path.open("w", encoding="utf-8", newline="") as output_file:
                    writer = csv.DictWriter(output_file, fieldnames=CSV_COLUMNS)
                    writer.writeheader()
                    for category, matches in categorized_files.items():
                        for test in read_tests(matches[0]):
                            if not isinstance(test, dict):
                                raise ValueError(
                                    f"Result row in {matches[0]} is not a JSON object"
                                )
                            missing = [
                                source_column
                                for source_column in RESULT_COLUMNS.values()
                                if source_column not in test
                            ]
                            if missing:
                                raise ValueError(
                                    f"Result row in {matches[0]} is missing: "
                                    f"{', '.join(missing)}"
                                )
                            row = {"dataset_category": category}
                            row.update(
                                {
                                    output_column: test[source_column]
                                    for output_column, source_column in RESULT_COLUMNS.items()
                                }
                            )
                            writer.writerow(row)
                files_written += 1

    return files_written


if __name__ == "__main__":
    count = export_results()
    print(f"Exported {count} CSV files to {OUTPUT_DIRECTORY}")
