#!/usr/bin/env bash

mkdir -p datasets/order-based/large/
mkdir -p datasets/order-based/small/
mkdir -p datasets/stress-test/

datasets=("order-based-loose-dd" "order-based-tight-dd")

for config in "${datasets[@]}"; do
    echo -e "generating $config"
    ./build/ffs-dataset-generator -d "datasets/$config/large/" -n 100 --config "dataset-config/$config.json" --seed 0
    ./build/ffs-dataset-generator -d "datasets/$config/small/" -n 10 --config "dataset-config/$config.json" --seed 0
done

./build/ffs-dataset-generator -d "datasets/stress-test/$filename/" -n 5 --config "dataset-config/stress-test.json" --seed 0
