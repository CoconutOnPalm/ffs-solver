#include "ffs-solver.hpp"

#include <array>
#include <argparse/argparse.hpp>
#include <fstream>
#include <nlohmann/json.hpp>

#include "arg-parser.hpp"
#include "../macros.hpp"
#include "../utils.hpp"

FFSSolver::FFSSolver(ProgramOptions&& options) 
	: m_options(std::move(options)) {
	if (m_options.quiet()) {
		FFS_LOG_LEVEL(LogLevel::Error);
	} else if (m_options.verbose()) {
		FFS_LOG_LEVEL(LogLevel::Warning);
	} else {
		FFS_LOG_LEVEL(LogLevel::Info);
	}
}

int FFSSolver::run() {
	const auto solver_exp = sl::load_from_file(m_options.input_file());
	if (!solver_exp) {
		FFS_ERROR("Could not create solver: {}", solver_exp.error().message());
		return 1;
	}
	const sl::FlexibleFlowShop solver = std::move(solver_exp.value());

	FFS_INFO("target weights: TWT={}, Cmax={}", m_options.target().twt, m_options.target().cmax);
	sl::Schedule schedule = run_dispatch(solver);
	const double initial_makespan = schedule.makespan();
	const double initial_tardiness = schedule.tardiness();
	
	run_improvement(schedule);
	const double improved_makespan = schedule.makespan();
	const double improved_tardiness = schedule.tardiness();
	
	if (m_options.benchmark_results()) {
		const nlohmann::json result = {
			{"input_file", m_options.input_file()},
			{"dispatch algorithm", m_options.dispatching_rule()->name()},
			{"improve algorithm", m_options.improvement_heuristic()->name()},
			{"dispatch setup", m_options.dispatching_rule()->param_string()},
			{"improve setup", m_options.improvement_heuristic()->param_string()},
			{"initial_makespan", initial_makespan},
			{"initial_tardiness", initial_tardiness},
			{"improved makespan", improved_makespan},
			{"improved tardiness", improved_tardiness}
		};
		std::ofstream ofstr(*m_options.benchmark_results());
		std::println(ofstr, "{}", result.dump(4));
	}
		
	if (m_options.output_file()) {
		schedule.dump_to_file(m_options.output_file().value());
	}

	return 0;
}

sl::Schedule FFSSolver::run_dispatch(const sl::FlexibleFlowShop& solver) {
	DispatchBase* const dispatch = m_options.dispatching_rule();
	FFS_ASSERT(dispatch);
	if ((dispatch->opt_argc() > 0 && m_options.optimize_dispatch_params())) {
		FFS_INFO("optimizing dispatch parameters for {}", dispatch->name());
		Timer opt_timer;
		dispatch->optimize_params(solver, m_options.target().twt, m_options.target().cmax);
		const auto optimization_time = opt_timer.stop();
		FFS_INFO("done in {}", optimization_time);
	}
	FFS_INFO("dispatching using {}", dispatch->name());
	FFS_INFO("with parameters: {}", dispatch->param_string());
	Timer timer;
	sl::Schedule schedule = dispatch->dispatch(solver);
	const auto dispatch_time = timer.stop();
	FFS_INFO("done in {}", dispatch_time);
	if (!m_options.quiet()) {
		if (m_options.verbose()) {
			std::println("{} {}", schedule.makespan(), schedule.tardiness());
		} else {
			std::println("initial makespan:  {}", schedule.makespan());
			std::println("initial tardiness: {}", schedule.tardiness());
		}
	}
	return schedule;
}

void FFSSolver::run_improvement(sl::Schedule& schedule) {
	if (dynamic_cast<const NoImprovement*>(m_options.improvement_heuristic())) {
		return;
	}
	Timer timer;
	FFS_INFO("improving with {}", m_options.improvement_heuristic()->name());
	FFS_INFO("with parameters: {}", m_options.improvement_heuristic()->param_string());
	const sl::ImprovementDiagnostics diagnostics = m_options.improvement_heuristic()->improve(schedule);
	const auto improvement_time = timer.stop();
	FFS_INFO("done in {}", improvement_time);
	if (diagnostics.ok) {
		FFS_INFO("# iterations:   {}", diagnostics.iterations);
		FFS_INFO("# improvements: {}", diagnostics.improvement_count);
	} else {
		FFS_WARNING("{} did not finish successfully", m_options.improvement_heuristic()->name());
	}
	if (!m_options.quiet()) {
		if (m_options.verbose()) {
			std::println("{} {}", schedule.makespan(), schedule.tardiness());
		} else {
			std::println("improved makespan:  {}", schedule.makespan());
			std::println("improved tardiness: {}", schedule.tardiness());
		}
	}
}
