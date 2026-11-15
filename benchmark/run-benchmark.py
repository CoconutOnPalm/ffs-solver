#!/usr/bin/env python3

# ngl this one is vibed
"""Run ffs-solver for a configurable matrix of dataset and solver settings."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
from time import perf_counter
from typing import Any, Sequence


DEFAULT_DATASET_DIRECTORY = Path("ffs-dataset")
DEFAULT_SOLVER = Path("build") / "ffs-solver"
DEFAULT_OUTPUT = Path("benchmark") / "results.json"

# Add dispatch rules, improvements, and neighborhoods here.
BENCHMARK_OPTIONS = {
    "dispatch": (
        ("bpss", ("bpss",)),
        ("rand", ("rand", "0")),
        ("erd", ("erd",)),
        ("edd", ("edd",)),
        ("wspt", ("wspt",)),
        ("wlpt", ("wlpt",)),
    ),
    "improve": (
        ("none", ()),
        (
            "local-search",
            (
                "{neighborhood}",
                "1000",
                "20",
                "0",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
        (
            "tabu-search",
            (
                "{neighborhood}",
                "1000",
                "20",
                "7",
                "0",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
        (
            "sim-annealing",
            (
                "{neighborhood}",
                "1000",
                "20",
                "15.0",
                "0.98",
                "0",
                "0",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
    ),
    "neighborhoods": ("N5", "adjacent", "CT", "CE3P", "ICT", "HN5"),
}
TARGET_WEIGHTS = {
    "Cmax": ("0.0", "1.0"),
    "TWT": ("1.0", "0.0"),
}


@dataclass(frozen=True)
class SolverConfiguration:
    dispatch: str
    dispatch_args: tuple[str, ...]
    improve: str
    improve_args: tuple[str, ...]
    neighborhood: str | None

    @property
    def label(self) -> str:
        return f"{self.dispatch}/{self.improve}/{self.neighborhood or 'none'}"

    def args_str(self) -> str:
        return f"ffs-solver -d {self.dispatch_args} -i {self.improve_args}"


@dataclass(frozen=True)
class BenchmarkCase:
    test_set: str
    test_name: str
    dispatch: str
    improve: str
    neighborhood: str | None
    initial_makespan: float
    initial_tardiness: float
    makespan: float
    tardiness: float
    computing_time_seconds: float


@dataclass(frozen=True)
class BenchmarkRun:
    schema_version: int
    started_at_utc: str
    solver: str
    dataset_directory: str
    target: str
    configurations: list[SolverConfiguration]
    tests: list[BenchmarkCase]


def _format_setup(
    setup: Sequence[str],
    neighborhood: str | None,
    target: str,
) -> tuple[str, ...]:
    tardiness_weight, makespan_weight = TARGET_WEIGHTS[target]
    values = {
        "neighborhood": neighborhood or "",
        "makespan_weight": makespan_weight,
        "tardiness_weight": tardiness_weight,
    }
    return tuple(argument.format(**values) for argument in setup)


def _benchmark_option_names() -> list[tuple[str, str]]:
    return [
        (category, option[0] if category != "neighborhoods" else option)
        for category, options in BENCHMARK_OPTIONS.items()
        for option in options
    ]


def build_configurations(
    target: str,
    excluded_options: set[tuple[str, str]] | None = None,
    disabled_categories: set[str] | None = None,
) -> list[SolverConfiguration]:
    if target not in TARGET_WEIGHTS:
        raise ValueError(f"Unsupported target: {target}")

    excluded_options = excluded_options or set()
    disabled_categories = disabled_categories or set()
    if "dispatch" in disabled_categories:
        dispatch_options = (("default", ()),)
    else:
        dispatch_options = tuple(
            option
            for option in BENCHMARK_OPTIONS["dispatch"]
            if ("dispatch", option[0]) not in excluded_options
        )
    if "improve" in disabled_categories:
        improve_options = (("default", ()),)
    else:
        improve_options = tuple(
            option
            for option in BENCHMARK_OPTIONS["improve"]
            if ("improve", option[0]) not in excluded_options
        )
    configurations = []
    for (algorithm, dispatch_setup), (heuristic, improve_setup) in product(
        dispatch_options, improve_options
    ):
        neighborhoods = (
            ("N5",)
            if "neighborhoods" in disabled_categories
            else (
                tuple(
                    neighborhood
                    for neighborhood in BENCHMARK_OPTIONS["neighborhoods"]
                    if ("neighborhoods", neighborhood) not in excluded_options
                )
                if "{neighborhood}" in improve_setup
                else (None,)
            )
        )
        for neighborhood in neighborhoods:
            configurations.append(
                SolverConfiguration(
                    dispatch=algorithm,
                    dispatch_args=dispatch_setup,
                    improve=heuristic,
                    improve_args=_format_setup(improve_setup, neighborhood, target),
                    neighborhood=neighborhood,
                )
            )
    return configurations


def discover_tests(dataset_directory: Path) -> list[tuple[str, Path]]:
    """Return all YAML cases grouped by their immediate test-set directory."""
    if not dataset_directory.is_dir():
        raise ValueError(f"Dataset directory does not exist: {dataset_directory}")
    tests = [
        (dataset_directory.name, test_file)
        for test_file in sorted(
            (*dataset_directory.glob("*.yaml"), *dataset_directory.glob("*.yml"))
        )
        if test_file.is_file()
    ]
    tests.extend(
        (test_set.name, test_file)
        for test_set in sorted(dataset_directory.iterdir())
        if test_set.is_dir()
        for test_file in sorted((*test_set.glob("*.yaml"), *test_set.glob("*.yml")))
        if test_file.is_file()
    )
    if not tests:
        raise ValueError(f"No YAML tests found in: {dataset_directory}")
    return tests


def read_solver_result(result_file: Path, input_file: Path) -> dict[str, Any]:
    try:
        result = json.loads(result_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read solver result for {input_file}: {error}") from error
    required = (
        "dispatch algorithm",
        "improve algorithm",
        "initial_makespan",
        "initial_tardiness",
        "improved makespan",
        "improved tardiness",
    )
    missing = [key for key in required if key not in result]
    if missing:
        raise ValueError(f"Solver result for {input_file} is missing: {', '.join(missing)}")
    return result


def run_case(
    solver: Path,
    dataset_directory: Path,
    test_set: str,
    input_file: Path,
    configuration: SolverConfiguration,
    jobs: tuple[str, ...] | None = None,
) -> BenchmarkCase:
    """Run one dataset case and read metrics from the solver's result file."""
    with tempfile.TemporaryDirectory(prefix="ffs-benchmark-") as temporary_directory:
        temporary_path = Path(temporary_directory)
        result_file = temporary_path / "result.json"
        command = [
            str(solver),
            *(
                ("-d", *configuration.dispatch_args)
                if configuration.dispatch != "default"
                else ()
            ),
            *(
                ("-i", configuration.improve, *configuration.improve_args)
                if configuration.improve != "default"
                else ()
            ),
            "--result-file",
            str(result_file),
            "--quiet",
            str(input_file),
            *(
                ("-j", *jobs)
                if jobs is not None
                else ()
            ),
        ]
        started = perf_counter()
        # print(f"calling: {command}")
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        computing_time_seconds = perf_counter() - started
        if completed.returncode != 0:
            raise RuntimeError(
                f"Solver failed for {input_file} ({configuration}): "
                f"exit code {completed.returncode}\n"
                f"stderr:\n{completed.stderr.strip()}\n"
                f"stdout:\n{completed.stdout.strip()}"
            )
        result = read_solver_result(result_file, input_file)

    initial_makespan = float(result["initial_makespan"])
    initial_tardiness = float(result["initial_tardiness"])
    improved_makespan = float(result["improved makespan"])
    improved_tardiness = float(result["improved tardiness"])
    return BenchmarkCase(
        test_set=test_set,
        test_name=input_file.name,
        dispatch=str(result["dispatch algorithm"]),
        improve=str(result["improve algorithm"]),
        neighborhood=configuration.neighborhood,
        initial_makespan=initial_makespan,
        initial_tardiness=initial_tardiness,
        makespan=improved_makespan,
        tardiness=improved_tardiness,
        computing_time_seconds=computing_time_seconds,
    )


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, remaining_seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes:02d}m {remaining_seconds:02d}s"
    return f"{minutes}m {remaining_seconds:02d}s"


def print_progress(
    run_number: int,
    total_runs: int,
    test_set: str,
    input_file: Path,
    configuration: SolverConfiguration,
    started: float,
    column_widths: tuple[int, int, int, int],
) -> None:
    elapsed_seconds = perf_counter() - started
    average_seconds = elapsed_seconds / run_number
    eta_seconds = average_seconds * (total_runs - run_number)
    dispatch_width, improve_width, neighborhood_width, file_width = column_widths
    neighborhood = configuration.neighborhood or "none"
    input_name = f"{test_set}/{input_file.name}"
    run_number_width = len(str(total_runs))
    print(
        f"[{run_number:>{run_number_width}}/{total_runs}] "
        f"({format_duration(elapsed_seconds):>10}) "
        f"ETA {format_duration(eta_seconds):>10} "
        f"{configuration.dispatch:>{dispatch_width}} "
        f"{configuration.improve:>{improve_width}} "
        f"{neighborhood:>{neighborhood_width}} "
        f"{input_name:>{file_width}}",
        flush=True,
    )


def run_benchmarks(
    solver: Path,
    dataset_directory: Path,
    tests: list[tuple[str, Path]],
    configurations: list[SolverConfiguration],
    jobs: tuple[str, ...] | None = None,
) -> list[BenchmarkCase]:
    total_runs = len(tests) * len(configurations)
    benchmark_cases: list[BenchmarkCase] = []
    benchmark_started = perf_counter()
    column_widths = (
        max(
            (len(configuration.dispatch) for configuration in configurations),
            default=0,
        ),
        max(
            (len(configuration.improve) for configuration in configurations),
            default=0,
        ),
        max(
            (len(configuration.neighborhood or "none") for configuration in configurations),
            default=0,
        ),
        max(
            (len(f"{test_set}/{input_file.name}") for test_set, input_file in tests),
            default=0,
        ),
    )
    for run_number, (test_set, input_file, configuration) in enumerate(
        (
            (test_set, input_file, configuration)
            for test_set, input_file in tests
            for configuration in configurations
        ),
        start=1,
    ):
        benchmark_cases.append(
            run_case(
                solver,
                dataset_directory,
                test_set,
                input_file,
                configuration,
                jobs,
            )
        )
        print_progress(
            run_number,
            total_runs,
            test_set,
            input_file,
            configuration,
            benchmark_started,
            column_widths,
        )
    return benchmark_cases


def write_results(output_file: Path, benchmark_run: BenchmarkRun) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        json.dumps(asdict(benchmark_run), indent=2) + "\n", encoding="utf-8"
    )


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark ffs-solver against every YAML dataset case.",
        allow_abbrev=False,
    )
    parser.add_argument("--solver", type=Path, default=DEFAULT_SOLVER)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIRECTORY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--target",
        choices=tuple(TARGET_WEIGHTS),
        default="Cmax",
        help="objective optimized by improvement heuristics (default: Cmax)",
    )
    parser.add_argument(
        "-j",
        nargs="?",
        const=(),
        default=None,
        dest="jobs",
        metavar="ARG",
        help="pass -j to the solver, optionally with its following argument",
    )
    category_exclusion_destinations = []
    exclusion_options = []
    for category in BENCHMARK_OPTIONS:
        destination = f"exclude_{category}"
        parser.add_argument(
            f"-Wno-{category}",
            action="store_true",
            dest=destination,
            help=f"exclude all {category} options from the benchmark",
        )
        category_exclusion_destinations.append((category, destination))
        exclusion_options.extend(
            (category, name, destination)
            for option_category, name in _benchmark_option_names()
            if option_category == category
        )
    for category, name in _benchmark_option_names():
        option_name = f"Wno-{category}-{name}"
        destination = f"exclude_{category}_{name.replace('-', '_')}"
        parser.add_argument(
            f"-{option_name}",
            action="store_true",
            dest=destination,
            help=f"exclude {category} option '{name}' from the benchmark",
        )
        exclusion_options.append((category, name, destination))
    parsed_arguments = parser.parse_args(arguments)
    if isinstance(parsed_arguments.jobs, str):
        parsed_arguments.jobs = (parsed_arguments.jobs,)
    parsed_arguments.excluded_options = {
        (category, name)
        for category, name, destination in exclusion_options
        if getattr(parsed_arguments, destination)
    }
    parsed_arguments.disabled_categories = {
        category
        for category, destination in category_exclusion_destinations
        if getattr(parsed_arguments, destination)
    }
    return parsed_arguments


def main(arguments: Sequence[str] | None = None) -> None:
    options = parse_arguments(arguments)
    if not options.solver.is_file():
        raise ValueError(f"Solver executable does not exist: {options.solver}")
    tests = discover_tests(options.dataset_dir)
    configurations = build_configurations(
        options.target,
        options.excluded_options,
        options.disabled_categories,
    )
    benchmark_cases = run_benchmarks(
        options.solver,
        options.dataset_dir,
        tests,
        configurations,
        options.jobs,
    )
    write_results(
        options.output,
        BenchmarkRun(
            schema_version=4,
            started_at_utc=datetime.now(timezone.utc).isoformat(),
            solver=str(options.solver),
            dataset_directory=str(options.dataset_dir),
            target=options.target,
            configurations=configurations,
            tests=benchmark_cases,
        ),
    )
    print(f"Benchmarked {len(benchmark_cases)} runs; results written to {options.output}")


if __name__ == "__main__":
    main()
