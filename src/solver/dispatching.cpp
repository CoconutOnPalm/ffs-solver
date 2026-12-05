#include "dispatching.hpp"

#include <schedulib/schedule/bpss-params.hpp>

static bool P(const double old_cost, const double new_cost, const double T, std::mt19937_64& rng) {
	const double p = std::exp(-(new_cost - old_cost) / T);
	if (p > 1.0) {
		return true;
	} else {
		std::bernoulli_distribution dist{p};
		return dist(rng);
	}
}

static std::vector<sl::_internal::BPSSParams> neighborhood(const sl::_internal::BPSSParams& current, const double T) {
	// sample uniformly in circle:
	const auto K1 = [&current](const double x) -> double {
		return std::max(current.K1 + x, 0.0);
	};
	const auto K2 = [&current](const double x) -> double {
		return std::max(current.K2 + x, 0.0);
	};
	const double max_distance = 5.0 * T;
	const double step = T;
	std::vector<sl::_internal::BPSSParams> samples;
	samples.reserve(std::round(8 * max_distance / step)); // floating point hehe
	for (double d = max_distance; d > 0; d -= step) {
		const double x = std::sqrt(d * d + d * d);
		samples.push_back({K1( d), K2( 0)});
		samples.push_back({K1( x), K2( x)});
		samples.push_back({K1( 0), K2( d)});
		samples.push_back({K1(-x), K2( x)});
		samples.push_back({K1(-d), K2( 0)});
		samples.push_back({K1(-x), K2(-x)});
		samples.push_back({K1( 0), K2(-d)});
		samples.push_back({K1( x), K2(-x)});
	}
	return samples;
}

void BPSS::optimize_params(const sl::FlexibleFlowShop& solver, const double tardiness_weight, const double makespan_weight, const uint64_t rand_seed) {
	using namespace sl::_internal;
	constexpr static size_t max_iterations = 1000;
	struct Vec2 { double x{}, y{}; };
	double T = 1;
	const double cooling = 0.99;
	std::mt19937_64 rng(rand_seed);

	const sl::Schedule initial_schedule = solver.bpss(m_safety_factor, K1, K2);
	sl::_internal::Normalized w_norm{tardiness_weight, makespan_weight};
	sl::_internal::TargetCost cost{initial_schedule.tardiness(), initial_schedule.makespan(), std::move(w_norm)};

	BPSSParams current_params = compute_parameters(solver, initial_schedule.makespan());
	BPSSParams best_params = current_params;
	double best_cost = cost(initial_schedule.tardiness(), initial_schedule.makespan());
	double current_cost = best_cost;
	
	for (size_t i = 0; i < max_iterations && T >= 0.01; i++) {
		const auto samples = neighborhood(current_params, T);
		BPSSParams next = random_pick(samples, rng);
		const sl::Schedule schedule = solver.bpss(m_safety_factor, next.K1, next.K2);
		const double value = cost(schedule.tardiness(), schedule.makespan());
		if (value < best_cost) {
			best_cost = value;
			current_cost = value;
			best_params = next;
			current_params = next;
		} else if (value < current_cost) {
			current_cost = value;
			current_params = next;
		} else {
			if (P(current_cost, value, T, rng)) {
				current_cost = value;
				current_params = next;
			}
		}
		T *= cooling;
	}
	K1 = best_params.K1;
	K2 = best_params.K2;
	FFS_INFO("optimized to K1={}, K2={} with cost improvement ~ {:.2}", best_params.K1, best_params.K2, -best_cost);
	m_param_string = std::format("safety-factor={}, K1={}, K2={}", m_safety_factor, K1 ? std::to_string(K1.value()) : "<auto>", K2 ? std::to_string(K2.value()) : "<auto>");
}
