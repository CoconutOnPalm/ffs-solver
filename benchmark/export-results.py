#!/usr/bin/env python3
"""Export benchmark result JSON files as spreadsheet-friendly CSV files."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


RESULTS_DIRECTORY = Path(__file__).parent / "results"
OUTPUT_DIRECTORY = RESULTS_DIRECTORY / "csv"
DATASETS = ("R0", "TI", "TP")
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
COMBINED_CSV_COLUMNS = ("dataset", "target", "test_type", *CSV_COLUMNS)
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


def write_dataset_results(
    writer: csv.DictWriter,
    dataset_directory: Path,
    dataset_name: str,
    target: str,
    test_kind: str,
    decimal_separator: str,
    correct_bpss: bool,
    as_one: bool,
) -> None:
    source_files = sorted(dataset_directory.rglob("*.json"))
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

    bpss_occurrences: dict[tuple[Any, ...], int] = {}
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
                    output_column: (
                        str(test[source_column]).replace(".", decimal_separator)
                        if isinstance(test[source_column], float)
                        else test[source_column]
                    )
                    for output_column, source_column in RESULT_COLUMNS.items()
                }
            )
            if correct_bpss and test["dispatch"] == "bpss":
                bpss_key = (
                    category,
                    test["test_set"],
                    test["test_name"],
                    test["improve"],
                    test["neighborhood"],
                )
                occurrence = bpss_occurrences.get(bpss_key, 0)
                if occurrence >= 2:
                    raise ValueError(
                        f"Found more than two bpss results for "
                        f"{bpss_key} in {matches[0]}"
                    )
                bpss_occurrences[bpss_key] = occurrence + 1
                if occurrence == 1:
                    row["dispatching"] = "optimized-bpss"
            if as_one:
                row.update(
                    {
                        "dataset": dataset_name,
                        "target": target,
                        "test_type": test_kind.removesuffix("-test"),
                    }
                )
            writer.writerow(row)


def export_results(
    decimal_separator: str = ".",
    correct_bpss: bool = False,
    as_one: bool = False,
) -> int:
    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    test_kinds = ("dispatch-test", "improve-test")
    targets = ("Cmax", "TWT")

    if as_one:
        output_path = OUTPUT_DIRECTORY / "all-results.csv"
        with output_path.open("w", encoding="utf-8", newline="") as output_file:
            writer = csv.DictWriter(
                output_file, fieldnames=COMBINED_CSV_COLUMNS
            )
            writer.writeheader()
            for test_kind in test_kinds:
                for target in targets:
                    for dataset_name in DATASETS:
                        dataset_directory = (
                            RESULTS_DIRECTORY
                            / test_kind
                            / f"target-{target}"
                            / "datasets"
                            / dataset_name
                        )
                        write_dataset_results(
                            writer,
                            dataset_directory,
                            dataset_name,
                            target,
                            test_kind,
                            decimal_separator,
                            correct_bpss,
                            as_one=True,
                        )
        return 1

    files_written = 0
    for test_kind in test_kinds:
        for target in targets:
            for dataset_name in DATASETS:
                dataset_directory = (
                    RESULTS_DIRECTORY
                    / test_kind
                    / f"target-{target}"
                    / "datasets"
                    / dataset_name
                )
                output_path = (
                    OUTPUT_DIRECTORY
                    / f"{dataset_name}-{target}-"
                    f"{'dispatch' if test_kind == 'dispatch-test' else 'improve'}.csv"
                )
                with output_path.open("w", encoding="utf-8", newline="") as output_file:
                    writer = csv.DictWriter(output_file, fieldnames=CSV_COLUMNS)
                    writer.writeheader()
                    write_dataset_results(
                        writer,
                        dataset_directory,
                        dataset_name,
                        target,
                        test_kind,
                        decimal_separator,
                        correct_bpss,
                        as_one=False,
                    )
                files_written += 1

    return files_written


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decimal-separator",
        choices=(".", ","),
        default=".",
        help="decimal separator for floating-point values (default: '.')",
    )
    parser.add_argument(
        "--correct-bpss",
        action="store_true",
        help="rename the second bpss result for each test/configuration to optimized-bpss",
    )
    parser.add_argument(
        "--as-one",
        action="store_true",
        help="combine all results into one CSV with dataset and target columns",
    )
    arguments = parser.parse_args()
    count = export_results(
        arguments.decimal_separator, arguments.correct_bpss, arguments.as_one
    )
    description = "CSV file" if arguments.as_one else "CSV files"
    print(f"Exported {count} {description} to {OUTPUT_DIRECTORY}")
