#pragma once

#include <schedulib/schedulib.hpp>

#include "program-options.hpp"


class ArgParser {
private:

	ProgramOptions m_options;

public:

	ArgParser() = default;
	~ArgParser() = default;

	const ProgramOptions& parse(const int argc, const char* const argv[]);
	ProgramOptions options() { return std::move(m_options); };
};