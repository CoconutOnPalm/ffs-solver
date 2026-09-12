#pragma once

#include <argparse/argparse.hpp>

#include "../macros.hpp"


class Program
{
private:

	std::filesystem::path m_file;

public:

	Program() = default;
	~Program() = default;

	void parse_args(const int argc, const char* const argv[]);
};

