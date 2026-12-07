# Flexible Flow Shop Scheduler

Solver for the flexible flow shop scheduling problem for the total weighted tardiness and makespan objectives.  
It solves the flexible flow shop instances described with 3-field notation as  
$FFc | r_{j}, s_{ij}, fmly | \theta_1 \sum w_jT_j + \theta_2 C_{max}$ 

This project is a part of my [engineering thesis](./Implementation%20of%20Selected%20Algorithms%20for%20the%20Flow%20Shop%20Scheduling%20Problem.pdf)

## Requirements

required:
 - `C++26` or higher
 - `cmake version ≥ 4.2`
 - `python 3.14+`

 Tested under `Ubuntu 26.04 LTS`

 dependencies:
  - [gtests](https://github.com/google/googletest)
  - [toml++](https://github.com/marzer/tomlplusplus)
  - [threadpool](https://github.com/bshoshany/thread-pool)
  - [nlohmann's json](https://github.com/nlohmann/json)

all are automatically fetched via `FetchContent`.

## Building

```sh
git clone https://github.com/CoconutOnPalm/ffs-solver.git
cd ffs-solver

# init schedulib submodule
git submodule init
git submodule update

cmake -S . -B build
cmake --build ./build/ -j `nproc`
```

Optionally, install it with
```sh
sudo cmake --install build
```

## Usage

### ffs-solver

```sh
$ ./build/ffs-solver --help
Usage: ffs-solver [--help] [--version] [--output-file VAR] [--result-file VAR] [--dispatch VAR...] [--improve VAR...] [--verbose] [--quiet] [-j VAR] [--debug] [--target VAR] [--optimize-dispatch-params] file

Positional arguments:
  file                        input file, could be any of: [".json", ".toml", ".yaml", ".yml"] 

Optional arguments:
  -h, --help                  shows help message and exits 
  -v, --version               prints version information and exits 
  -o, --output-file           schedule graph output filename 
  --result-file               JSON file containing the final benchmark metrics 
  -d, --dispatch              algorithm used for getting the initial solution
                              bpss [safety-factor] [K1] [K2] // the BPSS algorithm
                              rand [seed]                    // random order
                              erd                            // earliest release date first
                              edd                            // earliest due date first
                              wspt                           // weighted shortest processing time
                              wlpt                           // weighted longest processing time
 [nargs: 1 or more] [default: {"bpss"}]
  -i, --improve               heuristic improving the initial solution
                              none
                              local-search    neighborhood max-iterations stagnation-tolerance [depth] [tardiness weight] [makespan weight]
                              tabu-search     neighborhood max-iterations stagnation-tolerance tabu-size [depth] [tardiness weight] [makespan weight]
                              sim-annealing   neighborhood max-iterations stagnation-tolerance initial-T cooling-coeff [depth] [rng seed] [tardiness weight] [makespan weight]
 [nargs: 1 or more] [default: {"none"}]
  -V, --verbose               verbose stdout output: <initial  Cmax> <initial  T>
                                                     <improved Cmax> <improved T> 
  -q, --quiet                 don't print to stdout 
  -j                          number of threads: 0 = `nproc` [nargs=0..1] [default: 0]
  --debug                     enable debug logging 
  --target                    <twt,makespan>/'twt'/'cmax' format target weights, defaulted to total weighted tardiness objective (twt aka 1.0,0.0) [nargs=0..1] [default: "twt"]
  --optimize-dispatch-params  attempts to achieve minimal solution for a dispatching rule by tuning its parameters, if applicable (currently this option only works for -d bpss) 

Neighborhoods: CE3P, CET, CT, ECET, HN5, ICT, N5, adjacent, complete
```

#### Example: scheduling using dispatchin rules only
```sh
$ ffs-solver ./examples/pinedo.yaml -d edd
[info]: using 1 thread
[info]: target weights: TWT=0.99, Cmax=0.01
[info]: dispatching using edd
[info]: with parameters: 
[info]: done in 0.000460626s
initial makespan:  117
initial tardiness: 375.5
```

#### Example: complex scheduling with the auto-optimized BPSS algorithm, improved with tabu search:
```sh
$ ffs-solver ./examples/large-instance.yaml -d bpss -i tabu-search CT 100 10 7 0 --optimize-dispatch-params --target cmax -j `nproc`
[info]: using 24 threads
[info]: target weights: TWT=0.01, Cmax=0.99
[info]: optimizing dispatch parameters for bpss
[info]: optimized to K1=10.362623658624031, K2=1.0202206718998317 with cost improvement ~ 0.022
[info]: done in 1.54834s
[info]: dispatching using bpss
[info]: with parameters: safety-factor=2, K1=10.362624, K2=1.020221
[info]: done in 0.00331847s
initial makespan:  343821.6928032875
initial tardiness: 0
[info]: improving with tabu search
[info]: with parameters: neighborhood=CT, max iterations=100, stagnation tolerance=10, tabu size=7, depth=0, TW=0.01, CW=0.99
[info]: done in 0.747358s
[info]: # iterations:   12
[info]: # improvements: 2
improved makespan:  341974.81026066496
improved tardiness: 0
```

You can always use `--verbose`, `--quiet` in combination with `--result-file` to debloat the output.

### Visualizing with Gantt charts
The visualization pipeline uses Python to draw the Gantt charts. First, setup a Python virtual environment
```sh
python -m venv .venv
source .venv/bin/activate
pip install tools/gantt-chart/
```

Then, output the `.yaml` file containing your schedule
```sh
$ ffs-solver ./examples/pinedo.yaml -d wspt -q -o ./my-schedule.yaml
```
And visualize it by writing it to an image file
```sh
./tools/gantt-chart.py -i ./my-schedule.yaml -o ./my-schedule.svg
```

![](my-schedule.svg)

The visualization tool was vibed and has not been properly tested; it mainly serves the visualization purpose. Contributions improving it are welcome.

## Thesis reproduction steps

> [!WARNING]
> The current directory must be set to the project's root directory when executing scripts

> [!IMPORTANT]
> The original benchmarks were run on AMD Ryzen™ 9 3900X × 24, 32.0 GB of RAM under Ubuntu 26.04.1 LTS. The program has not been tested on any other Linux flavor or OS.

1. Complete the [build process](#building)
```sh
git submodule init
git submodule update

cmake -S . -B build
cmake --build ./build/ -j `nproc`
```
2. setup Python virtual environment and install the requirements
```sh
python -m venv .venv
source .venv/bin/activate
pip install -r benchmark/requirements.txt
```
3. Generate the datasets
```sh
./scripts/generate.sh
```
4. Run the experiments (takes approx. 18 hours on a high-end machine)
```sh
./scripts/run-all.sh
```
5. Convert the results to `.csv` files with `--correct-bpss` flag
```
./benchmark/export-results.py --correct-bpss --as-one
```
6. Plot the results
```sh
./benchmark/visualize.py --csv ./benchmark/results/csv/ --output-dir plots/ --format png
```
