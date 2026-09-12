#include <schedulib/schedulib.hpp>

#include "arg-parser.hpp"

int main(const int argc, const char* const argv[])
{
	Program program;
	program.parse_args(argc, argv);
}