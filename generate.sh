#!/usr/bin/env bash

mkdir -p datasets/order-based/
mkdir -p datasets/stress-test/

datasets=("order-based-loose-dd" "order-based-tight-dd")

for config in "${datasets[@]}"; do
    echo -e "generating $config"
    for k in 100 200 400 600 800 1000 2000; do
        echo -e "  with #jobs=$k"
        ./build/ffs-dataset-generator -d "datasets/$config/" -n 10 -j "$k" --config "dataset-config/$config.json" --seed 0
    done
done

./build/ffs-dataset-generator -d "datasets/stress-test" -n 5 --config "dataset-config/stress-test.json" --seed 0
