#pragma once

#include <schedulib/schedulib.hpp>


class FFSSolver {
private:

	std::string m_initial_algorithm;
	std::string m_improvement_heuristic;

	std::unique_ptr<sl::FlexibleFlowShop> m_ffs;

public:

	FFSSolver(const int argc, const char* const argv[]);
	~FFSSolver() = default;
	
	void run();

private:

	sl::FlexibleFlowShop parse_args(const int argc, const char* const argv[]);

};