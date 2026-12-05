#pragma once

#include <nlohmann/json.hpp>
#include "program-options.hpp"
#include "generators.hpp"

class ArgParser {
private:

	ProgramOptions m_options;

public:

	const static inline std::map<std::string, std::function<std::unique_ptr<GeneratorBase>(const ProgramOptions&)>> generator_map = {
		{"R0", [](const ProgramOptions& options){ return std::make_unique<R0Generator>(options); }},
		{"TI", [](const ProgramOptions& options){ return std::make_unique<TIGenerator>(options); }},
		{"TP", [](const ProgramOptions& options){ return std::make_unique<TPGenerator>(options); }},
	};

	ArgParser() = default;
	~ArgParser() = default;

	const ProgramOptions& parse(const int argc, const char* const argv[]);
	ProgramOptions options() { return std::move(m_options); };

private:

	template <typename T>
	void config_value(const nlohmann::json& config, const std::string_view name, T& value) const {
		const auto it = config.find(name);
		if (it == config.end()) {
			FFS_WARNING("configuration value '{}' is missing; using default {}", name, value);
		}
		if (!it->is_number()) {
			FFS_WARNING("configuration value '{}' is not a number; using default {}", name, value);
		}
		value = it->get<T>();
	}

	template <typename T>
	void config_range(const nlohmann::json& config, const std::string_view name, Range<T>& value) const {
		const auto it = config.find(name);
		if (it == config.end()) {
			FFS_WARNING("configuration range '{}' is missing; using default {}", name, value);
		}
		if (!it->is_object()) {
			FFS_WARNING("configuration range '{}' is not an object; using default {}", name, value);
		}
		const auto min = it->find("min");
		const auto max = it->find("max");
		if (min == it->end() || max == it->end()) {
			FFS_WARNING("configuration range '{}' must contain numeric min and max; using default {}", name, value);
		}
		const Range<T> result {min->get<T>(), max->get<T>()};
		if (result.a > result.b) {
			FFS_WARNING("configuration range '{}' has min greater than max; using default {}", name, value);
		}
		value = result;
	}
};