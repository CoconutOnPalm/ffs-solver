#include "arg-parser.hpp"

#include <ranges>
#include <argparse/argparse.hpp>
#include <schedulib/serialize/extension-mapper.hpp>

template <class AlgT> 
concept Describable = requires {
	{ AlgT::description() } -> std::same_as<std::string_view>;
};

template <class... AlgT> requires (Describable<AlgT> && ...)
static std::string join_descriptions() {
	return std::array<std::string_view, sizeof...(AlgT)>{AlgT::description()...} 
		| std::views::join_with('\n')
		| std::ranges::to<std::string>();
}

// easier to pinpoint the invalid class
static_assert(Describable<BPSS>);
static_assert(Describable<RandomOrder>);
static_assert(Describable<ERD>);
static_assert(Describable<EDD>);
static_assert(Describable<WSPT>);
static_assert(Describable<WLPT>);

static_assert(Describable<NoImprovement>);
static_assert(Describable<LocalSearch>);
static_assert(Describable<TabuSearch>);
static_assert(Describable<SimulatedAnnealing>);

#ifndef SOLVER_VERSION
// this define is just for intellisense to stay quiet, normally SOLVER_VERSION is defined in CMakeLists.txt from git describe --tags --always
#define SOLVER_VERSION "<undefined>"
#endif


const ProgramOptions& ArgParser::parse(const int argc, const char* const argv[])
{
	argparse::ArgumentParser parser("ffs-solver", std::format("version {}", SOLVER_VERSION));

	parser.add_argument("file")
		.help(std::format("input file, could be any of: {}", sl::ExtensionMapper::available()));

	parser.add_argument("-o", "--output-file")
		.help("schedule graph output filename");

	parser.add_argument("--result-file")
		.help("JSON file containing the final benchmark metrics");
		
	parser.add_argument("-d", "--dispatch")
		.help(std::format("algorithm used for getting the initial solution\n{}\n", 
			join_descriptions<BPSS, RandomOrder, ERD, EDD, WSPT, WLPT>()))
		.default_value(std::vector<std::string>{"bpss"})
		.nargs(argparse::nargs_pattern::at_least_one);

	parser.add_argument("-i", "--improve")
		.help(std::format("heuristic improving the initial solution\n{}\n", 
			join_descriptions<NoImprovement, LocalSearch, TabuSearch, SimulatedAnnealing>()))
		.default_value(std::vector<std::string>{"none"})
		.nargs(argparse::nargs_pattern::at_least_one);

	parser.add_argument("-V", "--verbose")
		.help("verbose stdout output: <initial  Cmax> <initial  T>\n"
			  "                       <improved Cmax> <improved T>")
		.flag();
	parser.add_argument("-q", "--quiet")
		.help("don't print to stdout")
		.flag();
	parser.add_argument("-j")
		.help("number of threads: 0 = `nproc`")
		.scan<'u', size_t>()
		.default_value(static_cast<size_t>(0));
	parser.add_argument("--debug")
		.help("enable debug logging")
		.flag();
	parser.add_argument("--target")
		.help("<twt,makespan>/'twt'/'cmax' format target weights, defaulted to total weighted tardiness objective (twt aka 1.0,0.0)")
		.default_value("twt");
	parser.add_argument("--optimize-dispatch-params")
		.help("attempts to achieve minimal solution for a dispatching rule by tuning its parameters, if applicable (currently this option only works for -d bpss)")
		.flag();

	parser.add_epilog(std::format("Neighborhoods: {}", HeuristicBase::neighborhood_map
		| std::views::keys
		| std::views::join_with(std::string_view{", "})
		| std::ranges::to<std::string>()
	));

	parser.parse_args(argc, argv);

	if (parser.get<bool>("--debug")) {
		FFS_LOG_LEVEL(LogLevel::Debug);
		sl::_internal::LogLevel(sl::_internal::LogLevel::Debug);
	}
	
	m_options.input_file(parser.get("file"));
	m_options.output_file(parser.present("--output-file"));
	m_options.benchmark_results(parser.present("--result-file"));
	m_options.dispatching_rule(parser.get<std::vector<std::string>>("--dispatch"));
	m_options.improvement_heuristic(parser.get<std::vector<std::string>>("--improve"));
	m_options.verbose(parser.get<bool>("--verbose"));
	m_options.quiet(parser.get<bool>("--quiet"));
	m_options.target(parser.get("--target"));
	m_options.optimize_dispatch_params(parser.get<bool>("--optimize-dispatch-params"));

	if (parser.is_used("-j")) {
		size_t num_threads = static_cast<size_t>(parser.get<size_t>("-j"));
		if (num_threads > std::thread::hardware_concurrency() || num_threads == 0) { num_threads = std::thread::hardware_concurrency(); }
		sl::options::max_threads = num_threads;
	} else {
		sl::options::max_threads = 1;
	}

	if (m_options.quiet()) {
		FFS_LOG_LEVEL(LogLevel::Warning);
	}

	if (!m_options.verbose()) {
		FFS_INFO("using {} thread{}", sl::options::max_threads, sl::options::max_threads == 1 ? "" : "s");
	}
	
	return m_options;
}
