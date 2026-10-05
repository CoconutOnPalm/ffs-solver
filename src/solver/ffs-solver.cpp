#include "ffs-solver.hpp"

#include <array>
#include <argparse/argparse.hpp>
#include <fstream>
#include <nlohmann/json.hpp>
#include "../macros.hpp"


FFSSolver::FFSSolver(const int argc, const char* const argv[]) {
	m_ffs = std::make_unique<sl::FlexibleFlowShop>(std::move(parse_args(argc, argv)));
}

void FFSSolver::run()
{
	const std::map<std::string, std::function<sl::Schedule()>> algorithm_map = {
		{ "bpss", [&]() -> sl::Schedule { return m_ffs->bpss(2.0, 2.0); } },
		{ "erd",  [&]() -> sl::Schedule { return m_ffs->erd(); } },
		{ "edd",  [&]() -> sl::Schedule { return m_ffs->edd(); } },
		{ "wspt", [&]() -> sl::Schedule { return m_ffs->wspt(); } },
		{ "wlpt", [&]() -> sl::Schedule { return m_ffs->wlpt(); } },
		{ "rand", [&]() -> sl::Schedule { return m_ffs->random(std::move(std::mt19937_64{0})); } },
	};
	const std::map<std::string, std::function<void(sl::Schedule&)>> heuristic_map = {
		{"none", [&](sl::Schedule& s) -> void { /* noop */ }},
		{"local-search", [&](sl::Schedule& s) -> void { s.local_search(m_neighborhood, m_max_iterations, m_stagnation_tolerance); }},
		{"tabu-search", [&](sl::Schedule& s) -> void { s.tabu_search(m_neighborhood, m_max_iterations, m_stagnation_tolerance, 7); }},
		{"simulated-annealing", [&](sl::Schedule& s) -> void { s.simulated_annealing(m_neighborhood, m_max_iterations, m_stagnation_tolerance, 100.0, 0.95); }},
		// other not supported yet
	};

	const auto algorithm = algorithm_map.find(m_initial_algorithm);
	if (algorithm == algorithm_map.end()) {
		FFS_ERROR("Unknown initial algorithm: '{}'", m_initial_algorithm);
		return;
	}

	FFS_INFO("Flexible Flow Shop Solver results:");
	FFS_INFO("Initial algorithm: {}", m_initial_algorithm);

	sl::Schedule schedule = algorithm->second();
	const float initial_makespan = schedule.makespan();
	const float initial_tardiness = schedule.tardiness();

	FFS_INFO("Makespan: {}", schedule.makespan());
	FFS_INFO("Tardiness: {}", schedule.tardiness());

	const auto heuristic = heuristic_map.find(m_improvement_heuristic);
	if (heuristic != heuristic_map.end()) {
		heuristic->second(schedule);
	} else if (m_improvement_heuristic != "none") {
		FFS_WARNING("Improvement heuristic '{}' is not supported; using the initial schedule", m_improvement_heuristic);
	}

	FFS_INFO("Improvement heuristic: {}", m_improvement_heuristic);
	FFS_INFO("Makespan: {}", schedule.makespan());
	FFS_INFO("Tardiness: {}", schedule.tardiness());

	if (!m_result_filename.empty()) {
		const nlohmann::json result = {
			{"input_file", m_filename.string()},
			{"algorithm", m_initial_algorithm},
			{"heuristic", m_improvement_heuristic},
			{"neighborhood", std::format("{}", m_neighborhood)},
			{"max_iterations", m_max_iterations},
			{"initial_makespan", initial_makespan},
			{"initial_tardiness", initial_tardiness},
			{"makespan", schedule.makespan()},
			{"tardiness", schedule.tardiness()}
		};
		std::ofstream result_file(m_result_filename);
		if (!result_file) {
			FFS_ERROR("Could not open result file: '{}'", m_result_filename.string());
			return;
		}
		result_file << result.dump(2) << '\n';
	}

	FFS_INFO("Saving to file: '{}'", m_out_filename.string());
	schedule.dump_to_file(std::move(m_out_filename));

	// TODO: set log level to warn
	if (m_verbose_output) {
		std::println("{} {}", schedule.makespan(), schedule.tardiness());
	}
}

sl::FlexibleFlowShop FFSSolver::parse_args(const int argc, const char* const argv[]) {
	const static std::map<std::string, std::function<std::expected<sl::FlexibleFlowShop, sl::Error>(std::filesystem::path filename)>> serializer_map = {
		{
			".yaml", 
			[](std::filesystem::path&& filename) { 
				return sl::load_from_file<sl::YamlSerializer>(std::move(filename)); 
			}
		},
		{
			".yml", 
			[](std::filesystem::path&& filename) { 
				return sl::load_from_file<sl::YamlSerializer>(std::move(filename)); 
			}
		},
		{
			".toml", 
			[](std::filesystem::path&& filename) { 
				return sl::load_from_file<sl::TomlSerializer>(std::move(filename)); 
			}
		},
		{
			".json", 
			[](std::filesystem::path&& filename) { 
				SL_ERROR("Sorry, json parser not supported yet.");
				std::exit(1);
				return std::unexpected<sl::Error>(sl::Error(sl::ErrorCode::INVALID_FILE_EXTENSION, "")); 
			}
		},
	};
	const static std::map<std::string, sl::Neighborhood> neighborhood_str_map = {
		{"complete", sl::Neighborhood::Complete},
		{"N5", sl::Neighborhood::N5},
		{"adjacent", sl::Neighborhood::Adjacent},
	};

	argparse::ArgumentParser parser("ffs-solver", "0.1");
	parser.add_argument("file")
		.help(std::format("input file, could be any of: {}", serializer_map | std::views::keys));
	parser.add_argument("-o", "--output-file")
		.help("schedule graph output filename")
		.default_value("");
	parser.add_argument("--result-file")
		.help("JSON file containing the final benchmark metrics")
		.default_value("");
	parser.add_argument("-a", "--algorithm")
		.help("algorithm used for getting the initial solution")
		.choices("bpss", "erd", "edd", "wspt", "wlpt", "rand")
		.default_value("bpss");
	parser.add_argument("-m", "--heuristic")
		.help("heuristic used to improve the initial solution")
		.choices("none", "local-search", "tabu-search", "simulated-annealing")
		.default_value("none");
	parser.add_argument("-i", "--max-iterations")
		.help("maximum iterations allowed in the heuristic")
		.default_value("10000");
	parser.add_argument("-s", "--stagnation")
		.help("maximum # of non-improved rounds")
		.default_value("10");
	parser.add_argument("-n", "--neighborhood")
		.help("neighborhood type")
		.choices("complete", "N5", "adjacent")
		.default_value("N5");
	parser.add_argument("--verbose")
		.help("prints verbose output: \"<makespan> <tardiness>\"")
		.flag();

	try {
		parser.parse_args(argc, argv);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		std::cerr << parser << std::endl;
		std::exit(1);
	}
	
	m_verbose_output = parser.get<bool>("--verbose");
	m_filename = parser.get("file");
	m_initial_algorithm = parser.get("--algorithm");
	m_improvement_heuristic = parser.get("--heuristic");
	m_max_iterations = std::stoull(parser.get("--max-iterations"));
	m_stagnation_tolerance = std::stoull(parser.get("--stagnation"));
	const std::string n_string = parser.get("neighborhood");
	const auto n_it = neighborhood_str_map.find(n_string);
	if (n_it == neighborhood_str_map.end()) {
		SL_ERROR("Invalid neighborhood provided: '{}'", n_string);
		std::cerr << parser << std::endl;
		std::exit(1);
	}
	m_neighborhood = n_it->second;

	const std::string out_filename = parser.get("-o");
	m_result_filename = parser.get("--result-file");
	if (out_filename.empty()) {
		m_out_filename = m_filename;
		m_out_filename.replace_filename(m_filename.filename().string() + "_graph");
		m_out_filename.replace_extension(".yaml");
	} else {
		m_out_filename = out_filename;
	}
	
	if (!std::filesystem::exists(m_filename)) {
		FFS_ERROR("'{}': no such file", m_filename.string());
		std::exit(1);
	}
	const auto it = serializer_map.find(m_filename.extension().string());
	// TODO: remove .json once supported
	if (it == serializer_map.end() || m_filename.extension().string() == ".json") {
		SL_ERROR("Sorry, extension not supported: '{}", m_filename.extension().string());
		std::exit(1);
	}
	return it->second(m_filename).value(); // exits if error
}
