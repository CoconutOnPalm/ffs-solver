#!/usr/bin/env python3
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
from typing import Sequence


DEFAULT_DATASET_DIRECTORY = Path("ffs-dataset")
DEFAULT_SOLVER = Path("build") / "ffs-solver"
DEFAULT_OUTPUT = Path("benchmark") / "results.json"


@dataclass(frozen=True)
class SolverConfiguration:
    algorithm: str
    heuristic: str
    max_iterations: int
    neighborhood: str


ALGORITHM_OPTIONS = ("bpss", "erd", "edd", "wspt", "wlpt", "rand")
HEURISTIC_OPTIONS = ("none", "local-search", "tabu-search", "sim-annealing")
MAX_ITERATIONS_OPTIONS = (100,)
NEIGHBORHOOD_OPTIONS = ("N5", "adjacent") # no 'complete' neighborhood as 32 GB of RAM is apparently not enough

BENCHMARK_CONFIGURATIONS = [
    SolverConfiguration(
        algorithm=algorithm,
        heuristic=heuristic,
        max_iterations=max_iterations,
        neighborhood=neighborhood,
    )
    for algorithm, heuristic, max_iterations, neighborhood in product(
        ALGORITHM_OPTIONS,
        HEURISTIC_OPTIONS,
        MAX_ITERATIONS_OPTIONS,
        NEIGHBORHOOD_OPTIONS,
    )
]


@dataclass(frozen=True)
class BenchmarkCase:
    test_set: str
    test_name: str
    input_file: str
    algorithm: str
    heuristic: str
    max_iterations: int
    neighborhood: str
    makespan: float
    tardiness: float
    computing_time_seconds: float


@dataclass(frozen=True)
class BenchmarkRun:
    schema_version: int
    started_at_utc: str
    solver: str
    dataset_directory: str
    configurations: list[SolverConfiguration]
    tests: list[BenchmarkCase]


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
        (
            test_set.name,
            test_file,
        )
        for test_set in sorted(dataset_directory.iterdir())
        if test_set.is_dir()
        for test_file in sorted((*test_set.glob("*.yaml"), *test_set.glob("*.yml")))
        if test_file.is_file()
    )
    if not tests:
        raise ValueError(f"No YAML tests found in: {dataset_directory}")
    return tests


def parse_verbose_output(stdout: str, input_file: Path) -> tuple[float, float]:
    """Parse the ``<makespan> <tardiness>`` line emitted by ``--verbose``."""
    for line in reversed(stdout.splitlines()):
        values = line.split()
        if len(values) != 2:
            continue
        try:
            return float(values[0]), float(values[1])
        except ValueError:
            continue
    raise ValueError(
        f"Could not parse makespan and tardiness for {input_file}; "
        f"solver stdout was: {stdout!r}"
    )


def run_case(
    solver: Path,
    dataset_directory: Path,
    test_set: str,
    input_file: Path,
    configuration: SolverConfiguration,
) -> BenchmarkCase:
    """Run one dataset case with one solver configuration."""
    with tempfile.TemporaryDirectory(prefix="ffs-benchmark-") as temporary_directory:
        schedule_output = Path(temporary_directory) / "schedule.yaml"
        dispatch_arguments = {
            "bpss": ["2.0", "2.0"],
            "erd": [],
            "edd": [],
            "wspt": [],
            "wlpt": [],
            "rand": ["0"],
        }[configuration.algorithm]
        heuristic_arguments = {
            "none": [],
            "local-search": [
                configuration.neighborhood,
                str(configuration.max_iterations),
                "10",
            ],
            "tabu-search": [
                configuration.neighborhood,
                str(configuration.max_iterations),
                "10",
                "7",
            ],
            "sim-annealing": [
                configuration.neighborhood,
                str(configuration.max_iterations),
                "1",
                "100.0",
                "0.99",
            ],
        }[configuration.heuristic]
        command = [
            str(solver),
            str(input_file),
            "-d",
            configuration.algorithm,
            *dispatch_arguments,
            "-i",
            configuration.heuristic,
            *heuristic_arguments,
            "-o",
            str(schedule_output),
            "--verbose",
        ]
        started = perf_counter()
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        computing_time_seconds = perf_counter() - started

    if completed.returncode != 0:
        raise RuntimeError(
            f"Solver failed for {input_file} ({configuration}): "
            f"exit code {completed.returncode}\n"
            f"stderr:\n{completed.stderr.strip()}\n"
            f"stdout:\n{completed.stdout.strip()}"
        )

    makespan, tardiness = parse_verbose_output(completed.stdout, input_file)
    return BenchmarkCase(
        test_set=test_set,
        test_name=input_file.name,
        input_file=input_file.relative_to(dataset_directory).as_posix(),
        algorithm=configuration.algorithm,
        heuristic=configuration.heuristic,
        max_iterations=configuration.max_iterations,
        neighborhood=configuration.neighborhood,
        makespan=makespan,
        tardiness=tardiness,
        computing_time_seconds=computing_time_seconds,
    )


def write_results(output_file: Path, benchmark_run: BenchmarkRun) -> None:
    """Write a readable JSON result file, creating its parent directory."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        json.dumps(asdict(benchmark_run), indent=2) + "\n", encoding="utf-8"
    )


def format_duration(seconds: float) -> str:
    """Format a duration for compact progress output."""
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
) -> None:
    elapsed_seconds = perf_counter() - started
    average_seconds = elapsed_seconds / run_number
    eta_seconds = average_seconds * (total_runs - run_number)
    print(
        f"[{run_number}/{total_runs}] ({format_duration(elapsed_seconds)}) ETA {format_duration(eta_seconds)}",
        f"{configuration.algorithm}/{configuration.heuristic}/{configuration.neighborhood}",
        f"{test_set}/{input_file.name}",
        flush=True,
    )


def run_benchmarks(
    solver: Path,
    dataset_directory: Path,
    tests: list[tuple[str, Path]],
    configurations: list[SolverConfiguration],
) -> list[BenchmarkCase]:
    total_runs = len(tests) * len(configurations)
    benchmark_cases: list[BenchmarkCase] = []
    benchmark_started = perf_counter()
    for run_number, (test_set, input_file, configuration) in enumerate(
        (
            (test_set, input_file, configuration)
            for test_set, input_file in tests
            for configuration in configurations
        ),
        start=1,
    ):
        benchmark_cases.append(
            run_case(solver, dataset_directory, test_set, input_file, configuration)
        )
        print_progress(
            run_number,
            total_runs,
            test_set,
            input_file,
            configuration,
            benchmark_started,
        )
    return benchmark_cases


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark ffs-solver against every YAML dataset case."
    )
    parser.add_argument("--solver", type=Path, default=DEFAULT_SOLVER)
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIRECTORY)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    options = parse_arguments(arguments)
    solver: Path = options.solver
    dataset_directory: Path = options.dataset_dir
    output_file: Path = options.output

    if not solver.is_file():
        raise ValueError(f"Solver executable does not exist: {solver}")

    configurations = list(BENCHMARK_CONFIGURATIONS)
    tests = discover_tests(dataset_directory)
    benchmark_cases = run_benchmarks(
        solver, dataset_directory, tests, configurations
    )

    benchmark_run = BenchmarkRun(
        schema_version=2,
        started_at_utc=datetime.now(timezone.utc).isoformat(),
        solver=str(solver),
        dataset_directory=str(dataset_directory),
        configurations=configurations,
        tests=benchmark_cases,
    )
    write_results(output_file, benchmark_run)
    print(f"Benchmarked {len(benchmark_cases)} runs; results written to {output_file}")


if __name__ == "__main__":
    main()
