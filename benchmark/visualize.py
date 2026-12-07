#!/usr/bin/env python3
"""Plot median benchmark changes from the combined results CSV."""

from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Iterator, Sequence

import matplotlib.pyplot as plt


SCRIPT_DIRECTORY = Path(__file__).parent
DEFAULT_RESULTS_FILE = SCRIPT_DIRECTORY / "results" / "csv" / "all-results.csv"
DEFAULT_OUTPUT_DIRECTORY = SCRIPT_DIRECTORY / "plots2"
DATASETS = ("R0", "TI", "TP")
TARGETS = ("Cmax", "TWT")
TREE_LEVEL_SPACING = 0.2
TREE_LABEL_OFFSET = 0.04
REQUIRED_COLUMNS = {
    "dataset",
    "target",
    "test_type",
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
}


@dataclass(frozen=True)
class Result:
    dataset: str
    target: str
    test_type: str
    dataset_category: str
    test_set: str
    test_name: str
    dispatching: str
    improvement: str
    neighborhood: str
    initial_makespan: float
    initial_tardiness: float
    makespan: float
    tardiness: float
    computing_time_seconds: float

    @property
    def instance_key(self) -> tuple[str, str, str, str, str]:
        return (
            self.dataset,
            self.target,
            self.dataset_category,
            self.test_set,
            self.test_name,
        )

    @property
    def strategy(self) -> str:
        if self.improvement in {"", "none", "default"}:
            return self.dispatching
        return f"{self.dispatching} / {self.improvement}"

    @property
    def target_fields(self) -> tuple[str, str]:
        if self.target == "Cmax":
            return "initial_makespan", "makespan"
        return "initial_tardiness", "tardiness"

    @property
    def final_target(self) -> float:
        return getattr(self, self.target_fields[1])


@dataclass(frozen=True)
class MedianChanges:
    initial: float | None
    final: float | None
    initial_optimal: bool = False
    final_optimal: bool = False


@dataclass(frozen=True)
class ChartData:
    dataset_changes: dict[tuple[str, str], dict[str, dict[str, MedianChanges]]]
    neighborhood_changes: dict[tuple[str, str], float]
    processing_times: dict[str, dict[str, float]]
    tp_mixed_twt_makespan: dict[str, MedianChanges]


@dataclass
class ChangeSamples:
    initial_changes: list[float]
    final_changes: list[float]
    initial_targets: list[float]
    final_targets: list[float]


def _number(value: str | None, column: str, row_number: int) -> float:
    if value is None or not value.strip():
        raise ValueError(f"Missing {column} value on CSV row {row_number}")
    try:
        parsed = float(value.replace(",", "."))
    except ValueError as error:
        raise ValueError(
            f"Invalid {column} value {value!r} on CSV row {row_number}"
        ) from error
    if not math.isfinite(parsed):
        raise ValueError(f"Non-finite {column} value on CSV row {row_number}")
    return parsed


def iter_results(results_file: Path) -> Iterator[Result]:
    """Stream rows from one combined CSV file."""
    with results_file.open(encoding="utf-8", newline="") as input_file:
        reader = csv.DictReader(input_file)
        if reader.fieldnames is None:
            raise ValueError(f"No CSV header found in {results_file}")
        missing_columns = REQUIRED_COLUMNS.difference(reader.fieldnames)
        if missing_columns:
            raise ValueError(
                f"{results_file} is missing columns: "
                f"{', '.join(sorted(missing_columns))}"
            )

        row_count = 0
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"Malformed CSV row {row_number} in {results_file}")
            row_count += 1
            dataset = (row.get("dataset") or "").strip()
            target = (row.get("target") or "").strip()
            test_type = (row.get("test_type") or "").strip()
            category = (row.get("dataset_category") or "").strip()
            if dataset not in DATASETS or target not in TARGETS:
                raise ValueError(
                    f"Unexpected dataset/target on CSV row {row_number}: "
                    f"{dataset!r}/{target!r}"
                )
            if test_type not in {"dispatch", "improve"}:
                raise ValueError(
                    f"Unexpected test_type on CSV row {row_number}: {test_type!r}"
                )
            if not category:
                raise ValueError(f"Missing dataset_category on CSV row {row_number}")

            yield Result(
                dataset=dataset,
                target=target,
                test_type=test_type,
                dataset_category=category,
                test_set=(row.get("test_set") or "").strip(),
                test_name=(row.get("test_name") or "").strip(),
                dispatching=(row.get("dispatching") or "").strip(),
                improvement=(row.get("improvement") or "").strip(),
                neighborhood=(row.get("neighborhood") or "").strip() or "none",
                initial_makespan=_number(
                    row.get("initial_makespan"), "initial_makespan", row_number
                ),
                initial_tardiness=_number(
                    row.get("initial_tardiness"), "initial_tardiness", row_number
                ),
                makespan=_number(row.get("makespan"), "makespan", row_number),
                tardiness=_number(row.get("tardiness"), "tardiness", row_number),
                computing_time_seconds=_number(
                    row.get("computing_time_seconds"),
                    "computing_time_seconds",
                    row_number,
                ),
            )
        if row_count == 0:
            raise ValueError(f"No benchmark rows found in {results_file}")


def _relative_improvement(baseline: float, value: float) -> float | None:
    if baseline == 0:
        return 0.0 if value == 0 else None
    return (baseline - value) / baseline * 100


def summarize_results(
    results_file: Path,
) -> ChartData:
    """Pair rows with baselines, select neighborhoods, and aggregate medians."""
    baselines: dict[
        tuple[str, str, str, str, str], tuple[float, float, float, float]
    ] = {}
    for result in iter_results(results_file):
        if (
            result.test_type == "dispatch"
            and result.dispatching == "rand"
            and result.improvement in {"none", "default"}
        ):
            if result.instance_key in baselines:
                raise ValueError(
                    f"Multiple random baselines found for {result.instance_key}"
                )
            baselines[result.instance_key] = (
                getattr(result, result.target_fields[0]),
                getattr(result, result.target_fields[1]),
                result.initial_makespan,
                result.makespan,
            )

    values: defaultdict[tuple[str, str, str, str], ChangeSamples] = defaultdict(
        lambda: ChangeSamples([], [], [], [])
    )
    neighborhood_values: defaultdict[tuple[str, str], list[float]] = defaultdict(list)
    processing_time_values: defaultdict[tuple[str, str], list[float]] = defaultdict(list)
    tp_mixed_twt_makespan_values: defaultdict[str, ChangeSamples] = defaultdict(
        lambda: ChangeSamples([], [], [], [])
    )
    best_neighborhoods: dict[
        tuple[str, str, str, str, str, str, str], Result
    ] = {}

    for result in iter_results(results_file):
        if result.test_type == "dispatch":
            if result.improvement not in {"none", "default"}:
                continue
            baseline_values = baselines.get(result.instance_key)
            if baseline_values is None:
                raise ValueError(
                    f"No matching random baseline for {result.instance_key}"
                )
            initial = _relative_improvement(
                baseline_values[0], getattr(result, result.target_fields[0])
            )
            final = _relative_improvement(
                baseline_values[1], getattr(result, result.target_fields[1])
            )
            samples = values[
                (result.dataset, result.target, result.dataset_category, result.strategy)
            ]
            if initial is not None:
                samples.initial_changes.append(initial)
            if final is not None:
                samples.final_changes.append(final)
            samples.initial_targets.append(getattr(result, result.target_fields[0]))
            samples.final_targets.append(getattr(result, result.target_fields[1]))
            if (
                result.dataset == "TP"
                and result.target == "TWT"
                and result.dataset_category == "mixed"
            ):
                initial_change = _relative_improvement(
                    baseline_values[2], result.initial_makespan
                )
                final_change = _relative_improvement(
                    baseline_values[3], result.makespan
                )
                makespan_samples = tp_mixed_twt_makespan_values[result.strategy]
                if initial_change is not None:
                    makespan_samples.initial_changes.append(initial_change)
                if final_change is not None:
                    makespan_samples.final_changes.append(final_change)
                makespan_samples.initial_targets.append(result.initial_makespan)
                makespan_samples.final_targets.append(result.makespan)
            processing_time_values[("dispatching", result.dispatching)].append(
                result.computing_time_seconds
            )
            continue

        if result.improvement in {"none", "default"}:
            continue
        baseline_values = baselines.get(result.instance_key)
        if baseline_values is None:
            raise ValueError(f"No matching random baseline for {result.instance_key}")

        neighborhood_change = _relative_improvement(
            baseline_values[1], result.final_target
        )
        if (
            neighborhood_change is not None
            and result.neighborhood not in {"", "none", "default"}
        ):
            neighborhood_values[
                (result.improvement, result.neighborhood)
            ].append(neighborhood_change)
        processing_time_values[("improvement", result.improvement)].append(
            result.computing_time_seconds
        )
        if result.neighborhood not in {"", "none", "default"}:
            processing_time_values[("neighborhood", result.neighborhood)].append(
                result.computing_time_seconds
            )

        best_key = (
            result.dataset,
            result.target,
            result.dataset_category,
            result.test_set,
            result.test_name,
            result.dispatching,
            result.improvement,
        )
        current_best = best_neighborhoods.get(best_key)
        if (
            current_best is None
            or result.final_target < current_best.final_target
            or (
                result.final_target == current_best.final_target
                and result.neighborhood < current_best.neighborhood
            )
        ):
            best_neighborhoods[best_key] = result

    for result in best_neighborhoods.values():
        baseline_values = baselines[result.instance_key]
        initial = _relative_improvement(
            baseline_values[0], getattr(result, result.target_fields[0])
        )
        final = _relative_improvement(
            baseline_values[1], getattr(result, result.target_fields[1])
        )
        samples = values[
            (result.dataset, result.target, result.dataset_category, result.strategy)
        ]
        if initial is not None:
            samples.initial_changes.append(initial)
        if final is not None:
            samples.final_changes.append(final)
        samples.initial_targets.append(getattr(result, result.target_fields[0]))
        samples.final_targets.append(getattr(result, result.target_fields[1]))
        if (
            result.dataset == "TP"
            and result.target == "TWT"
            and result.dataset_category == "mixed"
        ):
            initial_change = _relative_improvement(
                baseline_values[2], result.initial_makespan
            )
            final_change = _relative_improvement(
                baseline_values[3], result.makespan
            )
            makespan_samples = tp_mixed_twt_makespan_values[result.strategy]
            if initial_change is not None:
                makespan_samples.initial_changes.append(initial_change)
            if final_change is not None:
                makespan_samples.final_changes.append(final_change)
            makespan_samples.initial_targets.append(result.initial_makespan)
            makespan_samples.final_targets.append(result.makespan)

    summaries: defaultdict[
        tuple[str, str], defaultdict[str, dict[str, MedianChanges]]
    ] = defaultdict(lambda: defaultdict(dict))
    for (
        dataset,
        target,
        category,
        strategy,
    ), samples in values.items():
        summaries[(dataset, target)][category][strategy] = MedianChanges(
            median(samples.initial_changes) if samples.initial_changes else None,
            median(samples.final_changes) if samples.final_changes else None,
            bool(samples.initial_targets) and median(samples.initial_targets) == 0,
            bool(samples.final_targets) and median(samples.final_targets) == 0,
        )

    completed: dict[tuple[str, str], dict[str, dict[str, MedianChanges]]] = {}
    for dataset in DATASETS:
        for target in TARGETS:
            grouped_values = summaries.get((dataset, target))
            if not grouped_values:
                raise ValueError(f"No plot data found for {dataset}-{target}")
            completed[(dataset, target)] = dict(grouped_values)

    neighborhood_medians = {
        neighborhood: median(changes)
        for neighborhood, changes in neighborhood_values.items()
    }
    if not neighborhood_medians:
        raise ValueError("No neighborhood comparison data found")

    processing_time_medians: defaultdict[str, dict[str, float]] = defaultdict(dict)
    for (kind, name), times in processing_time_values.items():
        processing_time_medians[kind][name] = median(times)
    for kind in ("dispatching", "improvement", "neighborhood"):
        if not processing_time_medians.get(kind):
            raise ValueError(f"No processing-time data found for {kind}")

    tp_mixed_twt_makespan = {
        strategy: MedianChanges(
            median(samples.initial_changes) if samples.initial_changes else None,
            median(samples.final_changes) if samples.final_changes else None,
            bool(samples.initial_targets) and median(samples.initial_targets) == 0,
            bool(samples.final_targets) and median(samples.final_targets) == 0,
        )
        for strategy, samples in tp_mixed_twt_makespan_values.items()
    }
    if not tp_mixed_twt_makespan:
        raise ValueError("No makespan data found for TP mixed TWT-target schedules")

    return ChartData(
        dataset_changes=completed,
        neighborhood_changes=neighborhood_medians,
        processing_times=dict(processing_time_medians),
        tp_mixed_twt_makespan=tp_mixed_twt_makespan,
    )


def _bar_label(value: float) -> str:
    return f"{value:+.1f}%"


def _save_figure(
    figure: plt.Figure, # pyright: ignore[reportPrivateImportUsage]
    output_file: Path,
    output_format: str,
    dpi: int,
) -> None:
    output_path = output_file.with_suffix(f".{output_format}")
    figure.savefig(output_path, format=output_format, dpi=dpi)


def _draw_bracket(
    axis: plt.Axes, # pyright: ignore[reportPrivateImportUsage]
    x: float,
    label_x: float,
    start: float,
    end: float,
    label: str,
    font_size: float,
) -> None:
    top = start - 0.42
    bottom = end + 0.42
    transform = axis.get_yaxis_transform()
    axis.plot(
        [x, x],
        [top, bottom],
        color="black",
        linewidth=0.8,
        transform=transform,
        clip_on=False,
    )
    axis.plot(
        [x, x + 0.025],
        [top, top],
        color="black",
        linewidth=0.8,
        transform=transform,
        clip_on=False,
    )
    axis.plot(
        [x, x + 0.025],
        [bottom, bottom],
        color="black",
        linewidth=0.8,
        transform=transform,
        clip_on=False,
    )
    axis.text(
        label_x,
        (top + bottom) / 2,
        label,
        rotation=90,
        ha="center",
        va="center",
        fontsize=font_size,
        transform=transform,
        clip_on=False,
    )


def draw_panel(
    axis: plt.Axes, # pyright: ignore[reportPrivateImportUsage]
    title: str,
    grouped_values: dict[str, dict[str, MedianChanges]],
    *,
    font_size: float = 8,
    show_legend: bool = True,
    tree: bool = True,
    optimal_label: str = "target = 0",
) -> int:
    categories = sorted(grouped_values)
    row_positions: list[float] = []
    row_labels: list[str] = []
    initial_positions: list[float] = []
    initial_values: list[float] = []
    initial_optimal: list[bool] = []
    final_positions: list[float] = []
    final_values: list[float] = []
    final_optimal: list[bool] = []
    category_separators: list[float] = []
    category_brackets: list[tuple[float, float, str]] = []
    dispatch_brackets: list[tuple[float, float, str]] = []
    position = 0.0
    strategy_count = 0
    category_gap = 0.1

    for category_index, category in enumerate(categories):
        if not tree:
            changes = grouped_values[category][next(iter(grouped_values[category]))]
            row_positions.append(position)
            row_labels.append(category)
            if changes.initial is not None:
                initial_positions.append(position - 0.19)
                initial_values.append(changes.initial)
                initial_optimal.append(changes.initial_optimal)
            if changes.final is not None:
                final_positions.append(position + 0.19)
                final_values.append(changes.final)
                final_optimal.append(changes.final_optimal)
            strategy_count += 1
            position += 1
            continue

        category_start = position
        by_dispatching: defaultdict[str, list[tuple[str, MedianChanges]]] = (
            defaultdict(list)
        )
        for strategy, changes in grouped_values[category].items():
            if strategy == "all configurations":
                by_dispatching[""].append((strategy, changes))
            elif " / " in strategy:
                dispatching, improvement = strategy.split(" / ", maxsplit=1)
                by_dispatching[dispatching].append((improvement, changes))
            else:
                by_dispatching[strategy].append(("none", changes))

        for dispatching in sorted(by_dispatching):
            dispatch_start = position
            for leaf, changes in sorted(by_dispatching[dispatching]):
                has_improvement = leaf not in {"none", "default"}
                row_positions.append(position)
                row_labels.append(leaf)
                if changes.initial is not None:
                    initial_positions.append(position - 0.19)
                    initial_values.append(changes.initial)
                    initial_optimal.append(changes.initial_optimal)
                if has_improvement and changes.final is not None:
                    final_positions.append(position + 0.19)
                    final_values.append(changes.final)
                    final_optimal.append(changes.final_optimal)
                strategy_count += 1
                position += 1
            dispatch_end = position - 1
            if dispatching:
                dispatch_brackets.append((dispatch_start, dispatch_end, dispatching))
        category_end = position - 1
        category_brackets.append((category_start, category_end, category))
        if category_index < len(categories) - 1:
            category_separators.append(position + (category_gap - 1) / 2)
        position += category_gap

    finite_values = initial_values + final_values
    axis_extent = max(
        max((abs(value) for value in finite_values), default=0) * 1.2, 1
    )
    initial_widths = [
        axis_extent if optimal else value
        for value, optimal in zip(initial_values, initial_optimal)
    ]
    final_widths = [
        axis_extent if optimal else value
        for value, optimal in zip(final_values, final_optimal)
    ]
    initial_bars = axis.barh(
        initial_positions,
        initial_widths,
        height=0.34,
        color="#4c78a8",
        label="Initial target",
    )
    final_bars = axis.barh(
        final_positions,
        final_widths,
        height=0.34,
        color="#f58518",
        label="Final target",
    )
    if initial_values:
        axis.bar_label(
            initial_bars,
            labels=[
                "" if optimal else _bar_label(value)
                for value, optimal in zip(initial_values, initial_optimal)
            ],
            padding=2,
            fontsize=max(font_size - 1, 5),
        )
    if final_values:
        axis.bar_label(
            final_bars,
            labels=[
                "" if optimal else _bar_label(value)
                for value, optimal in zip(final_values, final_optimal)
            ],
            padding=2,
            fontsize=max(font_size - 1, 5),
        )

    axis.set_yticks(row_positions, row_labels, fontsize=font_size)
    axis.invert_yaxis()
    if row_positions:
        axis.set_ylim(max(row_positions) + 0.55, min(row_positions) - 0.55)
    for row_index, row_position in enumerate(row_positions):
        if row_index % 2 == 0:
            axis.axhspan(
                row_position - 0.5,
                row_position + 0.5,
                facecolor="#f4f6f8",
                edgecolor="none",
                zorder=0,
            )
    axis.axvline(0, color="black", linewidth=0.8)
    axis.grid(axis="x", alpha=0.25)
    axis.set_axisbelow(True)
    axis.set_title(title, fontsize=font_size + 2)
    axis.set_xlabel("Improvement vs. random / none (%)", fontsize=font_size)
    axis.tick_params(axis="y", pad=2)
    for separator in category_separators:
        axis.axhline(separator, color="gray", linewidth=0.6, alpha=0.5)
    if tree:
        for start, end, dispatching in dispatch_brackets:
            _draw_bracket(
                axis,
                -TREE_LEVEL_SPACING,
                -TREE_LEVEL_SPACING - TREE_LABEL_OFFSET,
                start,
                end,
                dispatching,
                font_size,
            )
        for start, end, category in category_brackets:
            _draw_bracket(
                axis,
                -2 * TREE_LEVEL_SPACING,
                -2 * TREE_LEVEL_SPACING - TREE_LABEL_OFFSET,
                start,
                end,
                category,
                font_size,
            )

    for bars_positions, optimal_flags in (
        (initial_positions, initial_optimal),
        (final_positions, final_optimal),
    ):
        for bar_position, optimal in zip(bars_positions, optimal_flags):
            if optimal:
                axis.text(
                    axis_extent / 2,
                    bar_position,
                    optimal_label,
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=max(font_size - 1, 5),
                    fontweight="bold",
                )

    axis.set_xlim(-axis_extent, axis_extent)
    if show_legend:
        axis.legend(loc="lower right", fontsize=font_size)
    return strategy_count


def _overview_values(
    grouped_values: dict[str, dict[str, MedianChanges]],
) -> dict[str, dict[str, MedianChanges]]:
    overview = {}
    for category, strategies in grouped_values.items():
        initial_values = [
            changes.initial
            for changes in strategies.values()
            if changes.initial is not None
        ]
        final_values = [
            changes.final
            for changes in strategies.values()
            if changes.final is not None
        ]
        overview[category] = {
            "all configurations": MedianChanges(
                median(initial_values) if initial_values else None,
                median(final_values) if final_values else None,
                median(
                    [changes.initial_optimal for changes in strategies.values()]
                )
                >= 0.5,
                median([changes.final_optimal for changes in strategies.values()])
                >= 0.5,
            )
        }
    return overview


def draw_value_chart(
    output_file: Path,
    title: str,
    values: dict[str, float],
    xlabel: str,
    *,
    output_format: str,
    percentage: bool = False,
) -> None:
    labels = sorted(values)
    if not labels:
        raise ValueError(f"No data available for {title}")
    chart_values = [values[label] for label in labels]
    figure_height = max(4.5, 2.5 + len(labels) * 0.45)
    figure, axis = plt.subplots(figsize=(12, figure_height))
    bars = axis.barh(range(len(labels)), chart_values, color="#4c78a8")
    axis.set_yticks(range(len(labels)), labels)
    axis.set_xlabel(xlabel)
    axis.set_title(title)
    axis.axvline(0, color="black", linewidth=0.8)
    axis.grid(axis="x", alpha=0.25)
    axis.set_axisbelow(True)
    if percentage:
        axis.set_xlim(
            -max(max(abs(value) for value in chart_values) * 1.2, 1),
            max(max(abs(value) for value in chart_values) * 1.2, 1),
        )
        bar_labels = [_bar_label(value) for value in chart_values]
        # figure.text(
        #     0.5,
        #     0.015,
        #     "Zero-baseline comparisons with nonzero results are undefined and omitted.",
        #     ha="center",
        #     fontsize=8,
        # )
    else:
        axis.set_xlim(left=0, right=max(max(chart_values) * 1.2, 0.001))
        bar_labels = [f"{value:.3g} s" for value in chart_values]
    axis.bar_label(bars, labels=bar_labels, padding=3, fontsize=8)
    figure.tight_layout(rect=(0, 0.07, 1, 1) if percentage else None)
    _save_figure(figure, output_file, output_format, dpi=160)
    plt.close(figure)


def draw_neighborhood_chart(
    output_file: Path,
    values: dict[tuple[str, str], float],
    output_format: str,
) -> None:
    neighborhoods = sorted({neighborhood for _, neighborhood in values})
    improvements = sorted({improvement for improvement, _ in values})
    if not neighborhoods or not improvements:
        raise ValueError("No neighborhood comparison data available")

    figure_height = max(4.5, 2.5 + len(neighborhoods) * 0.45)
    figure, axis = plt.subplots(figsize=(12, figure_height))
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    group_height = 0.8 / len(improvements)
    all_values = list(values.values())
    extent = max(max(abs(value) for value in all_values) * 1.2, 1)

    for improvement_index, improvement in enumerate(improvements):
        bar_positions = []
        bar_values = []
        for row, neighborhood in enumerate(neighborhoods):
            value = values.get((improvement, neighborhood))
            if value is not None:
                bar_positions.append(
                    row - 0.4 + group_height * (improvement_index + 0.5)
                )
                bar_values.append(value)
        bars = axis.barh(
            bar_positions,
            bar_values,
            height=group_height * 0.9,
            color=colors[improvement_index % len(colors)],
            label=improvement,
        )
        axis.bar_label(
            bars,
            labels=[_bar_label(value) for value in bar_values],
            padding=2,
            fontsize=7,
        )

    axis.set_yticks(range(len(neighborhoods)), neighborhoods)
    axis.set_xlim(-extent, extent)
    axis.axvline(0, color="black", linewidth=0.8)
    axis.grid(axis="x", alpha=0.25)
    axis.set_axisbelow(True)
    axis.set_xlabel("Final median target improvement vs. random / none (%)")
    axis.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=min(len(improvements), 4),
    )
    figure.tight_layout(rect=(0, 0.14, 1, 1))
    _save_figure(figure, output_file, output_format, dpi=160)
    plt.close(figure)


def draw_tp_mixed_twt_makespan_chart(
    output_file: Path,
    values: dict[str, MedianChanges],
    output_format: str,
) -> None:
    grouped_values = {"mixed": values}
    strategy_count = len(values)
    figure_height = max(6.0, 3.0 + strategy_count * 0.22)
    figure, axis = plt.subplots(figsize=(13, figure_height))
    draw_panel(
        axis,
        "TP mixed schedules optimized for TWT: makespan improvement",
        grouped_values,
        optimal_label="optimal",
    )
    handles, _ = axis.get_legend_handles_labels()
    axis.legend(
        handles,
        ("Initial makespan improvement", "Final makespan improvement"),
        loc="lower right",
        fontsize=8,
    )
    tree_indentation = 2 * TREE_LEVEL_SPACING + TREE_LABEL_OFFSET
    left_margin = tree_indentation * 0.96 / (1 + tree_indentation) + 0.03
    figure.subplots_adjust(
        left=left_margin,
        right=0.96,
        top=0.97,
        bottom=0.04,
    )
    _save_figure(figure, output_file, output_format, dpi=120)
    plt.close(figure)


def create_charts(
    results_file: Path,
    output_directory: Path,
    output_format: str = "png",
) -> None:
    output_directory.mkdir(parents=True, exist_ok=True)
    chart_data = summarize_results(results_file)

    for (dataset, target), grouped_values in chart_data.dataset_changes.items():
        strategy_count = sum(len(strategies) for strategies in grouped_values.values())
        figure_height = max(6.0, 3.0 + strategy_count * 0.22)
        figure, axis = plt.subplots(figsize=(13, figure_height))
        draw_panel(axis, f"{dataset} - {target}", grouped_values)
        tree_indentation = 2 * TREE_LEVEL_SPACING + TREE_LABEL_OFFSET
        left_margin = tree_indentation * 0.96 / (1 + tree_indentation) + 0.03
        figure.subplots_adjust(
            left=left_margin,
            right=0.96,
            top=0.97,
            bottom=0.07,
        )
        # figure.text(
        #     0.5,
        #     0.015,
        #     "Zero-baseline comparisons with nonzero results are undefined and omitted.",
        #     ha="center",
        #     fontsize=8,
        # )
        _save_figure(
            figure,
            output_directory / f"{dataset}-{target}",
            output_format,
            dpi=120,
        )
        plt.close(figure)

    figure, axes = plt.subplots(3, 2, figsize=(16, 12), squeeze=False)
    for row_index, dataset in enumerate(DATASETS):
        for column_index, target in enumerate(TARGETS):
            axis = axes[row_index][column_index]
            draw_panel(
                axis,
                f"{dataset} - {target}",
                _overview_values(chart_data.dataset_changes[(dataset, target)]),
                font_size=7,
                show_legend=False,
                tree=False,
            )
    figure.legend(
        handles=axes[0][0].containers[:2],
        labels=("Initial target", "Final target"),
        loc="lower center",
        bbox_to_anchor=(0.5, 0.04),
        ncol=2,
    )
    figure.suptitle("Median improvement overview across configurations")
    # figure.text(
    #     0.5,
    #     0.01,
    #     "Each category shows the median of the per-configuration medians. "
    #     "Undefined zero-baseline comparisons are omitted.",
    #     ha="center",
    #     fontsize=8,
    # )
    figure.tight_layout(rect=(0, 0.08, 1, 0.96))
    _save_figure(figure, output_directory / "overview", output_format, dpi=160)
    plt.close(figure)

    draw_tp_mixed_twt_makespan_chart(
        output_directory / "TP-mixed-TWT-makespan",
        chart_data.tp_mixed_twt_makespan,
        output_format,
    )
    draw_neighborhood_chart(
        output_directory / "neighborhood-improvement",
        chart_data.neighborhood_changes,
        output_format,
    )
    for kind, title in (
        ("dispatching", "Median processing time by dispatching rule"),
        ("improvement", "Median processing time by improvement metaheuristic"),
        ("neighborhood", "Median processing time by neighborhood"),
    ):
        draw_value_chart(
            output_directory / f"processing-time-{kind}",
            title,
            chart_data.processing_times[kind],
            "Median processing time (seconds)",
            output_format=output_format,
        )


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv",
        "--results",
        dest="csv",
        type=Path,
        default=DEFAULT_RESULTS_FILE,
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIRECTORY)
    parser.add_argument(
        "--format",
        choices=("png", "pdf"),
        default="png",
        help="image format for generated charts (default: png)",
    )
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    options = parse_arguments(arguments)
    create_charts(options.csv, options.output_dir, options.format)
    print(
        f"Twelve {options.format.upper()} charts written to {options.output_dir}"
    )


if __name__ == "__main__":
    main()