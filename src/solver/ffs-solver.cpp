#include "ffs-solver.hpp"

#include <array>
#include <argparse/argparse.hpp>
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
		{"local-search", [&](sl::Schedule& s) -> void { s.local_search(10'000); }},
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
}

sl::FlexibleFlowShop FFSSolver::parse_args(const int argc, const char* const argv[]) {
	const static std::map<std::string, std::function<std::expected<sl::FlexibleFlowShop, sl::Error>(std::filesystem::path&& filename)>> serializer_map = {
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

	argparse::ArgumentParser parser("ffs-solver", "0.1");
	parser.add_argument("file")
		.help(std::format("input file, could be any of: {}", serializer_map | std::views::keys));
	parser.add_argument("-a", "--algorithm")
		.help(std::format("algorithm used for getting the initial solution"))
		.choices("bpss", "erd", "edd", "wspt", "wlpt", "rand")
		.default_value("bpss");
	parser.add_argument("-i", "--heuristic")
		.help(std::format("heuristic used to improve the initial solution"))
		.choices("local-search", "tabu-search", "simulated-annealing", "genetic", "none")
		.default_value("none");

	try {
		parser.parse_args(argc, argv);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		std::cerr << parser << std::endl;
		std::exit(1);
	}
	
	std::filesystem::path filename = parser.get("file");
	m_initial_algorithm = parser.get("--algorithm");
	m_improvement_heuristic = parser.get("--heuristic");
	if (!std::filesystem::exists(filename)) {
		FFS_ERROR("'{}': no such file", filename.string());
		std::exit(1);
	}
	const auto it = serializer_map.find(filename.extension().string());
	// TODO: remove .json once supported
	if (it == serializer_map.end() || filename.extension().string() == ".json") {
		SL_ERROR("Sorry, extension not supported: '{}", filename.extension().string());
	}
	return it->second(std::move(filename)).value(); // exits if error
}
