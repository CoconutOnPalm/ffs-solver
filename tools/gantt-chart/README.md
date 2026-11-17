# gantt-chart

A lightweight CLI that renders FFS-Solver `ScheduleGraph::dump` output as a
standalone SVG. It supports YAML, JSON, and TOML input and is designed to
render schedules with thousands of jobs and up to hundreds of stages without
building a heavyweight plotting scene.

NGL, this one was made by a clanker.

## Install

To run directly from a checkout without installing the project:

```sh
./tools/gantt-chart.py -i graph.yaml -o graph.svg
```

The direct script uses the source tree in `tools/gantt-chart/src`. YAML input
requires PyYAML to be available in the active Python environment.

Alternatively, install the CLI as a command:

From the repository root:

```sh
python -m pip install ./tools/gantt-chart
```

Then render a schedule:

```sh
gantt-chart -i graph.yaml -o graph.svg
```

For development, install it in editable mode and run the test suite:

```sh
python -m pip install -e ./tools/gantt-chart
python -m unittest discover -s tools/gantt-chart/tests
```

## CLI

```text
gantt-chart -i <file.yaml/json/toml> -o <file.svg> [--interactive] [--title TEXT]
```

The x-axis is time. Each machine gets its own lane within its stage; tasks are
colored consistently by job across stages. Setup and processing intervals
share a job color, with setup rendered as a lighter segment. Critical tasks
receive a subtle tinted background exactly matching the full task width.
Dotted connectors indicate critical-path transitions down to the next stage;
they match the critical-path color and become thinner as job count increases.
Task bars are square-cornered. When a task has a family ID, a distinct
family-colored rectangular border encloses its setup and processing intervals.
Tasks with family ID `-1` or the unsigned 64-bit maximum have no family border.
Hover over tasks for their details.
The CLI reports a warning to stderr when a succeeding-stage task's `start`
precedes the preceding task's `finish`. Setup may begin earlier without
triggering this warning. The schedule is still rendered, and the warning
identifies the job, stages, machines, and time difference.

`--interactive` adds lightweight in-SVG highlighting: hovering a task
highlights that job across all stages. SVG output includes the original parsed
schedule in metadata, retaining solver fields for future interactive
features. No external runtime assets are used.

Input validation errors identify the stage, job, and machine when available,
and report offending values and timing discrepancies. Timing checks compare
setup intervals with `s` and verify that the source `start` lies between setup
and processing; errors include the discrepancy and floating-point tolerance.
