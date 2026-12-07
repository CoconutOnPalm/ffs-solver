#include "ffs-dataset-generator.hpp"

#include <schedulib/schedulib.hpp>
#include <argparse/argparse.hpp>
#include <fstream>
#include <string>
#include <algorithm>

#include "../macros.hpp"

#include "arg-parser.hpp"


FFSDatasetGenerator::FFSDatasetGenerator(const ProgramOptions& options) 
	: m_options(options) 
{}

int FFSDatasetGenerator::run() {
	auto func_it = ArgParser::generator_map.find(m_options.generator);
	if (func_it == ArgParser::generator_map.end()) {
		FFS_ERROR("Unknown generator '{}'", m_options.generator);
		FFS_INFO("available generators: {}", ArgParser::generator_map | std::views::keys);
		return 1;
	}
	std::unique_ptr<GeneratorBase> generator = func_it->second(m_options);
	FFS_ASSERT(generator, "generator arg='{}'", m_options.generator);

	std::filesystem::create_directories(m_options.dataset_dir);
	std::mt19937_64 rng{m_options.rng_seed};
	try {
		generator->generate(rng);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		return 1;
	}
	return 0;
}
