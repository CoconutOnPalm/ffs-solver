#pragma once

#include "program-options.hpp"


class FFSDatasetGenerator {
	ProgramOptions m_options;

public:
	FFSDatasetGenerator(const ProgramOptions& options);
	int run();
};
