#!/bin/sh
./benchmark/run-benchmark.py \
    --dataset-dir ffs-small-dataset \
    --output benchmark/small-dataset-output/results.json

./benchmark/visualize.py \
    --results benchmark/small-dataset-output/results.json \
    --output-dir benchmark/small-dataset-output/charts/ \
    --makespan-weight 0.5 \
    --tardiness-weight 0.5