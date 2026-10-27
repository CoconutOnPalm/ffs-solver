#pragma once

#include <schedulib/schedulib.hpp>

#include "../utils.hpp"

class DispatchBase {
private:
	const std::string m_name;
protected:
	std::string m_param_string;
public:
	DispatchBase(const std::string_view name) : m_name(name) {};
	virtual ~DispatchBase() = default;

	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const = 0;
	// only count additional arguments that must be provide via args
	constexpr virtual size_t argc() const { return 0; }
	constexpr virtual size_t opt_argc() const { return 0; }
	const std::string& name() const { return m_name; }
	const std::string& param_string() const { return m_param_string; }
};

class BPSS : public DispatchBase {
	double m_safety_factor{};
	std::optional<double> K1{};
	std::optional<double> K2{};
public:
	// args: double K1, double K2
	BPSS(const std::span<const std::string> args) 
		: DispatchBase("bpss")
	{
		if (args.size() < argc() || args.size() > opt_argc()) {
			throw std::runtime_error(std::format("{}: invalid number of arguments. Required {} +[{}], got {}", name(), argc(), opt_argc(), args.size()));
		}
		m_safety_factor = 2.0;
		K1 = std::nullopt;
		K2 = std::nullopt;
		if (args.size() >= 1) {
			m_safety_factor = from_string<double>(args[0]);
		} 
		if (args.size() >= 2) {
			K1 = from_string<double>(args[1]);
		} if (args.size() >= 3) {
			K2 = from_string<double>(args[2]);
		}
		m_param_string = std::format("safety-factor={}, K1={}, K2={}", m_safety_factor, K1 ? std::to_string(K1.value()) : "<auto>", K2 ? std::to_string(K2.value()) : "<auto>");
	}
	virtual ~BPSS() = default;
	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const override {
		return solver.bpss(m_safety_factor, K1);
	}
	constexpr virtual size_t opt_argc() const override { return 3; }

	constexpr static std::string_view description() {
		return "bpss [safety-factor] [K1] [K2] // the BPSS algorithm";
	}
};


class RandomOrder : public DispatchBase {
	uint64_t m_seed{0};
public:
	// args: [uint64_t seed]
	RandomOrder(const std::span<const std::string> args)
		: DispatchBase("rand") {
		if (args.size() < argc() || args.size() > opt_argc()) {
			throw std::runtime_error(std::format("{}: invalid number of arguments. Required {} +[{}], got {}", name(), argc(), opt_argc(), args.size()));
		}
		m_seed = !args.empty() ? from_string<uint64_t>(args[0]) : 0;
		m_param_string = std::format("{}", m_seed);
	}
	virtual ~RandomOrder() = default;
	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const override {
		std::mt19937_64 rng{m_seed};
		return solver.random(std::move(rng));
	}
	constexpr virtual size_t opt_argc() const override { return 1; }

	constexpr static std::string_view description() {
		return "rand [seed]                    // random order";
	}
};

class ERD : public DispatchBase {
public:
	ERD(const std::span<const std::string> args = {})
		: DispatchBase("erd") {
		if (args.size() < argc() || args.size() > opt_argc()) {
			throw std::runtime_error(std::format("{}: invalid number of arguments. Required {} +[{}], got {}", name(), argc(), opt_argc(), args.size()));
		}
	}
	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const override {
		return solver.erd();
	}

	constexpr static std::string_view description() {
		return "erd                            // earliest release date first";
	}
};
class EDD : public DispatchBase {
public:
	EDD(const std::span<const std::string> args = {})
		: DispatchBase("edd") {
		if (args.size() < argc() || args.size() > opt_argc()) {
			throw std::runtime_error(std::format("{}: invalid number of arguments. Required {} +[{}], got {}", name(), argc(), opt_argc(), args.size()));
		}
	}
	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const override {
		return solver.edd();
	}

	constexpr static std::string_view description() {
		return "edd                            // earliest due date first";
	}
};
class WSPT : public DispatchBase {
public:
	WSPT(const std::span<const std::string> args = {})
		: DispatchBase("wspt") {
		if (args.size() < argc() || args.size() > opt_argc()) {
			throw std::runtime_error(std::format("{}: invalid number of arguments. Required {} +[{}], got {}", name(), argc(), opt_argc(), args.size()));
		}
	}
	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const override {
		return solver.wspt();
	}

	constexpr static std::string_view description() {
		return "wspt                           // weighted shortest processing time";
	}
};
class WLPT : public DispatchBase {
public:
	WLPT(const std::span<const std::string> args = {})
		: DispatchBase("wlpt") {
		if (args.size() < argc() || args.size() > opt_argc()) {
			throw std::runtime_error(std::format("{}: invalid number of arguments. Required {} +[{}], got {}", name(), argc(), opt_argc(), args.size()));
		}
	}
	virtual sl::Schedule dispatch(const sl::FlexibleFlowShop& solver) const override {
		return solver.wlpt();
	}

	constexpr static std::string_view description() {
		return "wlpt                           // weighted longest processing time";
	}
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
		{"adjacent", sl::Neighborhood::Adjacent},
	};

	HeuristicBase(const std::string_view name) : m_name{name} {}
	virtual ~HeuristicBase() = default;

	virtual void improve(sl::Schedule& schedule) const = 0;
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
	NoImprovement(const std::span<const std::string>) : HeuristicBase{"none"} {};
	virtual ~NoImprovement() = default;
	virtual void improve(sl::Schedule& schedule) const override {
		// noop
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
public:
	// args: neighborhood, max iterations, stagnation tolerance, [tardiness w], [makespan w]
	LocalSearch(const std::span<const std::string> args)
		: HeuristicBase{"local search"} {
		if (args.size() < argc() || args.size() > argc() + opt_argc()) {	
			throw std::runtime_error(std::format("local search: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		m_neighborhood = get_neighborhood(args[0]);
		m_max_iterations = from_string<size_t>(args[1]);
		m_stagnation_tolerance = from_string<size_t>(args[2]);
		if (args.size() >= 4) {
			m_tardiness_weight = from_string<size_t>(args[3]);
		}
		if (args.size() >= 5) {
			m_makespan_weight = from_string<size_t>(args[4]);
		}
		m_param_string = std::format("neighborhood={}, max iterations={}, stagnation tolerance={}, TW={}, CW={}", m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tardiness_weight, m_makespan_weight);
	}
	virtual ~LocalSearch() = default;
	virtual void improve(sl::Schedule& schedule) const override {
		schedule.local_search(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 3; }
	constexpr virtual size_t opt_argc() const override { return 2; }

	constexpr static std::string_view description() {
		return "local-search    neighborhood max-iterations stagnation-tolerance [tardiness weight] [makespan weight]";
	}
};

class TabuSearch : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	size_t m_tabu_size;
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
public:
	// args: neighborhood, max iterations, stagnation tolerance, tabu size, [tardiness w], [makespan w]
	TabuSearch(const std::span<const std::string> args)
		: HeuristicBase{"tabu search"} {
		if (args.size() < argc() || args.size() > argc() + opt_argc()) {	
			throw std::runtime_error(std::format("tabu search: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		m_neighborhood = get_neighborhood(args[0]);
		m_max_iterations = from_string<size_t>(args[1]);
		m_stagnation_tolerance = from_string<size_t>(args[2]);
		m_tabu_size = from_string<size_t>(args[3]);
		if (args.size() >= 5) {
			m_tardiness_weight = from_string<double>(args[4]);
		}
		if (args.size() >= 6) {
			m_makespan_weight = from_string<double>(args[5]);
		}
		m_param_string = std::format("neighborhood={}, max iterations={}, stagnation tolerance={}, tabu size={}, TW={}, CW={}", m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tabu_size, m_tardiness_weight, m_makespan_weight);
	}
	virtual ~TabuSearch() = default;
	virtual void improve(sl::Schedule& schedule) const override {
		schedule.tabu_search(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tabu_size, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 4; }
	constexpr virtual size_t opt_argc() const override { return 2; }

	constexpr static std::string_view description() {
		return "tabu-search     neighborhood max-iterations stagnation-tolerance tabu-size [tardiness weight] [makespan weight]";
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
public:
	// args: neighborhood, max iterations, stagnation tolerance, initial temperature, cooling coefficient, [rng seed], [tardiness w], [makespan w]
	SimulatedAnnealing(const std::span<const std::string> args)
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
			m_rng_seed = from_string<uint64_t>(args[5]);
		}
		if (args.size() >= 7) {
			m_tardiness_weight = from_string<double>(args[6]);
		}
		if (args.size() >= 8) {
			m_makespan_weight = from_string<double>(args[7]);
		}
		m_param_string = std::format("neighborhood={}, max iterations={}, stagnation tolerance={}, T={}, cooling={}, seed={}, TW={}, CW={}", m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_initial_temperature, m_cooling_coefficient, m_rng_seed, m_tardiness_weight, m_makespan_weight);
	}
	virtual ~SimulatedAnnealing() = default;
	virtual void improve(sl::Schedule& schedule) const override {
		schedule.simulated_annealing(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_initial_temperature, m_cooling_coefficient, m_rng_seed, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 5; }
	constexpr virtual size_t opt_argc() const override { return 3; }

	constexpr static std::string_view description() {
		return "sim-annealing   neighborhood max-iterations stagnation-tolerance initial-T cooling-coeff [tardiness weight] [makespan weight]";
	}
};
