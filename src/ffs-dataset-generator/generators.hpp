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

class R0Generator : public GeneratorBase {
public:
	R0Generator(const ProgramOptions& options) : GeneratorBase(options) {}
	virtual void generate(std::mt19937_64& gen) const override;
};

class TIGenerator : public GeneratorBase {
public:
	TIGenerator(const ProgramOptions& options) : GeneratorBase(options) {}
	virtual void generate(std::mt19937_64& gen) const override;
};

class TPGenerator : public GeneratorBase {
public:
	TPGenerator(const ProgramOptions& options) : GeneratorBase(options) {}
	virtual void generate(std::mt19937_64& gen) const override;
};
