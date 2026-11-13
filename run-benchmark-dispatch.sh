#!/usr/bin/env bash

mkdir -p benchmark/results

CMAX_DIR="benchmark/results/dispatch-test/target-Cmax"
TWT_DIR="benchmark/results/dispatch-test/target-TWT"

for dataset in datasets/*; do
    echo -e "calculating $dataset"
    if [ -d "$dataset" ]; then
        for jdir in $dataset/*; do
            if [ -d "$jdir" ]; then
                for dir in $jdir/*; do
                    if [ -d "$dir" ]; then
                        result="${dir//\//-}"
                        ./benchmark/run-benchmark.py \
                            --dataset-dir "$dir" \
                            --output "$CMAX_DIR/$dataset/$result.json" \
                            -Wno-improve \
                            -j `nproc`
                        ./benchmark/run-benchmark.py \
                            --dataset-dir "$dir" \
                            --output "$TWT_DIR/$dataset/$result.json" \
                            -Wno-improve \
                            -j `nproc`
                    else
                        echo -e "$dir not found"
                    fi
                done
            else
                echo -e "$jdir not found"
            fi
        done
    else
        echo -e "$dataset is not a directory"
    fi
done
