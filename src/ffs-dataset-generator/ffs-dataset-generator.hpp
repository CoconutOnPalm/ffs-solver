#pragma once

#include <random>
#include <nlohmann/json.hpp>

#include "../macros.hpp"
#include "../utils.hpp"
#include "program-options.hpp"


class FFSDatasetGenerator {
private:
	ProgramOptions m_options;

public:
	FFSDatasetGenerator(const ProgramOptions& options);
	int run();
};