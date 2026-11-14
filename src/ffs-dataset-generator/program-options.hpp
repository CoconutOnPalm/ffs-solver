#pragma once

#include <filesystem>
#include <vector>
#include "../utils.hpp"

struct ProgramOptions {
	uint32_t n_cases {0};
	Range<uint32_t> stage_count {1, 20};
	Range<uint32_t> machines_per_stage {1, 5};
	Range<uint32_t> job_count {2, 1000};
	Range<uint32_t> bulk_order_size {2, 1000};
	double bulk_order_contribution {0.5f};
	Range<uint32_t> product_type_count {2, 20};
	Range<double> machine_speed {1, 50};
	Range<double> processing_time {0, 100};
	Range<double> setup_time {0, 10};
	Range<double> release_date {0, 200};
	Range<uint32_t> weight {1, 3};
	double no_setup_chance{0.1f};
	double deadline_safety_factor{3.f};
	uint64_t rng_seed {0};
	std::filesystem::path dataset_dir {"ffs-dataset"};
	std::string generator;
};