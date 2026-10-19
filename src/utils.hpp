#pragma once

#include <sstream>
#include <optional>
#include <chrono>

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


template <typename T, typename char_T>
struct std::formatter<Range<T>, char_T> : std::formatter<std::string> {
	auto format(const Range<T>& range, std::format_context& ctx) const {
		return std::formatter<std::string>::format(std::format("[{}, {}]", range.a, range.b), ctx);
	}
};