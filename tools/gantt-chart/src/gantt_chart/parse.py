from __future__ import annotations

import json
import math
import tomllib
from pathlib import Path
from typing import Any, cast

import yaml

from gantt_chart.model import JsonValue, Machine, Schedule, Stage, Task

UINT64_MAX = (1 << 64) - 1
INT64_MIN = -(1 << 63)


class ScheduleFormatError(ValueError):
    """Raised when an input file is not a valid solver schedule."""


def load_schedule(path: Path) -> Schedule:
    suffix = path.suffix.lower()
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ScheduleFormatError(f"cannot read input file {path}: {error}") from error

    try:
        if suffix in {".yaml", ".yml"}:
            data = yaml.safe_load(raw_text)
        elif suffix == ".json":
            data = json.loads(raw_text)
        elif suffix == ".toml":
            data = tomllib.loads(raw_text)
        else:
            raise ScheduleFormatError(
                f"unsupported input extension {suffix!r}; use YAML, JSON, or TOML"
            )
    except (yaml.YAMLError, json.JSONDecodeError, tomllib.TOMLDecodeError) as error:
        raise ScheduleFormatError(f"cannot parse {path}: {error}") from error

    return schedule_from_mapping(data)


def schedule_from_mapping(data: Any) -> Schedule:
    root = _mapping(data, "document")
    source = _json_value(root, "document")
    raw_schedule = _sequence(root.get("schedule"), "schedule")
    raw_environment = _mapping(root.get("environment", {}), "environment")
    raw_stages = _sequence(raw_environment.get("stages", []), "environment.stages")
    family_ids = _environment_family_ids(raw_environment)
    declared_job_count = raw_environment.get("job-count")
    if declared_job_count is not None:
        declared_job_count = _integer(declared_job_count, "environment.job-count")
        if declared_job_count < 0:
            raise ScheduleFormatError(
                f"environment.job-count must be non-negative, got {declared_job_count}"
            )
    declared_stage_count = raw_environment.get("stage-count")
    if declared_stage_count is not None:
        declared_stage_count = _integer(
            declared_stage_count, "environment.stage-count"
        )
        if declared_stage_count != len(raw_schedule):
            raise ScheduleFormatError(
                f"environment.stage-count is {declared_stage_count}, but schedule "
                f"contains {len(raw_schedule)} stage(s)"
            )

    if not raw_schedule:
        raise ScheduleFormatError(
            "schedule must contain at least one stage, but contains 0"
        )
    if raw_stages and len(raw_stages) != len(raw_schedule):
        raise ScheduleFormatError(
            f"environment.stages contains {len(raw_stages)} stage(s), but schedule "
            f"contains {len(raw_schedule)} stage(s)"
        )

    stages: list[Stage] = []
    tasks: list[Task] = []
    for stage_index, raw_stage_value in enumerate(raw_schedule):
        raw_stage = _mapping(raw_stage_value, f"schedule[{stage_index}]")
        stage_name = _string(raw_stage.get("stage"), f"schedule[{stage_index}].stage")
        env_stage: dict[str, Any] = {}
        if raw_stages:
            env_stage = _mapping(
                raw_stages[stage_index], f"environment.stages[{stage_index}]"
            )
            declared_name = env_stage.get("name")
            if declared_name is not None and declared_name != stage_name:
                raise ScheduleFormatError(
                    f"environment.stages[{stage_index}].name is {declared_name!r}, "
                    f"but schedule[{stage_index}].stage is {stage_name!r}"
                )

        raw_tasks = _sequence(
            raw_stage.get("tasks"), f"schedule[{stage_index}].tasks"
        )
        machines = _environment_machines(env_stage, stage_index)
        known_machines = {machine.name for machine in machines}
        seen_jobs: dict[int, str] = {}
        for task_index, raw_task_value in enumerate(raw_tasks):
            location = f"schedule[{stage_index}].tasks[{task_index}]"
            raw_task = _mapping(raw_task_value, location)
            job_value = raw_task.get("index")
            job_name_value = raw_task.get("name")
            machine_value = raw_task.get("machine")
            context = (
                f" (stage {stage_name!r}, job {job_name_value!r} "
                f"[index {job_value!r}], machine {machine_value!r})"
            )
            machine_name = _string(machine_value, f"{location}.machine{context}")
            if raw_stages and machine_name not in {
                machine.name for machine in machines
            }:
                raise ScheduleFormatError(
                    f"{location}.machine{context}: machine is not declared in "
                    f"environment.stages[{stage_index}].machines; declared machines: "
                    f"{', '.join(machine.name for machine in machines) or '(none)'}"
                )
            if machine_name not in known_machines:
                machines.append(Machine(machine_name))
                known_machines.add(machine_name)

            job_index = _integer(raw_task.get("index"), f"{location}.index{context}")
            if job_index < 0:
                raise ScheduleFormatError(
                    f"{location}.index{context}: job index must be non-negative, "
                    f"got {job_index}"
                )
            if (
                declared_job_count is not None
                and job_index >= declared_job_count
            ):
                raise ScheduleFormatError(
                    f"{location}.index{context}: job index {job_index} is outside "
                    f"the declared range [0, {declared_job_count})"
                )
            if job_index in seen_jobs:
                previous = seen_jobs[job_index]
                raise ScheduleFormatError(
                    f"{location}{context}: job appears more than once in stage "
                    f"{stage_name!r}; its earlier task is at {previous}"
                )
            seen_jobs[job_index] = location

            setup_start = _number(
                raw_task.get("setup-start"), f"{location}.setup-start{context}"
            )
            source_start = _optional_number(
                raw_task.get("start"), f"{location}.start{context}"
            )
            finish = _number(raw_task.get("finish"), f"{location}.finish{context}")
            setup = _number(raw_task.get("s"), f"{location}.s{context}")
            processing = _number(raw_task.get("p"), f"{location}.p{context}")
            family_id = family_ids.get((job_index, stage_index))
            if "family-id" in raw_task:
                family_id = _family_id(
                    raw_task["family-id"], f"{location}.family-id"
                )
            critical = raw_task.get("critical")
            if not isinstance(critical, bool):
                raise ScheduleFormatError(
                    f"{location}.critical{context}: expected a boolean, "
                    f"got {_describe_value(critical)}"
                )
            if setup < 0 or processing < 0:
                raise ScheduleFormatError(
                    f"{location}{context}: setup (s={setup:.17g}) and processing "
                    f"(p={processing:.17g}) durations must be non-negative"
                )

            task = Task(
                job_index=job_index,
                stage_index=stage_index,
                stage_name=stage_name,
                machine=machine_name,
                setup_start=setup_start,
                finish=finish,
                setup=setup,
                processing=processing,
                critical=critical,
                job_name=_optional_string(
                    job_name_value, f"{location}.name{context}"
                )
                or f"Job {job_index}",
                source_start=source_start,
                family_id=family_id,
            )
            timing_tolerance = _time_tolerance(
                task.setup_start,
                task.processing_start,
                task.finish,
                task.setup,
                task.processing,
            )
            if task.setup_start - task.processing_start > timing_tolerance:
                difference = task.setup_start - task.processing_start
                raise ScheduleFormatError(
                    f"{location}.setup-start{context}: setup-start "
                    f"{setup_start:.17g} is {_format_time_units(difference)} after the "
                    f"processing start {task.processing_start:.17g}; finish is "
                    f"{finish:.17g}, p is {processing:.17g}, and "
                    f"finish - p is {finish - processing:.17g}. Ensure setup-start "
                    "is no later than start (or finish - p when start is omitted)."
                )
            if (
                source_start is not None
                and source_start < task.setup_start - timing_tolerance
            ):
                difference = task.setup_start - source_start
                raise ScheduleFormatError(
                    f"{location}.start{context}: start {source_start:.17g} is "
                    f"{_format_time_units(difference)} before setup-start "
                    f"{task.setup_start:.17g}; start should not precede the setup "
                    "interval"
                )
            if (
                source_start is not None
                and source_start > task.processing_start + timing_tolerance
            ):
                difference = source_start - task.processing_start
                raise ScheduleFormatError(
                    f"{location}.start{context}: start {source_start:.17g} is "
                    f"{_format_time_units(difference)} after the processing interval "
                    f"begins at finish - p = {task.processing_start:.17g} "
                    f"(finish={finish:.17g}, p={processing:.17g}); allowed "
                    f"floating-point tolerance is {timing_tolerance:.12g}"
                )
            actual_setup = task.processing_start - task.setup_start
            setup_tolerance = _time_tolerance(
                task.setup_start, task.processing_start, setup
            )
            if not math.isclose(
                actual_setup, setup, rel_tol=0.0, abs_tol=setup_tolerance
            ):
                difference = actual_setup - setup
                relation = "longer" if difference > 0 else "shorter"
                raise ScheduleFormatError(
                    f"{location}.s{context}: declared setup duration "
                    f"s={setup:.17g} does not match the interval "
                    f"[{task.setup_start:.17g}, {task.processing_start:.17g}], whose "
                    f"duration is {actual_setup:.17g} "
                    f"({_format_time_units(abs(difference))} {relation}); "
                    f"allowed floating-point tolerance is "
                    f"{setup_tolerance:.12g}. Check setup-start, finish, and s."
                )
            tasks.append(task)

        stages.append(Stage(stage_name, tuple(machines)))

    return Schedule(
        stages=tuple(stages),
        tasks=tuple(tasks),
        source=source,
        declared_job_count=declared_job_count,
    )


def stage_order_warnings(schedule: Schedule) -> tuple[str, ...]:
    tasks_by_stage: list[dict[int, Task]] = [
        {} for _ in schedule.stages
    ]
    for task in schedule.tasks:
        tasks_by_stage[task.stage_index][task.job_index] = task

    warnings: list[str] = []
    for stage_index in range(len(tasks_by_stage) - 1):
        preceding_tasks = tasks_by_stage[stage_index]
        succeeding_tasks = tasks_by_stage[stage_index + 1]
        for job_index in sorted(preceding_tasks.keys() & succeeding_tasks.keys()):
            preceding = preceding_tasks[job_index]
            succeeding = succeeding_tasks[job_index]
            succeeding_start = (
                succeeding.source_start
                if succeeding.source_start is not None
                else succeeding.processing_start
            )
            start_gap = succeeding_start - preceding.finish
            tolerance = _time_tolerance(
                preceding.finish,
                succeeding_start,
            )
            if start_gap >= -tolerance:
                continue

            warnings.append(
                f"job {succeeding.job_name!r} (#{job_index}): stage "
                f"{succeeding.stage_name!r} start {succeeding_start:.17g} is "
                f"{-start_gap:.17g} time units before preceding stage "
                f"{preceding.stage_name!r} finish {preceding.finish:.17g} "
                f"(machines {succeeding.machine!r} and {preceding.machine!r})."
            )
    return tuple(warnings)


def _environment_family_ids(
    raw_environment: dict[str, Any],
) -> dict[tuple[int, int], int | None]:
    raw_jobs = raw_environment.get("jobs")
    if raw_jobs is None:
        return {}

    family_ids: dict[tuple[int, int], int | None] = {}
    for job_position, raw_job_value in enumerate(
        _sequence(raw_jobs, "environment.jobs")
    ):
        job_location = f"environment.jobs[{job_position}]"
        raw_job = _mapping(raw_job_value, job_location)
        job_index = _integer(
            raw_job.get("index", job_position), f"{job_location}.index"
        )
        raw_tasks = _sequence(raw_job.get("tasks", []), f"{job_location}.tasks")
        for task_position, raw_task_value in enumerate(raw_tasks):
            task_location = f"{job_location}.tasks[{task_position}]"
            raw_task = _mapping(raw_task_value, task_location)
            if "family-id" not in raw_task:
                continue
            stage_index = _integer(
                raw_task.get("stage-index"), f"{task_location}.stage-index"
            )
            key = (job_index, stage_index)
            if key in family_ids:
                raise ScheduleFormatError(
                    f"{task_location} duplicates family information for job "
                    f"{job_index} at stage {stage_index}"
                )
            family_ids[key] = _family_id(
                raw_task["family-id"], f"{task_location}.family-id"
            )
    return family_ids


def _family_id(value: Any, location: str) -> int | None:
    signed_family_id = _integer(value, location)
    if not INT64_MIN <= signed_family_id <= UINT64_MAX:
        raise ScheduleFormatError(
            f"{location} must fit in uint64_t or its int64_t representation, "
            f"got {signed_family_id}"
        )
    family_id = signed_family_id & UINT64_MAX
    if family_id == UINT64_MAX:
        return None
    return family_id


def _environment_machines(raw_stage: dict[str, Any], stage_index: int) -> list[Machine]:
    raw_machines = _sequence(
        raw_stage.get("machines", []), f"environment.stages[{stage_index}].machines"
    )
    machines: list[Machine] = []
    seen: set[str] = set()
    for machine_index, value in enumerate(raw_machines):
        location = f"environment.stages[{stage_index}].machines[{machine_index}]"
        raw_machine = _mapping(value, location)
        name = _string(raw_machine.get("name"), f"{location}.name")
        if name in seen:
            raise ScheduleFormatError(f"{location}.name duplicates machine {name!r}")
        machines.append(Machine(name))
        seen.add(name)
    return machines


def _mapping(value: Any, location: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ScheduleFormatError(
            f"{location} must be an object/table, got {_describe_value(value)}"
        )
    return value


def _sequence(value: Any, location: str) -> list[Any]:
    if not isinstance(value, list):
        raise ScheduleFormatError(
            f"{location} must be a list/array, got {_describe_value(value)}"
        )
    return value


def _string(value: Any, location: str) -> str:
    if not isinstance(value, str) or not value:
        raise ScheduleFormatError(
            f"{location} must be a non-empty string, got {_describe_value(value)}"
        )
    return value


def _optional_string(value: Any, location: str) -> str | None:
    if value is None:
        return None
    return _string(value, location)


def _number(value: Any, location: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScheduleFormatError(
            f"{location} must be a number, got {_describe_value(value)}"
        )
    try:
        number = float(value)
    except OverflowError as error:
        raise ScheduleFormatError(
            f"{location} is outside the supported floating-point range: "
            f"{_describe_value(value)}"
        ) from error
    if not math.isfinite(number):
        raise ScheduleFormatError(
            f"{location} must be finite, got {_describe_value(value)}"
        )
    return number


def _optional_number(value: Any, location: str) -> float | None:
    return None if value is None else _number(value, location)


def _integer(value: Any, location: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ScheduleFormatError(
            f"{location} must be an integer, got {_describe_value(value)}"
        )
    return value


def _describe_value(value: Any) -> str:
    return f"{type(value).__name__} {value!r}"


def _time_tolerance(*values: float) -> float:
    return max(math.ulp(value) * 8 for value in values)


def _format_time_units(value: float) -> str:
    unit = (
        "time unit"
        if math.isclose(value, 1.0, rel_tol=0.0, abs_tol=1e-12)
        else "time units"
    )
    return f"{value:.12g} {unit}"


def _json_value(value: Any, location: str) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise ScheduleFormatError(f"{location} must be an object/table")
    _validate_json_value(value, location)
    return cast(dict[str, JsonValue], value)


def _validate_json_value(value: Any, location: str) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ScheduleFormatError(f"{location} contains a non-finite number")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_value(item, f"{location}[{index}]")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ScheduleFormatError(f"{location} contains a non-string object key")
            _validate_json_value(item, f"{location}.{key}")
        return
    raise ScheduleFormatError(
        f"{location} contains unsupported metadata value {type(value).__name__}"
    )
