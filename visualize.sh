#!/usr/bin/env bash

shopt -s globstar

for result in benchmark/results/**/*.json; do
    echo "${result%.*}"
    ./benchmark/visualize.py --results "$result" --output-dir "${result%.*}"
done
