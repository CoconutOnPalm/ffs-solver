#!/usr/bin/env bash

mkdir -p benchmark/results

datasets=("order-based-loose-dd" "order-based-tight-dd")

for dataset in "${datasets[@]}"; do
    echo -e "calculating $dataset"
    for dir in datasets/$dataset/small/*; do
        if [ -d "$dir" ]; then
            result="${dir//\//-}"
            ./benchmark/run-benchmark.py \
                --dataset-dir "$dir" \
                --output "benchmark/results/$dataset/small/$result.json" \
                -Wno-improve-local-search \
                -Wno-neighborhoods-adjacent \
                -j `nproc`
        else
            echo -e "$dir not found"
        fi
    done
done

echo -e "calculating stress test"
./benchmark/run-benchmark.py \
    --dataset-dir datasets/stress-test \
    --output benchmark/results/stress-test.json \
    -Wno-neighborhoods-adjacent \
    -Wno-improve-local-search \
    -j `nproc`
