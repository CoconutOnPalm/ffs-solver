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
	
	int run();

private:

	sl::Schedule run_dispatch(const sl::FlexibleFlowShop& solver);
	void run_improvement(sl::Schedule& schedule);
};