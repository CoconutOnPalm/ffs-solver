#!/usr/bin/env bash

CMAX_DIR="benchmark/results/dispatch-test/target-Cmax"
TWT_DIR="benchmark/results/dispatch-test/target-TWT"

for dataset in datasets/*; do
    for category in $dataset/*; do
        echo -e "calculating $category"
        if [ -d "$category" ]; then
            for dir in $category/*; do
                if [ -d "$dir" ]; then
                    result="${dir//\//-}"
                    ./benchmark/run-benchmark.py \
                        --dataset-dir "$dir" \
                        --output "$CMAX_DIR/$category/$result.json" \
                        --target Cmax \
                        -Wno-improve \
                        -j `nproc`
                    ./benchmark/run-benchmark.py \
                        --dataset-dir "$dir" \
                        --output "$TWT_DIR/$category/$result.json" \
                        --target TWT \
                        -Wno-improve \
                        -j `nproc`
                else
                    echo -e "$dir not found"
                fi
            done
        else
            echo -e "$category is not a directory"
        fi
    done
done

# for dataset in datasets/*; do
#     category="detail-only"
#     echo -e "calculating $category"
#     if [ -d "$category" ]; then
#         for dir in $category/*; do
#             if [ -d "$dir" ]; then
#                 result="${dir//\//-}"
#                 ./benchmark/run-benchmark.py \
#                     --dataset-dir "$dir" \
#                     --output "$CMAX_DIR/$category/$result.json" \
#                     --target Cmax \
#                     -Wno-improve \
#                     -j `nproc`
#                 ./benchmark/run-benchmark.py \
#                     --dataset-dir "$dir" \
#                     --output "$TWT_DIR/$category/$result.json" \
#                     --target TWT \
#                     -Wno-improve \
#                     -j `nproc`
#             else
#                 echo -e "$dir not found"
#             fi
#         done
#     else
#         echo -e "$category is not a directory"
#     fi
# done
