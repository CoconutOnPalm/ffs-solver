#!/usr/bin/env bash

set -e

./benchmark/visualize.py \
    --results benchmark/results \
    --output-dir benchmark/plots
