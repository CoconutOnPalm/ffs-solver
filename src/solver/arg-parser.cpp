#include "arg-parser.hpp"

#include <argparse/argparse.hpp>
#include <schedulib/serialize/extension-mapper.hpp>

const ProgramOptions& ArgParser::parse(const int argc, const char* const argv[])
{
	argparse::ArgumentParser parser("ffs-solver", "0.1");

	parser.add_argument("file")
		.help(std::format("input file, could be any of: {}", sl::ExtensionMapper::available()));

	parser.add_argument("-o", "--output-file")
		.help("schedule graph output filename");

	parser.add_argument("--result-file")
		.help("JSON file containing the final benchmark metrics");
		
	parser.add_argument("-d", "--dispatch")
		.help("algorithm used for getting the initial solution")
		.choices("bpss", "erd", "edd", "wspt", "wlpt", "rand")
		.default_value("bpss")
		.nargs(argparse::nargs_pattern::at_least_one);

	parser.add_argument("-i", "--improve")
		.help("heuristic improving the initial solution")
		.choices("none", "local-search", "tabu-search", "sim-annealing")
		.default_value("none")
		.nargs(argparse::nargs_pattern::at_least_one);

	parser.add_argument("-V", "--verbose")
		.help("prints verbose output: \"<makespan> <tardiness>\"")
		.flag();

	parser.parse_args(argc, argv);
	
	m_options.input_file(parser.get("file"));
	m_options.output_file(parser.present("--output-file"));
	m_options.benchmark_results(parser.present("--result-file"));
	m_options.dispatching_rule(parser.get<std::vector<std::string>>("--dispatch"));
	m_options.improvement_heuristic(parser.get<std::vector<std::string>>("--improve"));
	m_options.verbose(parser.get<bool>("--verbose"));
	return m_options;
}
