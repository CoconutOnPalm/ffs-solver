cmake_minimum_required(VERSION 3.31)

project(ffs-solver)

SET(CMAKE_CXX_STANDARD 23)
SET(FLAGS -ggdb3)

add_subdirectory(schedulib)

file(GLOB_RECURSE FFS_SOLVER_SRC src/solver/*.cpp)

FetchContent_Declare (
   argparse
   GIT_REPOSITORY https://github.com/p-ranav/argparse.git
)

FetchContent_MakeAvailable(argparse)

add_executable(ffs-solver ${FFS_SOLVER_SRC})
target_compile_options(ffs-solver PRIVATE ${FLAGS})
target_link_libraries(ffs-solver PRIVATE stdc++exp schedulib argparse)
