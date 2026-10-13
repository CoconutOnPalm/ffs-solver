#include <sstream>
#include <optional>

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