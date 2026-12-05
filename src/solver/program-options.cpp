#include "program-options.hpp"

#include "../utils.hpp"

using namespace std::literals::string_view_literals;

void ProgramOptions::dispatching_rule(const std::vector<std::string>& args) {
	if (args.empty()) {
		throw std::runtime_error("-d/--dispatch: no arguments provided");
	}
	const std::string& rule = args[0];
	const auto it = dispatch_map.find(rule);
	if (it == dispatch_map.end()) {
		throw std::runtime_error(std::format("-d/--dispatch: invalid rule '{}'", rule));
	}
	m_dispatch_rule = it->second(args | std::views::drop(1));
}

void ProgramOptions::improvement_heuristic(const std::vector<std::string>& args) {
	if (args.empty()) {
		throw std::runtime_error("-i/--improve: no arguments provided");
	}
	const std::string& heuristic = args[0];
	const auto it = heuristic_map.find(heuristic);
	if (it == heuristic_map.end()) {
		throw std::runtime_error(std::format("-i/--improve: invalid heuristic '{}'", heuristic));
	}
	m_improvement_heuristic = it->second(args | std::views::drop(1), m_target);
}

void ProgramOptions::target(const std::string_view name_or_weights) {
	const auto print_error_msg = [name_or_weights]() -> void {
		FFS_ERROR("Invalid target weight format: '{}'", name_or_weights);
		FFS_INFO("target option examples:");
		FFS_INFO("  --target twt");
		FFS_INFO("  --target cmax");
		FFS_INFO("  --target 0.9,0.1");
		FFS_WARNING("defaulting to --target twt");
	};
	if (equal_lowercase(name_or_weights, "twt")) {
		// when twt is at minimum, try to improve makespan too
		m_target = TargetWeights{.twt = 0.99, .cmax = 0.01};
	} else if (equal_lowercase(name_or_weights, "cmax")) {
		// when makespan is at minimum, try to improve twt too
		m_target = TargetWeights{.twt = 0.01, .cmax = 0.99};
	} else {
		const auto params = std::views::split(name_or_weights, ","sv) 
			| std::views::transform([](auto arg) { return std::string(arg.begin(), arg.end()); })
			| std::ranges::to<std::vector>();
		if (params.size() != 2) {
			print_error_msg();
			return;
		}
		const auto twt = from_string<double>(params[0]);
		const auto cmax = from_string<double>(params[1]);
		if (!twt || !cmax) {
			print_error_msg();
			return;
		}
		m_target = TargetWeights{.twt = twt, .cmax = cmax};
	}
}
