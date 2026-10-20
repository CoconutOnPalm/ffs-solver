#include "ffs-dataset-generator.hpp"

#include <schedulib/schedulib.hpp>
#include <argparse/argparse.hpp>
#include <fstream>
#include <string>
#include <algorithm>

#include "../macros.hpp"
#include "generators.hpp"


FFSDatasetGenerator::FFSDatasetGenerator(const ProgramOptions& options) 
	: m_options(options) {
}

int FFSDatasetGenerator::run() {
	std::unique_ptr<GeneratorBase> generator;
	// TODO: make a map once there are more than ??? generators
	if (m_options.generator == "simple") {
		generator = std::make_unique<SimpleGenerator>(m_options);
	} else if (m_options.generator == "default") {
		generator = std::make_unique<DefaultGenerator>(m_options);
	}
	FFS_ASSERT(generator, "Unknown generator '{}'", m_options.generator);

	std::filesystem::create_directories(m_options.dataset_dir / "uniform");
	std::filesystem::create_directories(m_options.dataset_dir / "normal");
	std::mt19937_64 rng{m_options.rng_seed};
	try {
		generator->generate_uniform(rng);
		generator->generate_normal(rng);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		return 1;
	}
	return 0;
}