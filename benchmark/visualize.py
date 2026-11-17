#!/usr/bin/env python3
"""Create benchmark comparison charts from ``run_benchmark.py`` results."""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from contextlib import suppress
from pathlib import Path
from typing import Any, Iterable, Sequence

import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.utils import get_column_letter


DEFAULT_RESULTS = Path("benchmark") / "results.json"
DEFAULT_OUTPUT_DIRECTORY = Path("benchmark") / "plots"


def load_cases(results_file: Path) -> list[dict[str, Any]]:
    """Load flat case records from current or legacy benchmark results."""
    data = json.loads(results_file.read_text(encoding="utf-8"))
    schema_version = data.get("schema_version")
    if schema_version not in (1, 2, 3, 4):
        raise ValueError("Unsupported benchmark schema; run run_benchmark.py first")
    cases = data.get("tests")
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"No benchmark cases found in {results_file}")
    if schema_version == 4:
        return [case for case in cases if isinstance(case, dict)]
    if schema_version == 3:
        return [
            {
                **case,
                "dispatch": case["dispatch_algorithm"],
                "improve": case["improve_algorithm"],
            }
            for case in cases
            if isinstance(case, dict)
        ]
    if schema_version == 2:
        return [
            {
                **case,
                "dispatch": (
                    case["dispatch"] if "dispatch" in case else case["algorithm"]
                ),
                "improve": (
                    case["improve"] if "improve" in case else case["heuristic"]
                ),
            }
            for case in cases
            if isinstance(case, dict)
        ]

    # Schema 1 stored the solver configuration once at the top level.
    legacy_configuration = {
        "algorithm": data.get("algorithm"),
        "heuristic": data.get("heuristic"),
        "max_iterations": data.get("max_iterations"),
        "neighborhood": data.get("neighborhood"),
    }
    if any(value is None for value in legacy_configuration.values()):
        raise ValueError(f"Incomplete schema 1 benchmark configuration in {results_file}")

    return [
        {
            **case,
            "dispatch": case.get("algorithm", legacy_configuration["algorithm"]),
            "improve": case.get("heuristic", legacy_configuration["heuristic"]),
        }
        for case in cases
        if isinstance(case, dict)
    ]


def average_values(
    cases: Iterable[dict[str, Any]],
    x_key: str,
    series_key: str,
    value_key: str,
    makespan_weight: float,
    tardiness_weight: float,
) -> dict[str, dict[str, float]]:
    totals: defaultdict[tuple[str, str], list[float]] = defaultdict(list)
    reference_cases = {
        (str(case["test_set"]), str(case["test_name"]), str(case["neighborhood"])): case
        for case in cases
        if case["dispatch"] == "rand" and case["improve"] == "none"
    }
    for case in cases:
        if value_key == "score":
            value = (
                makespan_weight * float(case["makespan"])
                + tardiness_weight * float(case["tardiness"])
            )
        elif value_key in {"relative_score", "relative_makespan", "relative_tardiness"}:
            reference_key = (
                str(case["test_set"]),
                str(case["test_name"]),
                str(case["neighborhood"]),
            )
            reference_case = reference_cases.get(reference_key)
            if reference_case is None:
                # Schema 3 has no meaningless neighborhood variants for
                # ``none``; use that single baseline for all neighborhoods.
                reference_case = reference_cases.get(
                    (reference_key[0], reference_key[1], "None")
                )
            if reference_case is None:
                continue
            if value_key == "relative_score":
                value = (
                    makespan_weight * float(case["makespan"])
                    + tardiness_weight * float(case["tardiness"])
                )
                reference_value = (
                    makespan_weight * float(reference_case["makespan"])
                    + tardiness_weight * float(reference_case["tardiness"])
                )
            else:
                metric = value_key.removeprefix("relative_")
                value = float(case[metric])
                reference_value = float(reference_case[metric])
            if reference_value == 0:
                if value == 0:
                    value = 0.0
                else:
                    continue
            else:
                value = (reference_value - value) / reference_value * 100
        else:
            value = float(case[value_key])
        totals[(str(case[x_key]), str(case[series_key]))].append(value)

    averages: defaultdict[str, dict[str, float]] = defaultdict(dict)
    for (x_value, series_value), values in totals.items():
        averages[x_value][series_value] = sum(values) / len(values)
    return dict(averages)


def total_values(
    cases: Iterable[dict[str, Any]],
    x_key: str,
    series_key: str,
    value_key: str,
) -> dict[str, dict[str, float]]:
    totals: defaultdict[tuple[str, str], float] = defaultdict(float)
    for case in cases:
        key = (str(case[x_key]), str(case[series_key]))
        totals[key] += float(case[value_key])

    values_by_category: defaultdict[str, dict[str, float]] = defaultdict(dict)
    for (x_value, series_value), value in totals.items():
        values_by_category[x_value][series_value] = value
    return dict(values_by_category)


def plot_comparison(
    cases: list[dict[str, Any]],
    test_set: str,
    comparison_name: str,
    x_key: str,
    series_key: str,
    value_key: str,
    output_file: Path,
    makespan_weight: float,
    tardiness_weight: float,
) -> None:
    test_cases = [case for case in cases if case["test_set"] == test_set]
    averages = (
        total_values(test_cases, x_key, series_key, value_key)
        if value_key == "computing_time_seconds"
        else average_values(
            test_cases,
            x_key,
            series_key,
            value_key,
            makespan_weight,
            tardiness_weight,
        )
    )
    if not averages:
        return
    initial_tardiness_averages = (
        average_values(
            test_cases,
            x_key,
            series_key,
            "initial_tardiness",
            makespan_weight,
            tardiness_weight,
        )
        if value_key == "relative_tardiness"
        else {}
    )

    x_values = sorted(averages)
    series_values = sorted({series for values in averages.values() for series in values})
    if not series_values:
        return
    width = 0.8 / max(len(series_values), 1)
    positions = list(range(len(x_values)))

    horizontal = value_key.startswith("relative_")
    figure, axis = plt.subplots(figsize=(11, 6) if not horizontal else (11, 8))
    metric_labels = {
        "score": "score",
        "relative_score": "improvement",
        "makespan": "makespan",
        "tardiness": "tardiness",
        "relative_makespan": "improvement in makespan",
        "relative_tardiness": "improvement in tardiness",
        "initial_makespan": "initial makespan",
        "initial_tardiness": "initial tardiness",
        "computing_time_seconds": "total processing time",
    }
    metric_label = metric_labels[value_key]
    for series_index, series_value in enumerate(series_values):
        values = [averages[x_value].get(series_value, float("nan")) for x_value in x_values]
        offsets = [
            position - 0.4 + width / 2 + series_index * width
            for position in positions
        ]
        if horizontal:
            bars = axis.barh(offsets, values, height=width, label=series_value)
        else:
            bars = axis.bar(offsets, values, width=width, label=series_value)
        if value_key.startswith("relative_"):
            labels = []
            for x_value, value in zip(x_values, values):
                if math.isnan(value):
                    labels.append("")
                    continue
                initial_tardiness = initial_tardiness_averages.get(
                    x_value, {}
                ).get(series_value)
                labels.append(
                    "TWT=0"
                    if (
                        value_key == "relative_tardiness"
                        and initial_tardiness == 0
                    )
                    else f"{value:+.1f}%"
                )
            axis.bar_label(bars, labels=labels, padding=2, fontsize=7)

    if horizontal:
        axis.set_xlabel(metric_label)
        axis.set_ylabel(comparison_name)
        axis.set_yticks(positions, x_values)
        axis.axvline(0, color="black", linewidth=0.8)
        finite_values = [
            value
            for values in averages.values()
            for value in values.values()
            if math.isfinite(value)
        ]
        maximum_deviation = max((abs(value) for value in finite_values), default=1.0)
        axis.set_xlim(-maximum_deviation * 1.15, maximum_deviation * 1.15)
    else:
        axis.set_xlabel(comparison_name)
        axis.set_ylabel(metric_label)
        axis.set_xticks(positions, x_values)
    axis.legend(
        title=series_key,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        borderaxespad=0,
        ncol=min(len(series_values), 4),
    )
    axis.grid(axis="y", alpha=0.25)
    axis.margins(y=0.15)
    figure.tight_layout(rect=(0, 0.08, 1, 1))
    output_file.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_file, dpi=160)
    plt.close(figure)


def _case_rows(cases: Iterable[dict[str, Any]]) -> list[list[Any]]:
    columns = (
        "test_set",
        "test_name",
        "dispatch",
        "improve",
        "neighborhood",
        "initial_makespan",
        "initial_tardiness",
        "makespan",
        "tardiness",
        "computing_time_seconds",
    )
    return [[case.get(column) for column in columns] for case in cases]


def _chart_data_rows(
    cases: list[dict[str, Any]],
    makespan_weight: float,
    tardiness_weight: float,
) -> list[list[Any]]:
    rows: list[list[Any]] = []
    comparisons = (
        ("neighborhood", "neighborhood", "dispatch"),
        ("dispatch", "dispatch", "neighborhood"),
        ("improve", "improve", "dispatch"),
    )
    metric_keys = (
        "score",
        "relative_score",
        "relative_makespan",
        "relative_tardiness",
        "initial_makespan",
        "initial_tardiness",
        "makespan",
        "tardiness",
        "computing_time_seconds",
    )
    for comparison_name, x_key, series_key in comparisons:
        for test_set in sorted({str(case["test_set"]) for case in cases}):
            test_cases = [case for case in cases if case["test_set"] == test_set]
            averages_by_metric = {
                metric: (
                    total_values(test_cases, x_key, series_key, metric)
                    if metric == "computing_time_seconds"
                    else average_values(
                        test_cases,
                        x_key,
                        series_key,
                        metric,
                        makespan_weight,
                        tardiness_weight,
                    )
                )
                for metric in metric_keys
            }
            for metric, averages in averages_by_metric.items():
                for x_value in sorted(averages):
                    for series_value, value in sorted(averages[x_value].items()):
                        rows.append(
                            [
                                test_set,
                                comparison_name,
                                x_key,
                                x_value,
                                series_key,
                                series_value,
                                metric,
                                value,
                            ]
                        )
    return rows


def _write_sheet(
    workbook: Workbook,
    title: str,
    headers: tuple[str, ...],
    rows: Iterable[list[Any]],
) -> None:
    worksheet = workbook.create_sheet(title)
    worksheet.append(list(headers))
    for row in rows:
        worksheet.append(row)
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions
    for column_index, header in enumerate(headers, start=1):
        column = next(
            worksheet.iter_cols(
                min_col=column_index,
                max_col=column_index,
                values_only=True,
            ),
            (),
        )
        values = (str(value) for value in column if value is not None)
        width = max((len(value) for value in values), default=len(header))
        worksheet.column_dimensions[get_column_letter(column_index)].width = min(
            max(width + 2, len(header) + 2),
            40,
        )


def write_spreadsheet(
    cases: list[dict[str, Any]],
    output_file: Path,
    makespan_weight: float,
    tardiness_weight: float,
) -> None:
    workbook = Workbook()
    default_sheet = workbook.active
    workbook.remove(default_sheet) # type: ignore
    _write_sheet(
        workbook,
        "benchmark_cases",
        (
            "test_set",
            "test_name",
            "dispatch",
            "improve",
            "neighborhood",
            "initial_makespan",
            "initial_tardiness",
            "makespan",
            "tardiness",
            "computing_time_seconds",
        ),
        _case_rows(cases),
    )
    _write_sheet(
        workbook,
        "chart_data",
        (
            "test_set",
            "comparison",
            "x_key",
            "x_value",
            "series_key",
            "series_value",
            "metric",
            "value",
        ),
        _chart_data_rows(cases, makespan_weight, tardiness_weight),
    )
    output_file.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_file)


def create_charts(
    cases: list[dict[str, Any]],
    output_directory: Path,
    makespan_weight: float,
    tardiness_weight: float,
) -> None:
    for obsolete_comparison in ("algorithm", "heuristic"):
        obsolete_directory = output_directory / obsolete_comparison
        if obsolete_directory.is_dir():
            for obsolete_chart in obsolete_directory.glob("*.png"):
                obsolete_chart.unlink()
            with suppress(OSError):
                obsolete_directory.rmdir()

    test_sets = sorted({str(case["test_set"]) for case in cases})
    comparisons = (
        ("neighborhood", "neighborhood", "dispatch"),
        ("dispatch", "dispatch", "neighborhood"),
        ("improve", "improve", "dispatch"),
    )
    for comparison_name, x_key, series_key in comparisons:
        for test_set in test_sets:
            for value_key in (
                # "score",
                # "relative_score",
                "relative_makespan",
                "relative_tardiness",
                # "initial_makespan",
                # "initial_tardiness",
                # "makespan",
                # "tardiness",
                "computing_time_seconds",
            ):
                plot_comparison(
                    cases,
                    test_set,
                    comparison_name,
                    x_key,
                    series_key,
                    value_key,
                    output_directory / comparison_name / f"{test_set}_{value_key}.png",
                    makespan_weight,
                    tardiness_weight,
                )


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot ffs-solver benchmark comparisons.")
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIRECTORY)
    parser.add_argument("--makespan-weight", type=float, default=1.0)
    parser.add_argument("--tardiness-weight", type=float, default=1.0)
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    options = parse_arguments(arguments)
    if options.makespan_weight == 0 and options.tardiness_weight == 0:
        raise ValueError("At least one score weight must be non-zero")
    cases = load_cases(options.results)
    create_charts(
        cases,
        options.output_dir,
        options.makespan_weight,
        options.tardiness_weight,
    )
    write_spreadsheet(
        cases,
        options.output_dir / "visualization_data.xlsx",
        options.makespan_weight,
        options.tardiness_weight,
    )
    print(
        f"Charts written to {options.output_dir}; "
        f"spreadsheet written to {options.output_dir / 'visualization_data.xlsx'}"
    )


if __name__ == "__main__":
    main()
