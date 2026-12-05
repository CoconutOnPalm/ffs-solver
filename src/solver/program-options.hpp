#pragma once

#include <optional>

#include "dispatching.hpp"
#include "heuristics.hpp"



class ProgramOptions {
private:

	const std::map<std::string, std::function<std::unique_ptr<DispatchBase>(const std::span<const std::string>)>> dispatch_map = {
		{ "bpss", [](const std::span<const std::string> args) { return std::make_unique<BPSS>(args); } },
		{ "rand", [](const std::span<const std::string> args) { return std::make_unique<RandomOrder>(args); } },
		{ "erd",  [](const std::span<const std::string> args) { return std::make_unique<ERD>(args); } },
		{ "edd",  [](const std::span<const std::string> args) { return std::make_unique<EDD>(args); } },
		{ "wspt", [](const std::span<const std::string> args) { return std::make_unique<WSPT>(args); } },
		{ "wlpt", [](const std::span<const std::string> args) { return std::make_unique<WLPT>(args); } },
	};

	const std::map<std::string, std::function<std::unique_ptr<HeuristicBase>(const std::span<const std::string>, const TargetWeights&)>> heuristic_map = {
		{ "none", 			[](const std::span<const std::string> args, const TargetWeights& w) { return std::make_unique<NoImprovement>(args, w); } },
		{ "local-search", 	[](const std::span<const std::string> args, const TargetWeights& w) { return std::make_unique<LocalSearch>(args, w); } },
		{ "tabu-search", 	[](const std::span<const std::string> args, const TargetWeights& w) { return std::make_unique<TabuSearch>(args, w); } },
		{ "sim-annealing",  [](const std::span<const std::string> args, const TargetWeights& w) { return std::make_unique<SimulatedAnnealing>(args, w); } },
	};

	std::filesystem::path m_input_file;
	std::optional<std::filesystem::path> m_output_file;
	std::optional<std::filesystem::path> m_benchmark_results_file;
	std::unique_ptr<DispatchBase> m_dispatch_rule;
	std::unique_ptr<HeuristicBase> m_improvement_heuristic;
	TargetWeights m_target;
	bool m_verbose{false};
	bool m_quiet{false};
	bool m_optimize_dispatch_params{false};

public:

	ProgramOptions() = default;
	~ProgramOptions() = default;
	ProgramOptions(const ProgramOptions&) = delete;
	ProgramOptions(ProgramOptions&&) = default;

	void input_file(std::filesystem::path&& input_file) { m_input_file = std::move(input_file); }
	const std::filesystem::path& input_file() const { return m_input_file; }

	void output_file(std::optional<std::filesystem::path> output_file) { m_output_file = output_file; }
	const std::optional<std::filesystem::path> output_file() const { return m_output_file; }

	void benchmark_results(std::optional<std::filesystem::path> benchmark_results_file) { m_benchmark_results_file = std::move(benchmark_results_file); }
	const std::optional<std::filesystem::path> benchmark_results() const { return m_benchmark_results_file; }

	void dispatching_rule(const std::vector<std::string>& args);
	DispatchBase* dispatching_rule() const { return m_dispatch_rule.get(); }

	void improvement_heuristic(const std::vector<std::string>& args);
	const HeuristicBase* improvement_heuristic() const { return m_improvement_heuristic.get(); }

	void target(const std::string_view name_or_weights);
	const TargetWeights& target() const { return m_target; }

	void verbose(const bool flag) { m_verbose = flag; }
	bool verbose() const { return m_verbose; }

	void quiet(const bool flag) { m_quiet = flag; }
	bool quiet() const { return m_quiet; }

	void optimize_dispatch_params(const bool flag) { m_optimize_dispatch_params = flag; }
	bool optimize_dispatch_params() const { return m_optimize_dispatch_params; }
};