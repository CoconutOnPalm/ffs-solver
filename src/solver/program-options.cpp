#include "program-options.hpp"

void ProgramOptions::dispatching_rule(const std::span<const std::string> args) {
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

void ProgramOptions::improvement_heuristic(const std::span<const std::string> args) {
	if (args.empty()) {
		throw std::runtime_error("-i/--improve: no arguments provided");
	}
	const std::string& heuristic = args[0];
	const auto it = heuristic_map.find(heuristic);
	if (it == heuristic_map.end()) {
		throw std::runtime_error(std::format("-i/--improve: invalid heuristic '{}'", heuristic));
	}
	m_improvement_heuristic = it->second(args | std::views::drop(1));
}
