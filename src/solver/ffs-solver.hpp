#pragma once

#include <schedulib/schedulib.hpp>

#include "program-options.hpp"

class FFSSolver {
private:

	ProgramOptions m_options;

	std::unique_ptr<sl::FlexibleFlowShop> m_ffs;

public:

	FFSSolver(ProgramOptions&& options);
	~FFSSolver() = default;
	
	void run();
};