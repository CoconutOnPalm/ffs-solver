#include "ffs-dataset-generator.hpp"
#include "arg-parser.hpp"



int main(const int argc, const char* const argv[]) {
	FFS_LOG_LEVEL(_internal::LogLevel::Info);
	ArgParser parser;
	try {
		parser.parse(argc, argv);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		return 1;
	}
	FFSDatasetGenerator generator(std::move(parser.options()));
	return generator.run();
}