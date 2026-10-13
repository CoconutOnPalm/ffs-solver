#include "ffs-solver.hpp"

#include <array>
#include <argparse/argparse.hpp>
#include <fstream>
#include <nlohmann/json.hpp>

#include "arg-parser.hpp"
#include "../macros.hpp"


FFSSolver::FFSSolver(ProgramOptions&& options) 
	: m_options(std::move(options)) {
	if (m_options.verbose()) {
		FFS_LOG_LEVEL(::_internal::LogLevel::Warning);
	} else {
		FFS_LOG_LEVEL(::_internal::LogLevel::Info);
	}
}

void FFSSolver::run() {
	const auto solver_exp = sl::load_from_file(m_options.input_file());
	if (!solver_exp) {
		FFS_ERROR("Could not create solver: {}", solver_exp.error().message());
		return;
	}
	const sl::FlexibleFlowShop solver = std::move(solver_exp.value());
	sl::Schedule schedule = m_options.dispatching_rule()->dispatch();
	
	const nlohmann::json result = {
		{"input_file", m_options.input_file()},
		{"dispatch algorithm", m_options.dispatching_rule()->name()},
		{"improve algorithm", m_options.improvement_heuristic()->name()},
		{"dispatch setup", m_options.dispatching_rule()->param_string()},
		{"improve setup", m_options.improvement_heuristic()->param_string()},
		{"initial_makespan", initial_makespan},
		{"initial_tardiness", initial_tardiness},
		{"makespan", schedule.makespan()},
		{"tardiness", schedule.tardiness()}
	};
}
