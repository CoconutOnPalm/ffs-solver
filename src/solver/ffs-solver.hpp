#pragma once

#include <schedulib/schedulib.hpp>


class FFSSolver {
private:

	std::filesystem::path m_filename;
	std::filesystem::path m_out_filename;
	std::filesystem::path m_result_filename;
	std::string m_initial_algorithm {"bpss"};
	std::string m_improvement_heuristic {"local-search"};
	size_t m_max_iterations {10'000};
	sl::Neighborhood m_neighborhood {sl::Neighborhood::N5};

	std::unique_ptr<sl::FlexibleFlowShop> m_ffs;

public:

	FFSSolver(const int argc, const char* const argv[]);
	~FFSSolver() = default;
	
	void run();

private:

	sl::FlexibleFlowShop parse_args(const int argc, const char* const argv[]);

};