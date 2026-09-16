#include <schedulib/schedulib.hpp>

#include "ffs-solver.hpp"

int main(const int argc, const char* const argv[])
{
	FFSSolver solver(argc, argv);
	solver.run();
}