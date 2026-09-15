#include <schedulib/schedulib.hpp>
#include <argparse/argparse.hpp>
#include <nlohmann/json.hpp>
#include <fstream>
#include <string>
#include <algorithm>
#include <random>

#include "../macros.hpp"

template <typename T>
struct Range
{
	T a {0};
	T b {0};
};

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
	uint64_t rng_seed {0};
	std::string dataset_dir {"ffs-dataset"};
};


template <typename T>
T config_value(const nlohmann::json& config, const std::string_view name, const T default_value)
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
Range<T> config_range(const nlohmann::json& config, const std::string_view name, const Range<T> default_value)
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


ProgramOptions parse_args(const int argc, const char* const argv[])
{
	argparse::ArgumentParser parser("dataset-generator", "0.1");
	parser.add_argument("-d", "--output-dir")
		.help("dataset ouput directory, default='ffs-dataset/'")
		.default_value("ffs-dataset");
	parser.add_argument("--config")
		.help("JSON configuration file")
		.required();
	parser.add_argument("--seed")
		.help("random number generator seed, default=0")
		.default_value("0"); // as string because uint64_t is broken

	try {
		parser.parse_args(argc, argv);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		std::cerr << parser << std::endl;
		std::exit(1);
	}

	ProgramOptions options;
	options.rng_seed = std::stoull(parser.get("--seed"));
	options.dataset_dir = parser.get("-d");

	std::ifstream config_file(parser.get("--config"));
	if (!config_file) {
		FFS_FATAL(1, "could not open configuration file '{}'", parser.get("--config"));
	}
	const nlohmann::json config = nlohmann::json::parse(config_file, nullptr, false);
	if (config.is_discarded() || !config.is_object()) {
		FFS_FATAL(1, "configuration file must contain a valid JSON object");
	}

	options.n_cases = config_value(config, "n-cases", options.n_cases);
	options.prod_line_range = config_range(config, "prod-line", options.prod_line_range);
	options.stage_size_range = config_range(config, "stage-size", options.stage_size_range);
	options.job_count_range = config_range(config, "job-count", options.job_count_range);
	options.machine_speed_range = config_range(config, "machine-speed", options.machine_speed_range);
	options.processing_time_range = config_range(config, "processing-time", options.processing_time_range);
	options.setup_time_range = config_range(config, "setup-time", options.setup_time_range);
	return options;
}


void generate(const ProgramOptions& options)
{
	if (std::filesystem::exists(options.dataset_dir)) {
		const static std::set<std::string> acceptable_responses = {"", "y", "n", "yes", "no"};
		std::print("'{}' is not an empty directory. Override? [Y/n]: ", options.dataset_dir);
		std::string response;
		do {
			std::getline(std::cin, response);
			std::ranges::transform(response.begin(), response.end(), response.begin(), [](const unsigned char c) -> unsigned char { return std::tolower(c); });
		} while (!acceptable_responses.contains(response));
		if (response == "n" || response == "no") {
			std::exit(0);
		}
	}

	const std::filesystem::path out_dir = options.dataset_dir;
	std::filesystem::create_directories(out_dir / "uniform");
	std::filesystem::create_directories(out_dir / "normal");

	std::mt19937_64 gen(options.rng_seed);
	std::uniform_int_distribution<uint32_t> prod_line_size_dist(options.prod_line_range.a, options.prod_line_range.b);
	std::uniform_int_distribution<uint32_t> stage_size_dist(options.stage_size_range.a, options.stage_size_range.b);
	std::uniform_real_distribution<float> machine_speed_dist(options.machine_speed_range.a, options.machine_speed_range.b);
	std::uniform_int_distribution<uint32_t> job_count_dist(options.job_count_range.a, options.job_count_range.b);
	std::uniform_int_distribution<uint32_t> p_dist(options.processing_time_range.a, options.processing_time_range.b);
	std::uniform_int_distribution<uint32_t> s_dist(options.setup_time_range.a, options.setup_time_range.b);
	std::negative_binomial_distribution<> release_dist(1, 0.25);
	
	for (size_t k = 0; k < options.n_cases; k++) {
		sl::ProductionLine production_line;
		const uint32_t prod_line_size = prod_line_size_dist(gen);
		for (uint32_t i = 0; i < prod_line_size; i++) {
			const uint32_t stage_size = stage_size_dist(gen);
			std::vector<sl::Machine> machines;
			machines.reserve(stage_size);
			for (size_t j = 0; j < stage_size; j++) {
				machines.emplace_back(std::format("M{}", i), machine_speed_dist(gen));
			}
			production_line.add_stage(std::format("S{}", i), std::move(machines));
		}

		const uint32_t job_count = job_count_dist(gen);
		sl::JobBuffer job_buffer(production_line.stage_count(), job_count);
		for (size_t i = 0; i < job_count; i++) {
			sl::TaskBuffer task_buffer(production_line.stage_count());
			for (size_t j = 0; j < production_line.stage_count(); j++) {
				task_buffer.add(p_dist(gen), s_dist(gen), {});
			}
			job_buffer.push(std::format("J{}", i), release_dist(gen), 0.f, task_buffer.tasks());
		}

		sl::FlexibleFlowShop ffshop(std::move(production_line), std::move(job_buffer));
		ffshop.dump(out_dir / std::format("normal/{}.yaml", k));
	}
}


int main (const int argc, const char* const argv[])
{
	ProgramOptions options = parse_args(argc, argv);
	generate(options);
}