#pragma once

#include <schedulib/schedulib.hpp>

#include "../utils.hpp"

struct TargetWeights {
	double twt{1.0};
	double cmax{0.0};
};

class HeuristicBase {
private:
	const std::string m_name;
protected:
	std::string m_param_string;
public:
	const inline static std::map<std::string, sl::Neighborhood> neighborhood_map = {
		{"complete", sl::Neighborhood::Complete},
		{"CT", sl::Neighborhood::CT},
		{"N5", sl::Neighborhood::N5},
		{"CET", sl::Neighborhood::CET}, // = N5
		{"ECET", sl::Neighborhood::ECET},
		{"ICT", sl::Neighborhood::ICT},
		{"CE3P", sl::Neighborhood::CE3P},
		{"HN5", sl::Neighborhood::HybridN5},
		{"adjacent", sl::Neighborhood::Adjacent},
	};

	HeuristicBase(const std::string_view name) : m_name{name} {}
	virtual ~HeuristicBase() = default;

	virtual sl::ImprovementDiagnostics improve(sl::Schedule& schedule) const = 0;
	// only count additional arguments that must be provide via args
	constexpr virtual size_t argc() const { return 0; }
	constexpr virtual size_t opt_argc() const { return 0; }

	const std::string& name() const { return m_name; }
	const std::string& param_string() const { return m_param_string; }

protected:
	sl::Neighborhood get_neighborhood(const std::string& n) {
		const auto it = neighborhood_map.find(n);
		if (it == neighborhood_map.end()) {
			throw std::runtime_error(std::format("Neighborhood not found: {}", n)); 
		}
		return it->second;
	}
};

class NoImprovement : public HeuristicBase {
public:
	NoImprovement(const std::span<const std::string>, const TargetWeights&) : HeuristicBase{"none"} {};
	virtual ~NoImprovement() = default;
	virtual sl::ImprovementDiagnostics improve(sl::Schedule& schedule) const override {
		return sl::ImprovementDiagnostics {
			.ok = true,
			.improvement_count = 0,
			.iterations = 0,
		};
	}
	constexpr virtual size_t argc() const override { return 0; }
	constexpr virtual size_t opt_argc() const override { return 0; }

	constexpr static std::string_view description() {
		return "none";
	}
};

class LocalSearch : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
	size_t m_depth{0};
public:
	// args: neighborhood, max iterations, stagnation tolerance, [tardiness w], [makespan w]
	LocalSearch(const std::span<const std::string> args, const TargetWeights& target_w)
		: HeuristicBase{"local search"} {
		if (args.size() < argc() || args.size() > argc() + opt_argc()) {	
			throw std::runtime_error(std::format("local search: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		m_neighborhood = get_neighborhood(args[0]);
		m_max_iterations = from_string<size_t>(args[1]);
		m_stagnation_tolerance = from_string<size_t>(args[2]);
		if (args.size() >= 4) {
			m_depth = from_string<size_t>(args[3]);
		}
		m_tardiness_weight = target_w.twt;
		m_makespan_weight = target_w.cmax;
		// override if present
		if (args.size() >= 5) {
			m_tardiness_weight = from_string<double>(args[4]);
		}
		if (args.size() >= 6) {
			m_makespan_weight = from_string<double>(args[5]);
		}
		m_param_string = std::format(
			"neighborhood={}, max iterations={}, stagnation tolerance={}, depth={}, TW={}, CW={}", 
			m_neighborhood, 
			m_max_iterations, 
			m_stagnation_tolerance, 
			m_depth, 
			m_tardiness_weight, 
			m_makespan_weight
		);
	}
	virtual ~LocalSearch() = default;
	virtual sl::ImprovementDiagnostics improve(sl::Schedule& schedule) const override {
		return schedule.local_search(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_depth, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 3; }
	constexpr virtual size_t opt_argc() const override { return 3; }

	constexpr static std::string_view description() {
		return "local-search    neighborhood max-iterations stagnation-tolerance [depth] [tardiness weight] [makespan weight]";
	}
};

class TabuSearch : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	size_t m_tabu_size;
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
	size_t m_depth;
public:
	// args: neighborhood, max iterations, stagnation tolerance, tabu size, [tardiness w], [makespan w]
	TabuSearch(const std::span<const std::string> args, const TargetWeights& target_w)
		: HeuristicBase{"tabu search"} {
		if (args.size() < argc() || args.size() > argc() + opt_argc()) {	
			throw std::runtime_error(std::format("tabu search: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		m_neighborhood = get_neighborhood(args[0]);
		m_max_iterations = from_string<size_t>(args[1]);
		m_stagnation_tolerance = from_string<size_t>(args[2]);
		m_tabu_size = from_string<size_t>(args[3]);
		if (args.size() >= 5) {
			m_depth = from_string<size_t>(args[4]);
		}
		m_tardiness_weight = target_w.twt;
		m_makespan_weight = target_w.cmax;
		// override if present
		if (args.size() >= 6) {
			m_tardiness_weight = from_string<double>(args[5]);
		}
		if (args.size() >= 7) {
			m_makespan_weight = from_string<double>(args[6]);
		}
		m_param_string = std::format(
			"neighborhood={}, max iterations={}, stagnation tolerance={}, tabu size={}, depth={}, TW={}, CW={}", 
			m_neighborhood, 
			m_max_iterations, 
			m_stagnation_tolerance, 
			m_tabu_size, 
			m_depth, 
			m_tardiness_weight, 
			m_makespan_weight
		);
	}
	virtual ~TabuSearch() = default;
	virtual sl::ImprovementDiagnostics improve(sl::Schedule& schedule) const override {
		return schedule.tabu_search(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tabu_size, m_depth, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 4; }
	constexpr virtual size_t opt_argc() const override { return 3; }

	constexpr static std::string_view description() {
		return "tabu-search     neighborhood max-iterations stagnation-tolerance tabu-size [depth] [tardiness weight] [makespan weight]";
	}
};

class SimulatedAnnealing : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	double m_initial_temperature;
	double m_cooling_coefficient;
	uint64_t m_rng_seed{0};
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
	size_t m_depth{0};
public:
	// args: neighborhood, max iterations, stagnation tolerance, initial temperature, cooling coefficient, [rng seed], [tardiness w], [makespan w]
	SimulatedAnnealing(const std::span<const std::string> args, const TargetWeights& target_w)
		: HeuristicBase{"simulated annealing"} {
		if (args.size() < argc() || args.size() > argc() + opt_argc()) {	
			throw std::runtime_error(std::format("simulated annealing: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		m_neighborhood = get_neighborhood(args[0]);
		m_max_iterations = from_string<size_t>(args[1]);
		m_stagnation_tolerance = from_string<size_t>(args[2]);
		m_initial_temperature = from_string<double>(args[3]);
		m_cooling_coefficient = from_string<double>(args[4]);
		if (args.size() >= 6) {
			m_depth = from_string<double>(args[5]);
		}
		if (args.size() >= 7) {
			m_rng_seed = from_string<uint64_t>(args[6]);
		}
		m_tardiness_weight = target_w.twt;
		m_makespan_weight = target_w.cmax;
		// override if present
		if (args.size() >= 8) {
			m_tardiness_weight = from_string<double>(args[7]);
		}
		if (args.size() >= 9) {
			m_makespan_weight = from_string<double>(args[8]);
		}
		m_param_string = std::format(
			"neighborhood={}, max iterations={}, stagnation tolerance={}, T={}, cooling={}, depth={}, seed={}, TW={}, CW={}", 
			m_neighborhood, 
			m_max_iterations, 
			m_stagnation_tolerance, 
			m_initial_temperature, 
			m_cooling_coefficient, 
			m_depth, 
			m_rng_seed, 
			m_tardiness_weight, 
			m_makespan_weight
		);
	}
	virtual ~SimulatedAnnealing() = default;
	virtual sl::ImprovementDiagnostics improve(sl::Schedule& schedule) const override {
		return schedule.simulated_annealing(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_initial_temperature, m_cooling_coefficient, m_depth, m_rng_seed, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 5; }
	constexpr virtual size_t opt_argc() const override { return 4; }

	constexpr static std::string_view description() {
		return "sim-annealing   neighborhood max-iterations stagnation-tolerance initial-T cooling-coeff [depth] [rng seed] [tardiness weight] [makespan weight]";
	}
};
