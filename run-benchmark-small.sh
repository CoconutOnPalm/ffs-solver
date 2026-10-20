#!/usr/bin/env bash

mkdir -p benchmark/results

for dir in datasets/order-based/small/*; do
    if [ -d "$dir" ]; then
        result="${dir//\//-}"
        ./benchmark/run-benchmark.py \
            --dataset-dir "$dir" \
            --output "benchmark/results/$result.json"
    fi
done

for dir in datasets/simple/small/*; do
    if [ -d "$dir" ]; then
        result="${dir//\//-}"
        ./benchmark/run-benchmark.py \
            --dataset-dir "$dir" \
            --output "benchmark/results/$result.json"
    fi
done