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
	virtual void optimize_params(const sl::FlexibleFlowShop& solver, const double tardiness_weight, const double makespan_weight, const uint64_t rand_seed = 0) {};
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
		return solver.bpss(m_safety_factor, K1, K2);
	}
	virtual void optimize_params(const sl::FlexibleFlowShop& solver, const double tardiness_weight, const double makespan_weight, const uint64_t rand_seed = 0);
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