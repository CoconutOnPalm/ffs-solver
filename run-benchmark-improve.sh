#!/usr/bin/env bash

CMAX_DIR="benchmark/results/improve-test/target-Cmax"
TWT_DIR="benchmark/results/improve-test/target-TWT"

version="datasets/r0"
for dataset in $version/*; do
    echo -e "calculating $dataset"
    if [ -d "$dataset" ]; then
        for dir in $dataset/*; do
            if [ -d "$dir" ]; then
                result="${dir//\//-}"
                ./benchmark/run-benchmark.py \
                    --dataset-dir "$dir" \
                    --output "$CMAX_DIR/$dataset/$result.json" \
                    --target Cmax \
                    -Wno-improve-local-search \
                    -Wno-neighborhoods-adjacent \
                    -j `nproc`
                ./benchmark/run-benchmark.py \
                    --dataset-dir "$dir" \
                    --output "$TWT_DIR/$dataset/$result.json" \
                    --target TWT \
                    -Wno-improve-local-search \
                    -Wno-neighborhoods-adjacent \
                    -j `nproc`
            else
                echo -e "$dir is not a directory"
            fi
        done
    else
        echo -e "$dataset is not a directory"
    fi
done