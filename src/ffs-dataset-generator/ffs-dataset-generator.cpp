#include <schedulib/schedulib.hpp>
#include <argparse/argparse.hpp>
#include <string>
#include <algorithm>
#include <random>

#include "../macros.hpp"

struct Range
{
	uint32_t a {0};
	uint32_t b {0};
};

struct ProgramOptions
{
	uint32_t n_cases {0};
	Range prod_line_range {1, 1000};
	Range jobs_range {5, 1000};
	uint64_t rng_seed {0};
	std::string dataset_dir {"ffs-dataset"};
};


ProgramOptions parse_args(const int argc, const char* const argv[])
{
	argparse::ArgumentParser parser("dataset-generator", "0.1");
	parser.add_argument("-n")
		.help("number of generated cases")
		.required()
		.scan<'u', unsigned int>();
	parser.add_argument("--min-size")
		.help("min number of stages in single production line")
		.scan<'u', unsigned int>()
		.default_value(1);
	parser.add_argument("-s", "--max-size")
		.help("max number of stages in single production line")
		.required()
		.scan<'u', unsigned int>();
	parser.add_argument("--min-jobs")
		.help("min number of jobs in a single instance")
		.scan<'u', unsigned int>()
		.default_value(5);
	parser.add_argument("-j", "--max-jobs")
		.help("max number of jobs in a single instance")
		.required()
		.scan<'u', unsigned int>();
	parser.add_argument("-d", "--output-dir")
		.help("dataset ouput directory, default='ffs-dataset/'")
		.default_value("ffs-dataset");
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
	options.n_cases = static_cast<uint32_t>(parser.get<unsigned int>("-n"));
	options.prod_line_range = {
		static_cast<uint32_t>(parser.get<unsigned int>("--min-size")),
		static_cast<uint32_t>(parser.get<unsigned int>("--max-size")),
	};
	options.jobs_range= {
		static_cast<uint32_t>(parser.get<unsigned int>("--min-jobs")),
		static_cast<uint32_t>(parser.get<unsigned int>("--max-jobs")),
	};
	options.rng_seed = std::stoull(parser.get("--seed"));
	options.dataset_dir = parser.get("-d");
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
	{
		sl::ProductionLine production_line;
		const uint32_t prod_line_size = prod_line_size_dist(gen);
	}
}


int main (const int argc, const char* const argv[])
{
	ProgramOptions options = parse_args(argc, argv);
	generate(options);
}