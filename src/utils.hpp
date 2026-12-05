#pragma once

#include <sstream>
#include <optional>
#include <chrono>
#include <random>

#include "macros.hpp"

template <typename T>
inline T from_string(std::string_view arg) {
	std::stringstream ss; ss << arg;
	T value{};
	ss >> value;
	if (ss.fail() || ss.bad()) {
		throw std::runtime_error(std::format("could not convert '{}' to '{}'", arg, typeid(T).name()));
	}
	return value;
}

template <std::ranges::range RangeT>
std::ranges::range_value_t<RangeT> random_pick(const RangeT& range, std::mt19937_64& gen) {
	FFS_ASSERT(!range.empty());
	std::uniform_int_distribution<size_t> dist(0, range.size()-1);
	return range.at(dist(gen));
}

class Timer {
	using timepoint_t = std::chrono::time_point<std::chrono::high_resolution_clock>;
	std::chrono::high_resolution_clock m_clock;
	timepoint_t start;
public:
	Timer() {
		start = m_clock.now();
	}
	std::chrono::duration<double> stop() {
		timepoint_t stop = m_clock.now();
		return std::chrono::duration<double>{stop - start};
	}
};


template <typename T>
struct Range {
	T a {0};
	T b {0};
};

template <typename T>
inline void constraint(T& variable, const Range<T>& range) {
	if (variable < range.a) {
		variable = range.a;
	} else if (variable > range.b) {
		variable = range.b;
	}
}

template <typename T>
struct std::formatter<Range<T>> : std::formatter<std::string> {
	template <typename OutItT>
	auto format(const Range<T>& range, std::basic_format_context<OutItT, char>& ctx) const {
		return std::format_to(ctx.out(), "[{}, {}]", range.a, range.b);
	}
};

inline bool equal_lowercase(const std::string_view left, const std::string_view right) {
	constexpr static auto lowercase = [](unsigned char c) { return std::tolower(c); };
	return std::ranges::equal(left, right, std::ranges::equal_to{}, lowercase, lowercase);
}
