#include <schedulib/schedulib.hpp>

#include "arg-parser.hpp"
#include "ffs-solver.hpp"
#include "../utils.hpp"

int main(const int argc, const char* const argv[]) {
	FFS_LOG_LEVEL(LogLevel::Info);
	ArgParser parser;
	try {
		parser.parse(argc, argv);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		return 1;
	}
	FFSSolver solver(std::move(parser.options()));
	return solver.run();
}
