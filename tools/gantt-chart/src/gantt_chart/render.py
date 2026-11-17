from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Callable, TextIO
from xml.sax.saxutils import escape

from gantt_chart.model import Schedule, Task

SVG_NS = "http://www.w3.org/2000/svg"
JOB_HUE_STEP = 137.50776405003785
CRITICAL_COLOR = "#ff3158"
FAMILY_BORDER_WIDTH = 2.0
PROCESSING_STROKE_WIDTH = 0.55


def write_svg(
    schedule: Schedule,
    output: Path,
    *,
    title: str = "Production Schedule",
    interactive: bool = False,
    width: int = 1440,
) -> None:
    if width < 640:
        raise ValueError("SVG width must be at least 640 pixels")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output.open("w", encoding="utf-8", newline="\n") as stream:
            _render(schedule, stream, title=title, interactive=interactive, width=width)
    except OSError as error:
        raise OSError(f"cannot write SVG file {output}: {error}") from error


def _render(
    schedule: Schedule,
    out: TextIO,
    *,
    title: str,
    interactive: bool,
    width: int,
) -> None:
    longest_stage_name = max((len(stage.name) for stage in schedule.stages), default=0)
    longest_machine_name = max(
        (len(machine.name) for stage in schedule.stages for machine in stage.machines),
        default=0,
    )
    right, top, bottom = 32, 70, 58
    preferred_left = 28 + int(longest_stage_name * 7.5) + longest_machine_name * 7
    left = max(164, min(600, width - right - 240, preferred_left))
    lane_height, stage_gap = 29, 19
    stage_lanes: list[list[str]] = []
    lane_y: dict[tuple[int, str], float] = {}
    stage_top: list[float] = []
    y = float(top)
    for stage_index, stage in enumerate(schedule.stages):
        machines = [machine.name for machine in stage.machines]
        if not machines:
            machines = ["(no machines)"]
        stage_top.append(y)
        stage_lanes.append(machines)
        for machine in machines:
            lane_y[(stage_index, machine)] = y
            y += lane_height
        y += stage_gap
    height = math.ceil(y - stage_gap + bottom)

    min_time = min((task.setup_start for task in schedule.tasks), default=0.0)
    max_time = max((task.finish for task in schedule.tasks), default=1.0)
    if max_time <= min_time:
        max_time = min_time + 1.0
    plot_width = width - left - right
    scale = plot_width / (max_time - min_time)
    to_x = lambda time: left + (time - min_time) * scale
    critical_link_width = _critical_link_width(schedule)

    out.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    out.write(
        f'<svg xmlns="{SVG_NS}" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" '
        f'aria-labelledby="chart-title chart-description">\n'
    )
    out.write(f"<title id=\"chart-title\">{escape(title)}</title>\n")
    out.write(
        '<desc id="chart-description">Schedule with time on the horizontal '
        'axis. Setup intervals are lighter than processing intervals; critical '
        'tasks have a tinted background and dotted stage-transition links.</desc>\n'
    )
    raw_metadata = escape(json.dumps(schedule.source, separators=(",", ":"), ensure_ascii=False))
    out.write(f'<metadata id="schedule-data">{raw_metadata}</metadata>\n')
    out.write(
        "<style>"
        "text{font-family:Inter,ui-sans-serif,system-ui,sans-serif;fill:#25324a}"
        ".stage-label{font-size:13px;font-weight:700}"
        ".machine-label{font-size:11px;fill:#637087}"
        ".axis-label{font-size:11px;fill:#637087}"
        ".task{cursor:default}"
        ".task-family-border{fill:none;pointer-events:none}"
        ".interactive-highlight{filter:drop-shadow(0 0 3px #ff3158)}"
        f".critical-background{{fill:{CRITICAL_COLOR};fill-opacity:.22;pointer-events:none}}"
        f".critical-link{{fill:none;stroke:{CRITICAL_COLOR};"
        f"stroke-width:{critical_link_width:.3f};"
        "stroke-dasharray:2 4;stroke-linecap:round;pointer-events:none}"
        "</style>\n"
    )
    out.write('<rect width="100%" height="100%" fill="#fbfcfe"/>\n')
    out.write(f'<text x="{left}" y="34" font-size="21" font-weight="700">{escape(title)}</text>\n')

    _draw_axis(out, min_time, max_time, to_x, left, width - right, top, height - bottom)
    _draw_lanes(out, schedule, stage_lanes, stage_top, lane_y, left, width - right)
    _draw_critical_links(out, schedule, to_x, lane_y)

    for task in schedule.tasks:
        _draw_task(out, task, to_x, lane_y[(task.stage_index, task.machine)])

    if interactive:
        out.write(_interactive_script())
    out.write("</svg>\n")


def _draw_axis(
    out: TextIO,
    minimum: float,
    maximum: float,
    to_x: Callable[[float], float],
    left: int,
    right: int,
    top: int,
    bottom: int,
) -> None:
    step = _tick_step(maximum - minimum)
    first_tick = math.ceil(minimum / step) * step
    tick_count = math.floor((maximum - first_tick) / step) + 1
    for tick_index in range(max(tick_count, 0)):
        tick = first_tick + tick_index * step
        x = to_x(tick)
        out.write(
            f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" y2="{bottom}" '
            'stroke="#e3e8ef" stroke-width="1"/>\n'
        )
        out.write(
            f'<text class="axis-label" x="{x:.2f}" y="{bottom + 24}" '
            f'text-anchor="middle">{_format_time(tick)}</text>\n'
        )
    out.write(
        f'<line x1="{left}" y1="{top - 8}" x2="{right}" y2="{top - 8}" '
        'stroke="#8b96a8" stroke-width="1"/>\n'
    )
    out.write(
        f'<text class="axis-label" x="{right}" y="{bottom + 44}" '
        'text-anchor="end">time</text>\n'
    )


def _draw_lanes(
    out: TextIO,
    schedule: Schedule,
    stage_lanes: list[list[str]],
    stage_top: list[float],
    lane_y: dict[tuple[int, str], float],
    left: int,
    right: int,
) -> None:
    for stage_index, stage in enumerate(schedule.stages):
        machines = stage_lanes[stage_index]
        first_y = stage_top[stage_index]
        out.write(
            f'<text class="stage-label" x="14" y="{first_y + 18:.2f}">'
            f'{escape(stage.name)}</text>\n'
        )
        for machine in machines:
            y = lane_y[(stage_index, machine)]
            out.write(
                f'<text class="machine-label" x="{left - 12}" y="{y + 18:.2f}" '
                f'text-anchor="end">{escape(machine)}</text>\n'
            )
            out.write(
                f'<line x1="{left}" y1="{y + 27:.2f}" x2="{right}" '
                f'y2="{y + 27:.2f}" stroke="#edf0f4" stroke-width="1"/>\n'
            )


def _draw_task(
    out: TextIO,
    task: Task,
    to_x: Callable[[float], float],
    lane_top: float,
) -> None:
    color = _job_color(task.job_index)
    node_x = to_x(task.setup_start)
    setup_x = to_x(task.visible_setup_start)
    processing_x = to_x(task.processing_start)
    finish_x = to_x(task.finish)
    bar_y, bar_height = lane_top + 6, 16
    setup_width = max(processing_x - setup_x, 0.0)
    processing_width = max(finish_x - processing_x, 0.0)
    title = (
        f"{task.job_name} (#{task.job_index}) | {task.stage_name} | {task.machine}"
        f" | setup {task.setup:g} | processing {task.processing:g}"
        f" | [{task.setup_start:g}, {task.finish:g}]"
        f"{' | critical' if task.critical else ''}"
    )
    out.write(
        f'<g class="task{" critical-task" if task.critical else ""}" '
        f'data-job="{task.job_index}" data-stage="{task.stage_index}">\n'
    )
    out.write(f"<title>{escape(title)}</title>\n")
    if task.critical:
        node_width = max(finish_x - node_x, 0.0)
        out.write(
            f'<rect class="critical-background" x="{node_x:.2f}" '
            f'y="{bar_y - 4:.2f}" width="{node_width:.2f}" '
            f'height="{bar_height + 8}"/>\n'
        )
    if setup_width > 0.01:
        out.write(
            f'<rect class="task-setup" x="{setup_x:.2f}" y="{bar_y:.2f}" '
            f'width="{setup_width:.2f}" height="{bar_height}" '
            f'fill="{_light_color(task.job_index)}"/>\n'
        )
    if task.processing > 0 and processing_width > 0:
        processing_stroke = min(
            PROCESSING_STROKE_WIDTH, processing_width, bar_height
        )
        processing_inset = processing_stroke / 2
        out.write(
            f'<rect class="task-processing" '
            f'x="{processing_x + processing_inset:.2f}" '
            f'y="{bar_y + processing_inset:.2f}" '
            f'width="{processing_width - processing_stroke:.2f}" '
            f'height="{bar_height - processing_stroke:.2f}" '
            f'stroke-width="{processing_stroke:.2f}" '
            f'fill="{color}" stroke="{color}"/>\n'
        )
    if task.family_id is not None and finish_x > setup_x:
        node_width = finish_x - setup_x
        border_width = min(FAMILY_BORDER_WIDTH, node_width, bar_height)
        inset = border_width / 2
        out.write(
            f'<rect class="task-family-border" data-family="{task.family_id}" '
            f'x="{setup_x + inset:.2f}" y="{bar_y + inset:.2f}" '
            f'width="{node_width - border_width:.2f}" '
            f'height="{bar_height - border_width:.2f}" '
            f'stroke-width="{border_width:.2f}" '
            f'stroke="{_family_color(task.family_id)}"/>\n'
        )
    out.write("</g>\n")


def _draw_critical_links(
    out: TextIO,
    schedule: Schedule,
    to_x: Callable[[float], float],
    lane_y: dict[tuple[int, str], float],
) -> None:
    critical_by_stage: list[dict[int, Task]] = [
        {} for _ in schedule.stages
    ]
    for task in schedule.tasks:
        if task.critical:
            critical_by_stage[task.stage_index][task.job_index] = task

    for stage_index in range(len(critical_by_stage) - 1):
        current_stage = critical_by_stage[stage_index]
        next_stage = critical_by_stage[stage_index + 1]
        for job_index, current in current_stage.items():
            following = next_stage.get(job_index)
            if following is None:
                continue
            start_x = to_x(current.finish)
            end_x = to_x(following.processing_start)
            start_y = lane_y[(current.stage_index, current.machine)] + 14
            end_y = lane_y[(following.stage_index, following.machine)] + 14
            out.write(
                f'<path class="critical-link" data-job="{job_index}" '
                f'data-from-stage="{stage_index}" '
                f'data-to-stage="{stage_index + 1}" '
                f'd="{_path_segment(start_x, start_y, end_x, end_y)}"/>\n'
            )


def _critical_link_width(schedule: Schedule) -> float:
    job_count = max(
        schedule.declared_job_count or 0,
        len({task.job_index for task in schedule.tasks}),
        1,
    )
    return max(0.35, 2.4 / math.sqrt(job_count))


def _path_segment(start_x: float, start_y: float, end_x: float, end_y: float) -> str:
    mid_y = (start_y + end_y) / 2
    return (
        f"M {start_x:.2f} {start_y:.2f} "
        f"L {start_x:.2f} {mid_y:.2f} "
        f"L {end_x:.2f} {mid_y:.2f} "
        f"L {end_x:.2f} {end_y:.2f}"
    )


def _interactive_script() -> str:
    return """<script><![CDATA[
(() => {
  const tasksByJob = new Map();
  document.querySelectorAll(".task").forEach(task => {
    const siblings = tasksByJob.get(task.dataset.job) || [];
    siblings.push(task);
    tasksByJob.set(task.dataset.job, siblings);
  });
  let highlighted = [];
  const clearHighlight = () => {
    highlighted.forEach(task => task.classList.remove("interactive-highlight"));
    highlighted = [];
  };
  const highlight = task => {
    clearHighlight();
    highlighted = tasksByJob.get(task.dataset.job) || [];
    highlighted.forEach(item => item.classList.add("interactive-highlight"));
  };
  const taskFrom = target =>
    target instanceof Element ? target.closest(".task") : null;
  document.documentElement.addEventListener("pointerover", event => {
    const task = taskFrom(event.target);
    if (task && task !== taskFrom(event.relatedTarget)) highlight(task);
  });
  document.documentElement.addEventListener("pointerout", event => {
    const task = taskFrom(event.target);
    if (task && task !== taskFrom(event.relatedTarget)) clearHighlight();
  });
})();
]]></script>
"""


def _tick_step(span: float) -> float:
    raw = span / 8.0
    magnitude = 10 ** math.floor(math.log10(raw))
    fraction = raw / magnitude
    nice_fraction = 1 if fraction <= 1 else 2 if fraction <= 2 else 5 if fraction <= 5 else 10
    return nice_fraction * magnitude


def _format_time(value: float) -> str:
    if math.isclose(value, round(value), abs_tol=1e-8):
        return str(round(value))
    return f"{value:.4g}"


def _job_color(job_index: int) -> str:
    hue = (job_index * JOB_HUE_STEP) % 360
    return f"hsl({hue:.1f} 58% 54%)"


def _light_color(job_index: int) -> str:
    hue = (job_index * JOB_HUE_STEP) % 360
    return f"hsl({hue:.1f} 58% 82%)"


def _family_color(family_id: int) -> str:
    hue = (family_id * JOB_HUE_STEP + 180) % 360
    return f"hsl({hue:.1f} 88% 30%)"
