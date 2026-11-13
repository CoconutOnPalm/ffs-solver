#!/usr/bin/env bash

mkdir -p benchmark/results

CMAX_DIR="benchmark/results/improve-test/target-Cmax"
TWT_DIR="benchmark/results/improve-test/target-TWT"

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
                            -Wno-improve-local-search \
                            -Wno-neighborhoods-adjacent \
                            -j `nproc`
                        ./benchmark/run-benchmark.py \
                            --dataset-dir "$dir" \
                            --output "$TWT_DIR/$dataset/$result.json" \
                            -Wno-improve-local-search \
                            -Wno-neighborhoods-adjacent \
                            -j `nproc`
                    else
                        echo -e "$dir is not a directory"
                    fi
            else
                echo -e "$jdir is not a directory"
            fi
        done
    else
        echo -e "$dataset is not a directory"
    fi
done

# for dataset in datasets/*; do
#     echo -e "calculating $dataset"
#     if [ -d "$dataset" ]; then
#         dir="$dataset/100"
#         if [ -d "$dir" ]; then
#             result="${dir//\//-}"
#             ./benchmark/run-benchmark.py \
#                 --dataset-dir "$dir" \
#                 --output "$CMAX_DIR/$dataset/$result.json" \
#                 -j `nproc`
#             ./benchmark/run-benchmark.py \
#                 --dataset-dir "$dir" \
#                 --output "$TWT_DIR/$dataset/$result.json" \
#                 -j `nproc`
#         else
#             echo -e "$dir not found"
#         fi
#     else
#         echo -e "$dataset is not a directory"
#     fi
# done

