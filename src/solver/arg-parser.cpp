#include "arg-parser.hpp"


void Program::parse_args(const int argc, const char* const argv[]) 
{
	constexpr std::array<const char* const, 3> supported_ext = {"yaml", "json", "toml"};

	argparse::ArgumentParser parser("ffs-solver", "0.1");
	parser.add_argument("file")
		.help(std::format("input file, could be any of: {}", supported_ext));

	try {
		parser.parse_args(argc, argv);
	} catch (const std::exception& e) {
		FFS_ERROR("{}", e.what());
		std::cerr << parser << std::endl;
		std::exit(1);
	}

	m_file = parser.get("file");
	FFS_INFO("file={}", m_file.string());
}