#!/usr/bin/env bash

for config in dataset-config/*.json; do
    name=$(basename "$config" .json)
    echo -e "generating $name"
    for generator in R0 TI TP; do
        for k in 200; do
            echo -e "  with #jobs=$k"
            ./build/ffs-dataset-generator -d "datasets/$generator/$name/j-$k" -n 50 -j "$k" --config "$config" --generator "$generator" --seed 0
        done
    done
done
