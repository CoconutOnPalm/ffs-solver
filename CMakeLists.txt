cmake_minimum_required(VERSION 4.2)

project(ffs-solver)

include(FetchContent)

SET(CMAKE_CXX_STANDARD 23)
SET(FLAGS -O3)


set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

find_package (Git)
if (GIT_FOUND)
      message("git found: ${GIT_EXECUTABLE} in version ${GIT_VERSION_STRING}")
endif (GIT_FOUND)
execute_process(
    COMMAND ${GIT_EXECUTABLE} describe --tags --always
    OUTPUT_VARIABLE GIT_TAG
    OUTPUT_STRIP_TRAILING_WHITESPACE
)

add_subdirectory(schedulib)

file(GLOB_RECURSE FFS_SOLVER_SRC src/solver/*.cpp)
file(GLOB_RECURSE FFS_DATASET_GENERATOR_SRC src/ffs-dataset-generator/*.cpp)

FetchContent_Declare (
   argparse
   GIT_REPOSITORY https://github.com/p-ranav/argparse.git
   GIT_TAG v3.2
)

FetchContent_Declare (
   nlohmann_json
   GIT_REPOSITORY https://github.com/nlohmann/json.git
   GIT_TAG v3.12.0
)

FetchContent_MakeAvailable(argparse nlohmann_json)

add_executable(ffs-solver ${FFS_SOLVER_SRC})
target_compile_options(ffs-solver PRIVATE ${FLAGS})
target_link_libraries(ffs-solver PRIVATE stdc++exp schedulib argparse nlohmann_json::nlohmann_json)
target_compile_definitions(ffs-solver PUBLIC SOLVER_VERSION="${GIT_TAG}")

add_executable(ffs-dataset-generator ${FFS_DATASET_GENERATOR_SRC})
target_compile_options(ffs-dataset-generator PRIVATE ${FLAGS})
target_link_libraries(ffs-dataset-generator PRIVATE stdc++exp schedulib argparse nlohmann_json::nlohmann_json)

install(TARGETS ffs-solver RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR})
