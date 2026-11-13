#!/usr/bin/env bash

for config in dataset-config/*.json; do
    name=$(basename "$config" .json)
    echo -e "generating $name"
    for k in 100 200 400 600 800 1000; do
        echo -e "  with #jobs=$k"
        for dsf in 1.5 3.0 5.0; do
            ./build/ffs-dataset-generator -d "datasets/$name/j-$k/dsf-$dsf" -n 10 -j "$k" --config "$config" --seed 0 --dsf "$dsf"
        done
    done
done