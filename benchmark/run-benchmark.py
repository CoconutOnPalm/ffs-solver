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
from typing import Any, Sequence
from typing import Any, Sequence


DEFAULT_DATASET_DIRECTORY = Path("ffs-dataset")
DEFAULT_SOLVER = Path("build") / "ffs-solver"
DEFAULT_OUTPUT = Path("benchmark") / "results.json"

# This is the only registry that needs changing when a dispatch rule, heuristic,
# or neighborhood is added to the benchmark matrix.
BENCHMARK_OPTIONS = {
    "dispatch": (
        ("bpss", ("bpss", "2.0", "2.0")),
        ("rand", ("rand", "0")),
        ("erd", ("erd",)),
        ("edd", ("edd",)),
        ("wspt", ("wspt",)),
        ("wlpt", ("wlpt",)),
    ),
    "improve": (
        ("none", ("none",)),
        (
            "local-search",
            (
                "local-search",
                "{neighborhood}",
                "1000",
                "20",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
        (
            "tabu-search",
            (
                "tabu-search",
                "{neighborhood}",
                "1000",
                "20",
                "7",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
        (
            "sim-annealing",
            (
                "sim-annealing",
                "{neighborhood}",
                "1000",
                "20",
                "100.0",
                "0.95",
                "0",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
    ),
    "neighborhoods": ("N5", "adjacent"),
}
TARGET_WEIGHTS = {
    "Cmax": ("0.0", "1.0"),
    "wT": ("1.0", "0.0"),
}

# This is the only registry that needs changing when a dispatch rule, heuristic,
# or neighborhood is added to the benchmark matrix.
BENCHMARK_OPTIONS = {
    "dispatch": (
        ("bpss", ("bpss", "2.0", "2.0")),
        ("rand", ("rand", "0")),
        ("erd", ("erd",)),
        ("edd", ("edd",)),
        ("wspt", ("wspt",)),
        ("wlpt", ("wlpt",)),
    ),
    "improve": (
        ("none", ("none",)),
        (
            "local-search",
            (
                "local-search",
                "{neighborhood}",
                "1000",
                "20",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
        (
            "tabu-search",
            (
                "tabu-search",
                "{neighborhood}",
                "1000",
                "20",
                "7",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
        (
            "sim-annealing",
            (
                "sim-annealing",
                "{neighborhood}",
                "1000",
                "20",
                "100.0",
                "0.95",
                "0",
                "{tardiness_weight}",
                "{makespan_weight}",
            ),
        ),
    ),
    "neighborhoods": ("N5", "adjacent"),
}
TARGET_WEIGHTS = {
    "Cmax": ("0.0", "1.0"),
    "wT": ("1.0", "0.0"),
}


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
    dispatch_algorithm: str
    dispatch_setup: str
    improve_algorithm: str
    improve_setup: str
    neighborhood: str | None
    initial_makespan: float
    initial_tardiness: float
    improved_makespan: float
    improved_tardiness: float
    # These aliases keep the existing visualization API useful.
    dispatch_algorithm: str
    dispatch_setup: str
    improve_algorithm: str
    improve_setup: str
    neighborhood: str | None
    initial_makespan: float
    initial_tardiness: float
    improved_makespan: float
    improved_tardiness: float
    # These aliases keep the existing visualization API useful.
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
    target: str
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


def read_solver_result(result_file: Path, input_file: Path) -> dict[str, Any]:
    try:
        result = json.loads(result_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read solver result for {input_file}: {error}") from error
    required = (
        "dispatch algorithm",
        "dispatch setup",
        "improve algorithm",
        "improve setup",
        "initial_makespan",
        "initial_tardiness",
        "improved makespan",
        "improved tardiness",
    )
    missing = [key for key in required if key not in result]
    if missing:
        raise ValueError(f"Solver result for {input_file} is missing: {', '.join(missing)}")
    return result
def read_solver_result(result_file: Path, input_file: Path) -> dict[str, Any]:
    try:
        result = json.loads(result_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read solver result for {input_file}: {error}") from error
    required = (
        "dispatch algorithm",
        "dispatch setup",
        "improve algorithm",
        "improve setup",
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
) -> BenchmarkCase:
    """Run one dataset case and read metrics from the solver's result file."""
    """Run one dataset case and read metrics from the solver's result file."""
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
            "--dispatch",
            *configuration.dispatch_args,
            "--improve",
            *configuration.improve_args,
            "--result-file",
            str(result_file),
            "--quiet",
            "--dispatch",
            *configuration.dispatch_args,
            "--improve",
            *configuration.improve_args,
            "--result-file",
            str(result_file),
            "--quiet",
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

    initial_makespan = float(result["initial_makespan"])
    initial_tardiness = float(result["initial_tardiness"])
    improved_makespan = float(result["improved makespan"])
    improved_tardiness = float(result["improved tardiness"])
    initial_makespan = float(result["initial_makespan"])
    initial_tardiness = float(result["initial_tardiness"])
    improved_makespan = float(result["improved makespan"])
    improved_tardiness = float(result["improved tardiness"])
    return BenchmarkCase(
        test_set=test_set,
        test_name=input_file.name,
        input_file=input_file.relative_to(dataset_directory).as_posix(),
        dispatch_algorithm=str(result["dispatch algorithm"]),
        dispatch_setup=str(result["dispatch setup"]),
        improve_algorithm=str(result["improve algorithm"]),
        improve_setup=str(result["improve setup"]),
        dispatch_algorithm=str(result["dispatch algorithm"]),
        dispatch_setup=str(result["dispatch setup"]),
        improve_algorithm=str(result["improve algorithm"]),
        improve_setup=str(result["improve setup"]),
        neighborhood=configuration.neighborhood,
        initial_makespan=initial_makespan,
        initial_tardiness=initial_tardiness,
        improved_makespan=improved_makespan,
        improved_tardiness=improved_tardiness,
        makespan=improved_makespan,
        tardiness=improved_tardiness,
        initial_makespan=initial_makespan,
        initial_tardiness=initial_tardiness,
        improved_makespan=improved_makespan,
        improved_tardiness=improved_tardiness,
        makespan=improved_makespan,
        tardiness=improved_tardiness,
        computing_time_seconds=computing_time_seconds,
    )


def write_results(output_file: Path, benchmark_run: BenchmarkRun) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        json.dumps(asdict(benchmark_run), indent=2) + "\n", encoding="utf-8"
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
) -> None:
    elapsed_seconds = perf_counter() - started
    average_seconds = elapsed_seconds / run_number
    eta_seconds = average_seconds * (total_runs - run_number)
    print(
        f"[{run_number}/{total_runs}] ({format_duration(elapsed_seconds)}) "
        f"ETA {format_duration(eta_seconds)} {configuration.label} "
        f"[{run_number}/{total_runs}] ({format_duration(elapsed_seconds)}) "
        f"ETA {format_duration(eta_seconds)} {configuration.label} "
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
            run_number, total_runs, test_set, input_file, configuration, benchmark_started
            run_number, total_runs, test_set, input_file, configuration, benchmark_started
        )
    return benchmark_cases


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark ffs-solver against every YAML dataset case."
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
        "--target",
        choices=tuple(TARGET_WEIGHTS),
        default="Cmax",
        help="objective optimized by improvement heuristics (default: Cmax)",
    )
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    options = parse_arguments(arguments)
    if not options.solver.is_file():
        raise ValueError(f"Solver executable does not exist: {options.solver}")
    tests = discover_tests(options.dataset_dir)
    configurations = build_configurations(options.target)
    if not options.solver.is_file():
        raise ValueError(f"Solver executable does not exist: {options.solver}")
    tests = discover_tests(options.dataset_dir)
    configurations = build_configurations(options.target)
    benchmark_cases = run_benchmarks(
        options.solver, options.dataset_dir, tests, configurations
        options.solver, options.dataset_dir, tests, configurations
    )
    write_results(
        options.output,
        BenchmarkRun(
            schema_version=3,
            started_at_utc=datetime.now(timezone.utc).isoformat(),
            solver=str(options.solver),
            dataset_directory=str(options.dataset_dir),
            target=options.target,
            configurations=configurations,
            tests=benchmark_cases,
        ),
    write_results(
        options.output,
        BenchmarkRun(
            schema_version=3,
            started_at_utc=datetime.now(timezone.utc).isoformat(),
            solver=str(options.solver),
            dataset_directory=str(options.dataset_dir),
            target=options.target,
            configurations=configurations,
            tests=benchmark_cases,
        ),
    )
    print(f"Benchmarked {len(benchmark_cases)} runs; results written to {options.output}")
    print(f"Benchmarked {len(benchmark_cases)} runs; results written to {options.output}")


if __name__ == "__main__":
    main()
