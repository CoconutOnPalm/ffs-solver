from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gantt_chart.parse import (
    ScheduleFormatError,
    load_schedule,
    stage_order_warnings,
)
from gantt_chart.render import write_svg


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gantt-chart",
        description="Render an FFS-Solver schedule as a standalone SVG chart.",
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="YAML, JSON, or TOML schedule"
    )
    parser.add_argument("-o", "--output", required=True, type=Path, help="output SVG file")
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="highlight a job across stages on hover",
    )
    parser.add_argument("--title", default="Production Schedule", help="chart title")
    parser.add_argument("--width", type=int, default=1440, help="SVG width in pixels (minimum: 640)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _argument_parser().parse_args(argv)
    try:
        schedule = load_schedule(args.input)
        for warning in stage_order_warnings(schedule):
            print(f"gantt-chart: warning: {warning}", file=sys.stderr)
        write_svg(
            schedule,
            args.output,
            title=args.title,
            interactive=args.interactive,
            width=args.width,
        )
    except (ScheduleFormatError, OSError, ValueError) as error:
        print(f"gantt-chart: error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
