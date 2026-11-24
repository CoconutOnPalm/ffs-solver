#!/usr/bin/env bash

CMAX_DIR="benchmark/results/dispatch-test/target-Cmax"
TWT_DIR="benchmark/results/dispatch-test/target-TWT"

for version in datasets/*; do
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
                        -Wno-improve \
                        -j `nproc`
                    ./benchmark/run-benchmark.py \
                        --dataset-dir "$dir" \
                        --output "$TWT_DIR/$dataset/$result.json" \
                        --target TWT \
                        -Wno-improve \
                        -j `nproc`
                else
                    echo -e "$dir not found"
                fi
            done
        else
            echo -e "$dataset is not a directory"
        fi
    done
done
