#!/usr/bin/env bash

mkdir -p benchmark/results

datasets=("order-based-loose-dd" "order-based-tight-dd")
CMAX_DIR="benchmark/results/dispatch-test/target-Cmax"
TWT_DIR="benchmark/results/dispatch-test/target-TWT"

for dataset in "${datasets[@]}"; do
    echo -e "calculating $dataset"
    for dir in datasets/$dataset/large/*; do
        if [ -d "$dir" ]; then
            result="${dir//\//-}"
            for size in "small" "large"; do
                ./benchmark/run-benchmark.py \
                    --dataset-dir "$dir" \
                    --output "$CMAX_DIR/$dataset/$size/$result.json" \
                    -Wno-improve \
                    -j `nproc`
                ./benchmark/run-benchmark.py \
                    --dataset-dir "$dir" \
                    --output "$TWT_DIR/$dataset/$size/$result.json" \
                    -Wno-improve \
                    -j `nproc`
            done
        else
            echo -e "$dir not found"
        fi
    done
done

echo -e "calculating stress-test"
for dir in datasets/stress-test/*; do
    if [ -d "$dir" ]; then
        result="${dir//\//-}"
        ./benchmark/run-benchmark.py \
            --dataset-dir "$dir" \
            --output "$CMAX_DIR/stress-test/$result.json" \
            -Wno-improve \
            -j `nproc`
        ./benchmark/run-benchmark.py \
            --dataset-dir "$dir" \
            --output "$TWT_DIR/stress-test/$result.json" \
            -Wno-improve \
            -j `nproc`
    else
        echo -e "$dir not found"
    fi
done
# ./benchmark/run-benchmark.py \
#     --dataset-dir datasets/stress-test \
#     --output "$CMAX_DIR/stress-test.json" \
#     -Wno-improve \
#     -j `nproc`
# ./benchmark/run-benchmark.py \
#     --dataset-dir datasets/stress-test \
#     --output "$TWT_DIR/stress-test.json" \
#     -Wno-improve \
#     -j `nproc`
