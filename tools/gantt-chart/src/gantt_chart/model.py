from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)


@dataclass(frozen=True, slots=True)
class Machine:
    name: str


@dataclass(frozen=True, slots=True)
class Task:
    job_index: int
    stage_index: int
    stage_name: str
    machine: str
    setup_start: float
    finish: float
    setup: float
    processing: float
    critical: bool
    job_name: str
    source_start: float | None = None
    family_id: int | None = None

    @property
    def processing_start(self) -> float:
        return self.finish - self.processing

    @property
    def visible_setup_start(self) -> float:
        return min(self.setup_start, self.processing_start)


@dataclass(frozen=True, slots=True)
class Stage:
    name: str
    machines: tuple[Machine, ...]


@dataclass(frozen=True, slots=True)
class Schedule:
    stages: tuple[Stage, ...]
    tasks: tuple[Task, ...]
    source: dict[str, JsonValue]
    declared_job_count: int | None = None
