cmake_minimum_required(VERSION 4.2)

project(ffs-solver)

include(FetchContent)

SET(CMAKE_CXX_STANDARD 23)
SET(FLAGS -ggdb3)

add_subdirectory(schedulib)

file(GLOB_RECURSE FFS_SOLVER_SRC src/solver/*.cpp)
file(GLOB_RECURSE FFS_DATASET_GENERATOR_SRC src/ffs-dataset-generator/*.cpp)

FetchContent_Declare (
   argparse
   GIT_REPOSITORY https://github.com/p-ranav/argparse.git
)

FetchContent_Declare (
   nlohmann_json
   GIT_REPOSITORY https://github.com/nlohmann/json.git
)

FetchContent_MakeAvailable(argparse nlohmann_json)

add_executable(ffs-solver ${FFS_SOLVER_SRC})
target_compile_options(ffs-solver PRIVATE ${FLAGS})
target_link_libraries(ffs-solver PRIVATE stdc++exp schedulib_dbg argparse nlohmann_json::nlohmann_json)

add_executable(ffs-dataset-generator ${FFS_DATASET_GENERATOR_SRC})
target_compile_options(ffs-dataset-generator PRIVATE ${FLAGS})
target_link_libraries(ffs-dataset-generator PRIVATE stdc++exp schedulib argparse nlohmann_json::nlohmann_json)
