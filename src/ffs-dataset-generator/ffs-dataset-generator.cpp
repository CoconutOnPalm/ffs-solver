#include "ffs-dataset-generator.hpp"

#include <schedulib/schedulib.hpp>
#include <argparse/argparse.hpp>
#include <fstream>
#include <string>
#include <algorithm>

#include "../macros.hpp"


FFSDatasetGenerator::FFSDatasetGenerator(const int argc, const char* const argv[])
{
	parse_args(argc, argv);
	run();
}

void FFSDatasetGenerator::run()
{
	generate();
}

void FFSDatasetGenerator::parse_args(const int argc, const char* const argv[])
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

	m_options.rng_seed = std::stoull(parser.get("--seed"));
	m_options.dataset_dir = parser.get("-d");

	std::ifstream config_file(parser.get("--config"));
	if (!config_file) {
		FFS_ERROR("could not open configuration file '{}'", parser.get("--config"));
	}
	const nlohmann::json config = nlohmann::json::parse(config_file, nullptr, false);
	if (config.is_discarded() || !config.is_object()) {
		FFS_ERROR("configuration file must contain a valid JSON object");
	}

	m_options.n_cases = config_value(config, "n-cases", m_options.n_cases);
	m_options.prod_line_range = config_range(config, "prod-line", m_options.prod_line_range);
	m_options.stage_size_range = config_range(config, "stage-size", m_options.stage_size_range);
	m_options.job_count_range = config_range(config, "job-count", m_options.job_count_range);
	m_options.machine_speed_range = config_range(config, "machine-speed", m_options.machine_speed_range);
	m_options.processing_time_range = config_range(config, "processing-time", m_options.processing_time_range);
	m_options.setup_time_range = config_range(config, "setup-time", m_options.setup_time_range);
}

void FFSDatasetGenerator::generate() const
{
	if (std::filesystem::exists(m_options.dataset_dir)) {
		const static std::set<std::string> acceptable_responses = {"", "y", "n", "yes", "no"};
		std::print("'{}' is not an empty directory. Override? [Y/n]: ", m_options.dataset_dir.string());
		std::string response;
		do {
			std::getline(std::cin, response);
			std::ranges::transform(response.begin(), response.end(), response.begin(), [](const unsigned char c) -> unsigned char { return std::tolower(c); });
		} while (!acceptable_responses.contains(response));
		if (response == "n" || response == "no") {
			std::exit(0);
		}
	}	

	std::filesystem::create_directories(m_options.dataset_dir / "uniform");
	std::filesystem::create_directories(m_options.dataset_dir / "normal");

	std::mt19937_64 gen(m_options.rng_seed);
	generate_uniform(gen);
	generate_normal(gen);
}

void FFSDatasetGenerator::generate_uniform(std::mt19937_64& gen) const
{
	std::uniform_int_distribution<uint32_t> prod_line_size_dist(m_options.prod_line_range.a, m_options.prod_line_range.b);
	std::uniform_int_distribution<uint32_t> stage_size_dist(m_options.stage_size_range.a, m_options.stage_size_range.b);
	std::uniform_real_distribution<float> machine_speed_dist(m_options.machine_speed_range.a, m_options.machine_speed_range.b);
	std::uniform_int_distribution<uint32_t> job_count_dist(m_options.job_count_range.a, m_options.job_count_range.b);
	std::uniform_real_distribution<float> p_dist(m_options.processing_time_range.a, m_options.processing_time_range.b);
	std::uniform_real_distribution<float> s_dist(m_options.setup_time_range.a, m_options.setup_time_range.b);
	std::uniform_real_distribution<float> release_dist(m_options.release_date_range.a, m_options.release_date_range.b);
	std::uniform_real_distribution<float> due_date_dist{m_options.due_date_range.a, m_options.due_date_range.b};
	
	for (size_t k = 0; k < m_options.n_cases; k++) {
		sl::ProductionLine production_line;
		const uint32_t prod_line_size = prod_line_size_dist(gen);
		for (uint32_t i = 0; i < prod_line_size; i++) {
			const uint32_t stage_size = stage_size_dist(gen);
			std::vector<sl::Machine> machines;
			machines.reserve(stage_size);
			for (size_t j = 0; j < stage_size; j++) {
				machines.emplace_back(std::format("M{}", j), machine_speed_dist(gen));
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
			job_buffer.push(std::format("J{}", i), release_dist(gen), due_date_dist(gen), task_buffer.tasks());
		}

		sl::FlexibleFlowShop ffshop(std::move(production_line), std::move(job_buffer));
		ffshop.dump(m_options.dataset_dir / std::format("uniform/{}_uniform.yaml", k));
	}
}

void FFSDatasetGenerator::generate_normal(std::mt19937_64& gen) const
{
	std::uniform_int_distribution<uint32_t> prod_line_size_dist(m_options.prod_line_range.a, m_options.prod_line_range.b);
	std::uniform_int_distribution<uint32_t> stage_size_dist_select(m_options.stage_size_range.a, m_options.stage_size_range.b);
	std::uniform_real_distribution<float> machine_speed_dist_select(m_options.machine_speed_range.a, m_options.machine_speed_range.b);
	std::uniform_int_distribution<uint32_t> job_count_dist(m_options.job_count_range.a, m_options.job_count_range.b);
	std::uniform_real_distribution<float> p_dist_select(m_options.processing_time_range.a, m_options.processing_time_range.b);
	std::uniform_real_distribution<float> s_dist_select(m_options.setup_time_range.a, m_options.setup_time_range.b);
	std::uniform_real_distribution<float> release_dist(m_options.release_date_range.a, m_options.release_date_range.b);
	std::uniform_real_distribution<float> due_date_dist{m_options.due_date_range.a, m_options.due_date_range.b};

	constexpr double variance = 2.0;
	std::normal_distribution stage_size_dist(static_cast<double>(stage_size_dist_select(gen)), variance);
	std::normal_distribution machine_speed_dist(static_cast<double>(machine_speed_dist_select(gen)), variance);
	std::normal_distribution p_dist(static_cast<double>(p_dist_select(gen)), variance);
	std::normal_distribution s_dist(static_cast<double>(s_dist_select(gen)), variance);
	
	for (size_t k = 0; k < m_options.n_cases; k++) {
		sl::ProductionLine production_line;
		uint32_t prod_line_size = prod_line_size_dist(gen);
		constraint(prod_line_size, m_options.prod_line_range);
		for (uint32_t i = 0; i < prod_line_size; i++) {
			uint32_t stage_size = stage_size_dist(gen);
			constraint(stage_size, m_options.stage_size_range);
			std::vector<sl::Machine> machines;
			machines.reserve(stage_size);
			for (size_t j = 0; j < stage_size; j++) {
				float v = machine_speed_dist(gen);
				constraint(v, m_options.machine_speed_range);
				machines.emplace_back(std::format("M{}", j), v);
			}
			production_line.add_stage(std::format("S{}", i), std::move(machines));
		}

		uint32_t job_count = job_count_dist(gen);
		constraint(job_count, m_options.job_count_range);
		sl::JobBuffer job_buffer(production_line.stage_count(), job_count);
		for (size_t i = 0; i < job_count; i++) {
			sl::TaskBuffer task_buffer(production_line.stage_count());
			for (size_t j = 0; j < production_line.stage_count(); j++) {
				float p = p_dist(gen);
				float s = s_dist(gen);
				constraint(p, m_options.processing_time_range);
				constraint(s, m_options.setup_time_range);
				task_buffer.add(p, s);
			}
			job_buffer.push(std::format("J{}", i), release_dist(gen), due_date_dist(gen), task_buffer.tasks());
		}

		sl::FlexibleFlowShop ffshop(std::move(production_line), std::move(job_buffer));
		ffshop.dump(m_options.dataset_dir / std::format("normal/{}_normal.yaml", k));
	}
}
