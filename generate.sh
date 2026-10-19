#!/usr/bin/env bash

mkdir -p datasets/order-based/large/
mkdir -p datasets/order-based/small/
mkdir -p datasets/simple/large/
mkdir -p datasets/simple/small/

for file in dataset-config/*.json; do
    echo "$file"
    if [ -f "$file" ]; then
        filename=$(basename -- "$file")
        filename="${filename%.*}"

        ./build/ffs-dataset-generator -d "datasets/order-based/large/$filename/" -n 100 --config "$file" --seed 0
        ./build/ffs-dataset-generator -d "datasets/order-based/small/$filename/" -n 10 --config "$file" --seed 0
        ./build/ffs-dataset-generator -d "datasets/simple/large/$filename/" -n 100 --config "$file" --seed 0 -g simple
        ./build/ffs-dataset-generator -d "datasets/simple/small/$filename/" -n 10 --config "$file" --seed 0 -g simple
    fi
done
