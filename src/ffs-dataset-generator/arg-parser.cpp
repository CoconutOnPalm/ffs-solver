#include "arg-parser.hpp"

#include <argparse/argparse.hpp>
#include <fstream>

const ProgramOptions& ArgParser::parse(const int argc, const char* const argv[]) {

	argparse::ArgumentParser parser("dataset-generator", "0.1");
	parser.add_argument("-d", "--output-dir")
		.help("dataset ouput directory, default='ffs-dataset/'")
		.default_value("ffs-dataset");
	parser.add_argument("-n")
		.help("number of generated cases")
		.scan<'u', size_t>()
		.required();
	parser.add_argument("-j", "--jobs")
		.help("number of generated jobs (this overrides config's \"jobs\" field)")
		.scan<'u', uint32_t>();
	parser.add_argument("--config")
		.help("JSON configuration file")
		.required();
	parser.add_argument("--seed")
		.help("random number generator seed, default=0")
		.default_value("0"); // as string because uint64_t is broken
	parser.add_argument("--no-families")
		.help("disable job bundling into families")
		.flag()
		.default_value(false);
	parser.add_argument("-g", "--generator")
		.help("Dataset generator. Available: 'simple', 'default'")
		.choices("simple", "default")
		.default_value("default");

	parser.parse_args(argc, argv);

	m_options.rng_seed = std::stoull(parser.get("--seed"));
	m_options.n_cases = parser.get<size_t>("-n");
	m_options.dataset_dir = parser.get("-d");
	m_options.generator = parser.get("--generator");

	std::ifstream config_file(parser.get("--config"));
	if (!config_file) {
		FFS_ERROR("could not open configuration file '{}'", parser.get("--config"));
	}
	const nlohmann::json config = nlohmann::json::parse(config_file, nullptr, false);
	if (config.is_discarded() || !config.is_object()) {
		FFS_ERROR("configuration file must contain a valid JSON object");
	}

	config_range(config, "stages", m_options.stage_count);
	config_range(config, "machines-per-stage", m_options.machines_per_stage);
	config_range(config, "bulk-order-size", m_options.bulk_order_size);
	config_range(config, "jobs", m_options.job_count);
	config_range(config, "product-types", m_options.product_type_count);
	config_range(config, "machine-speed", m_options.machine_speed);
	config_range(config, "processing-time", m_options.processing_time);
	config_range(config, "setup-time", m_options.setup_time);
	config_range(config, "release-date", m_options.release_date);
	config_range(config, "due-date", m_options.due_date);
	// TODO: add weight

	// override some properties
	if (parser.is_used("--jobs")) {
		const uint32_t job_count = parser.get<uint32_t>("--jobs");
		const float avg_p = (m_options.processing_time.b - m_options.processing_time.a) / 2.f;
		const float cmax_estimate = job_count * avg_p;
		m_options.job_count = {job_count, job_count};
		m_options.due_date = {cmax_estimate, 2 * cmax_estimate};
		m_options.release_date = {0, cmax_estimate};
	}

	return m_options;
}