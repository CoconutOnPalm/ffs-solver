#!/usr/bin/env python3
"""Run gantt-chart directly from a checkout without installing the package."""

from pathlib import Path
import sys

PROJECT_SRC = Path(__file__).resolve().parent / "gantt-chart" / "src"
sys.path.insert(0, str(PROJECT_SRC))

from gantt_chart.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
