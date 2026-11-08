#pragma once

#include <random>

#include "../utils.hpp"
#include "program-options.hpp"


class GeneratorBase {
protected:
	const ProgramOptions& m_options;
public:
	GeneratorBase(const ProgramOptions& options) : m_options(options) {}
	// virtual void generate_uniform(std::mt19937_64& gen) const = 0;
	// virtual void generate_normal(std::mt19937_64& gen) const = 0;
	virtual void generate(std::mt19937_64& gen) const = 0;
};


// class SimpleGenerator : public GeneratorBase {
// public:
// 	SimpleGenerator(const ProgramOptions& options) : GeneratorBase(options) {}
// 	virtual void generate_uniform(std::mt19937_64& gen) const override;
// 	virtual void generate_normal(std::mt19937_64& gen) const override;
// 	virtual void generate_lizard(std::mt19937_64& gen) const override;
// };

class DefaultGenerator : public GeneratorBase {
public:
	DefaultGenerator(const ProgramOptions& options) : GeneratorBase(options) {}
	virtual void generate(std::mt19937_64& gen) const override;
};
