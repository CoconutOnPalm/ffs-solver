#pragma once

#include <schedulib/schedulib.hpp>

#include "utils.hpp"

class DispatchBase {
private:
	const std::string m_name;
protected:
	std::string m_param_string;
public:
	DispatchBase(const std::string_view name) : m_name(name) {};
	virtual ~DispatchBase() = default;

	virtual sl::Schedule dispatch() const = 0;
	// only count additional arguments that must be provide via args
	constexpr virtual size_t argc() const { return 0; }
	const std::string& name() const { return m_name; }
	const std::string& param_string() const { m_param_string; }
};

class SimpleDispatch : public DispatchBase {
	std::function<sl::Schedule()> m_func;
public:
	SimpleDispatch(const std::string_view name, const std::function<sl::Schedule()> func) 
		: DispatchBase(name)
		, m_func(func) 
	{}
	virtual ~SimpleDispatch() = default;
	virtual sl::Schedule dispatch() const override {
		return m_func();
	}
};

class BPSS : public DispatchBase {
	double K1{}, K2{};
	std::function<sl::Schedule(const double, const double)> m_func;
public:
	// args: double K1, double K2
	BPSS(const std::function<sl::Schedule(const double, const double)> func, const std::span<const std::string> args) 
		: DispatchBase("bpss")
		, m_func(func)
	{
		if (args.size() != argc()) {
			throw std::runtime_error(std::format("bpss: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		K1 = from_string<double>(args[0]);
		K2 = from_string<double>(args[1]);
		m_param_string = std::format("K1={}, K2={}", K1, K2);
	}
	virtual ~BPSS() = default;
	virtual sl::Schedule dispatch() const override {
		return m_func(K1, K2);
	}
	constexpr virtual size_t argc() const { return 2; }
};


class RandomOrder : public DispatchBase {
	uint64_t m_seed{0};
	std::function<sl::Schedule(std::mt19937_64&&)> m_func;
public:
	// args: [uint64_t seed]
	RandomOrder(const std::function<sl::Schedule(std::mt19937_64&&)> func, const std::span<const std::string> args)
		: DispatchBase("rand")
		, m_func(func) 
	{
		if (!args.empty() && args.size() != argc()) {
			throw std::runtime_error(std::format("rand: invalid number of arguments. Required {}, got {}", argc(), args.size()));
		}
		m_seed = from_string<uint64_t>(args[0]);
		m_param_string = std::format("{}", m_seed);
	}
	virtual ~RandomOrder() = default;
	virtual sl::Schedule dispatch() const override {
		std::mt19937_64 m_rng{m_seed};
		return m_func(std::move(m_rng));
	}
	constexpr virtual size_t argc() const override { return 1; }
};

class ERD : public SimpleDispatch {
public:
	ERD(const std::function<sl::Schedule()> func, const std::span<const std::string> _ = {})
		: SimpleDispatch("erd", func) {}
};
class EDD : public SimpleDispatch {
public:
	EDD(const std::function<sl::Schedule()> func, const std::span<const std::string> _ = {})
		: SimpleDispatch("edd", func) {}
};
class WSPT : public SimpleDispatch {
public:
	WSPT(const std::function<sl::Schedule()> func, const std::span<const std::string> _ = {})
		: SimpleDispatch("wspt", func) {}
};
class WLPT : public SimpleDispatch {
public:
	WLPT(const std::function<sl::Schedule()> func, const std::span<const std::string> _ = {})
		: SimpleDispatch("wlpt", func) {}
};



class HeuristicBase {
private:
	const std::string m_name;

protected:
	const inline static std::map<std::string, sl::Neighborhood> neighborhood_map = {
		{"complete", sl::Neighborhood::Complete},
		{"N5", sl::Neighborhood::N5},
		{"adjacent", sl::Neighborhood::Adjacent},
	};

	std::string m_param_string;

public:
	HeuristicBase() = default;
	virtual ~HeuristicBase() = default;

	virtual sl::Schedule improve() const = 0;
	// only count additional arguments that must be provide via args
	constexpr virtual size_t argc() const { return 0; }
	constexpr virtual size_t opt_argc() const { return 0; }

	const std::string& name() const { return m_name; }
	const std::string& param_string() const { m_param_string; }

protected:
	sl::Neighborhood get_neighborhood(const std::string& n) {
		const auto it = neighborhood_map.find(n);
		if (it == neighborhood_map.end()) {
			throw std::runtime_error(std::format("Neighborhood not found: {}", n)); 
		}
		return it->second;
	}
};

using LocalSearchFunc = std::function<sl::Schedule&(const sl::Neighborhood, const size_t, const size_t, const double, const double)>;
class LocalSearch : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
	const LocalSearchFunc m_func;
public:
	// args: neighborhood, max iterations, stagnation tolerance, [tardiness w], [makespan w]
	LocalSearch(const LocalSearchFunc func, const std::span<const std::string> args)
		: m_func(func)
	{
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
	virtual sl::Schedule improve() const override {
		return m_func(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 3; }
	constexpr virtual size_t opt_argc() const override { return 2; }
};

using TabuSearchFunc = std::function<sl::Schedule&(const sl::Neighborhood, const size_t, const size_t, const size_t, const double, const double)>;
class TabuSearch : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	size_t m_tabu_size;
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
	const TabuSearchFunc m_func;
public:
	// args: neighborhood, max iterations, stagnation tolerance, tabu size, [tardiness w], [makespan w]
	TabuSearch(const TabuSearchFunc func, const std::span<const std::string> args)
		: m_func(func)
	{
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
	virtual sl::Schedule improve() const override {
		return m_func(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_tabu_size, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 4; }
	constexpr virtual size_t opt_argc() const override { return 2; }
};

using SimulatedAnnealingFunc = std::function<sl::Schedule&(const sl::Neighborhood, const size_t, const size_t, const double, const double, const uint64_t, const double, const double)>;
class SimulatedAnnealing : public HeuristicBase {
	sl::Neighborhood m_neighborhood;
	size_t m_max_iterations;
	size_t m_stagnation_tolerance;
	double m_initial_temperature;
	double m_cooling_coefficient;
	uint64_t m_rng_seed{0};
	double m_tardiness_weight{0.5};
	double m_makespan_weight{0.5};
	const SimulatedAnnealingFunc m_func;
public:
	// args: neighborhood, max iterations, stagnation tolerance, initial temperature, cooling coefficient, [rng seed], [tardiness w], [makespan w]
	SimulatedAnnealing(const SimulatedAnnealingFunc func, const std::span<const std::string> args)
		: m_func(func)
	{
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
	virtual sl::Schedule improve() const override {
		return m_func(m_neighborhood, m_max_iterations, m_stagnation_tolerance, m_initial_temperature, m_cooling_coefficient, m_rng_seed, m_tardiness_weight, m_makespan_weight);
	}
	constexpr virtual size_t argc() const override { return 5; }
	constexpr virtual size_t opt_argc() const override { return 3; }
};
