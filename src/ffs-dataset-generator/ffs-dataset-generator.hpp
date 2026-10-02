#pragma once

#include <random>
#include <nlohmann/json.hpp>

#include "../macros.hpp"

template <typename T>
struct Range
{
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


class FFSDatasetGenerator {
private:

	struct ProgramOptions
	{
		uint32_t n_cases {0};
		Range<uint32_t> prod_line_range {1, 1000};
		Range<uint32_t> stage_size_range {1, 50};
		Range<uint32_t> job_count_range {5, 1000};
		Range<uint32_t> task_count_range {5, 1000};
		Range<float> machine_speed_range {1, 50};
		Range<float> processing_time_range {0, 100};
		Range<float> setup_time_range {0, 10};
		Range<float> release_date_range {0, 200};
		Range<float> due_date_range {200, 1000};
		uint64_t rng_seed {0};
		std::filesystem::path dataset_dir {"ffs-dataset"};
	};

	ProgramOptions m_options;

public:

	FFSDatasetGenerator(const int argc, const char* const argv[]);
	void run();

private:

	void parse_args(const int argc, const char* const argv[]);

	void generate() const;

	void generate_uniform(std::mt19937_64& gen) const;
	void generate_normal(std::mt19937_64& gen) const;

	template <typename T>
	T config_value(const nlohmann::json& config, const std::string_view name, const T default_value) const
	{
		const auto value = config.find(name);
		if (value == config.end()) {
			FFS_WARNING("configuration value '{}' is missing; using default", name);
			return default_value;
		}
		if (!value->is_number()) {
			FFS_WARNING("configuration value '{}' is not a number; using default", name);
			return default_value;
		}
		return value->get<T>();
	}


	template <typename T>
	Range<T> config_range(const nlohmann::json& config, const std::string_view name, const Range<T> default_value) const
	{
		const auto value = config.find(name);
		if (value == config.end()) {
			FFS_WARNING("configuration range '{}' is missing; using default", name);
			return default_value;
		}
		if (!value->is_object()) {
			FFS_WARNING("configuration range '{}' is not an object; using default", name);
			return default_value;
		}
		const auto min = value->find("min");
		const auto max = value->find("max");
		if (min == value->end() || max == value->end() || !min->is_number() || !max->is_number()) {
			FFS_WARNING("configuration range '{}' must contain numeric min and max; using default", name);
			return default_value;
		}
		const Range<T> result {min->get<T>(), max->get<T>()};
		if (result.a > result.b) {
			FFS_WARNING("configuration range '{}' has min greater than max; using default", name);
			return default_value;
		}
		return result;
}

};