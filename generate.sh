#!/usr/bin/env bash

for config in dataset-config/*.json; do
    name=$(basename "$config" .json)
    echo -e "generating $name"
    for k in 1000; do
        echo -e "  with #jobs=$k"
        ./build/ffs-dataset-generator -d "datasets/$name/j-$k" -n 50 -j "$k" --config "$config" --seed 0
    done
done
