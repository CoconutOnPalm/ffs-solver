#include "generators.hpp"

#include <schedulib/schedulib.hpp>


struct Order {
	std::string family_name;
	const double release;
	const double weight;
	const double complexity;
	const size_t size;
};

void R0Generator::generate(std::mt19937_64& gen) const {
	std::uniform_int_distribution<uint32_t> prod_line_size_dist(m_options.stage_count.a, m_options.stage_count.b);
	std::uniform_int_distribution<uint32_t> stage_size_dist(m_options.machines_per_stage.a, m_options.machines_per_stage.b);
	std::uniform_real_distribution<double> machine_speed_dist(m_options.machine_speed.a, m_options.machine_speed.b);
	std::uniform_int_distribution<uint32_t> job_count_dist(m_options.job_count.a, m_options.job_count.b);
	std::uniform_int_distribution<uint32_t> bulk_order_size_dist(m_options.bulk_order_size.a, m_options.bulk_order_size.b);
	std::uniform_real_distribution<double> bulk_order_chance(0.f, 1.f);
	std::uniform_int_distribution<uint32_t> product_type_count_dist(m_options.product_type_count.a, m_options.product_type_count.b);
	std::uniform_real_distribution<double> p_dist_select(m_options.processing_time.a, m_options.processing_time.b);
	std::uniform_real_distribution<double> s_dist_select(m_options.setup_time.a, m_options.setup_time.b);
	std::uniform_real_distribution<double> release_dist(m_options.release_date.a, m_options.release_date.b);
	std::uniform_int_distribution<uint32_t> weight_dist{m_options.weight.a, m_options.weight.b};

	std::uniform_real_distribution<double> no_processing_chance{0, 1};
	std::uniform_real_distribution<double> no_setup_chance{0, 1};

	constexpr double variance = 2.0;

	for (size_t k = 0; k < m_options.n_cases; k++) {
		sl::ProductionLine production_line;
		uint32_t prod_line_size = prod_line_size_dist(gen);
		constraint(prod_line_size, m_options.stage_count);
		for (uint32_t i = 0; i < prod_line_size; i++) {
			uint32_t stage_size = stage_size_dist(gen);
			constraint(stage_size, m_options.machines_per_stage);
			std::vector<sl::Machine> machines;
			machines.reserve(stage_size);
			for (size_t j = 0; j < stage_size; j++) {
				double speed = machine_speed_dist(gen);
				constraint(speed, m_options.machine_speed);
				machines.emplace_back(std::format("M{}", j), speed / static_cast<double>(stage_size));
			}
			production_line.add_stage(std::format("S{}", i), std::move(machines));
		}

		uint32_t product_types = product_type_count_dist(gen);
		constraint(product_types, m_options.product_type_count);
		FFS_ASSERT(product_types > 0, "product-types = {}", product_types);
		std::uniform_int_distribution<uint32_t> prod_type_dist(0, product_types - 1);
		std::uniform_real_distribution<double> complexity_dist(0.3, 1);
		const size_t order_count = job_count_dist(gen);
		std::vector<Order> orders;
		orders.reserve(order_count);
		for (size_t i = 0; i < order_count; i++) {
			orders.push_back(Order{
				.family_name = std::format("Product type #{}", prod_type_dist(gen)),
				.release = release_dist(gen),
				.weight = static_cast<double>(weight_dist(gen)),
				.complexity = complexity_dist(gen),
				.size = bulk_order_chance(gen) < m_options.bulk_order_contribution
					? bulk_order_size_dist(gen)
					: 1,
			});
		}

		sl::JobBuffer job_buffer(production_line.stage_count(), order_count);
		for (size_t i = 0; const Order& order : orders) {
			std::normal_distribution p_dist(static_cast<double>(p_dist_select(gen)), variance);
			std::normal_distribution s_dist(static_cast<double>(s_dist_select(gen)), variance);
			sl::TaskBuffer task_buffer(production_line.stage_count());
			double total_p = 0;
			for (size_t j = 0; j < production_line.stage_count(); j++) {
				double processing_time = p_dist(gen);
				double setup_time = s_dist(gen);
				constraint(processing_time, m_options.processing_time);
				constraint(setup_time, m_options.setup_time);
				if (no_processing_chance(gen) > order.complexity) {
					processing_time = 0;
				}
				if (no_setup_chance(gen) > m_options.no_setup_chance) {
					setup_time = 0;
				}
				processing_time *= order.size;
				total_p += processing_time;
				task_buffer.add(processing_time, setup_time, order.family_name);
			}
			job_buffer.push(std::format("Order #{}", i++), 0.0, total_p, std::move(task_buffer.tasks()), order.weight);
		}

		sl::FlexibleFlowShop ffshop(std::move(production_line), std::move(job_buffer));
		FFS_ASSERT(ffshop.validate());
		ffshop.dump(m_options.dataset_dir / std::format("{}.yaml", k));
	}
}


void TIGenerator::generate(std::mt19937_64& gen) const {
	std::uniform_int_distribution<uint32_t> prod_line_size_dist(m_options.stage_count.a, m_options.stage_count.b);
	std::uniform_int_distribution<uint32_t> stage_size_dist(m_options.machines_per_stage.a, m_options.machines_per_stage.b);
	std::uniform_real_distribution<double> machine_speed_dist(m_options.machine_speed.a, m_options.machine_speed.b);
	std::uniform_int_distribution<uint32_t> job_count_dist(m_options.job_count.a, m_options.job_count.b);
	std::uniform_int_distribution<uint32_t> bulk_order_size_dist(m_options.bulk_order_size.a, m_options.bulk_order_size.b);
	std::uniform_real_distribution<double> bulk_order_chance(0.f, 1.f);
	std::uniform_int_distribution<uint32_t> product_type_count_dist(m_options.product_type_count.a, m_options.product_type_count.b);
	std::uniform_real_distribution<double> p_dist_select(m_options.processing_time.a, m_options.processing_time.b);
	std::uniform_real_distribution<double> s_dist_select(m_options.setup_time.a, m_options.setup_time.b);
	std::uniform_real_distribution<double> release_dist(m_options.release_date.a, m_options.release_date.b);
	std::uniform_int_distribution<uint32_t> weight_dist{m_options.weight.a, m_options.weight.b};

	std::uniform_real_distribution<double> no_processing_chance{0, 1};
	std::uniform_real_distribution<double> no_setup_chance{0, 1};

	constexpr double variance = 2.0;

	for (size_t k = 0; k < m_options.n_cases; k++) {
		sl::ProductionLine production_line;
		uint32_t prod_line_size = prod_line_size_dist(gen);
		constraint(prod_line_size, m_options.stage_count);
		for (uint32_t i = 0; i < prod_line_size; i++) {
			uint32_t stage_size = stage_size_dist(gen);
			constraint(stage_size, m_options.machines_per_stage);
			std::vector<sl::Machine> machines;
			machines.reserve(stage_size);
			for (size_t j = 0; j < stage_size; j++) {
				double speed = machine_speed_dist(gen);
				constraint(speed, m_options.machine_speed);
				machines.emplace_back(std::format("M{}", j), speed / static_cast<double>(stage_size));
			}
			production_line.add_stage(std::format("S{}", i), std::move(machines));
		}

		uint32_t product_types = product_type_count_dist(gen);
		constraint(product_types, m_options.product_type_count);
		FFS_ASSERT(product_types > 0, "product-types = {}", product_types);
		std::uniform_int_distribution<uint32_t> prod_type_dist(0, product_types - 1);
		std::uniform_real_distribution<double> complexity_dist(0.3, 1);
		const size_t order_count = job_count_dist(gen);
		std::vector<Order> orders;
		orders.reserve(order_count);
		for (size_t i = 0; i < order_count; i++) {
			orders.push_back(Order{
				.family_name = std::format("Product type #{}", prod_type_dist(gen)),
				.release = release_dist(gen),
				.weight = static_cast<double>(weight_dist(gen)),
				.complexity = complexity_dist(gen),
				.size = bulk_order_chance(gen) < m_options.bulk_order_contribution
					? bulk_order_size_dist(gen)
					: 1,
			});
		}

		sl::JobBuffer job_buffer(production_line.stage_count(), order_count);
		for (size_t i = 0; const Order& order : orders) {
			std::normal_distribution p_dist(static_cast<double>(p_dist_select(gen)), variance);
			std::normal_distribution s_dist(static_cast<double>(s_dist_select(gen)), variance);
			sl::TaskBuffer task_buffer(production_line.stage_count());
			double total_p = 0;
			for (size_t j = 0; j < production_line.stage_count(); j++) {
				double processing_time = p_dist(gen);
				double setup_time = s_dist(gen);
				constraint(processing_time, m_options.processing_time);
				constraint(setup_time, m_options.setup_time);
				if (no_processing_chance(gen) > order.complexity) {
					processing_time = 0;
				}
				if (no_setup_chance(gen) > m_options.no_setup_chance) {
					setup_time = 0;
				}
				processing_time *= order.size;
				total_p += processing_time;
				task_buffer.add(processing_time, setup_time, order.family_name);
			}
			job_buffer.push(std::format("Order #{}", i++), order.release, order.release + total_p, std::move(task_buffer.tasks()), order.weight);
		}

		sl::FlexibleFlowShop ffshop(std::move(production_line), std::move(job_buffer));
		FFS_ASSERT(ffshop.validate());
		ffshop.dump(m_options.dataset_dir / std::format("{}.yaml", k));
	}
}


void TPGenerator::generate(std::mt19937_64& gen) const {
	std::uniform_int_distribution<uint32_t> prod_line_size_dist(m_options.stage_count.a, m_options.stage_count.b);
	std::uniform_int_distribution<uint32_t> stage_size_dist(m_options.machines_per_stage.a, m_options.machines_per_stage.b);
	std::uniform_real_distribution<double> machine_speed_dist(m_options.machine_speed.a, m_options.machine_speed.b);
	std::uniform_int_distribution<uint32_t> job_count_dist(m_options.job_count.a, m_options.job_count.b);
	std::uniform_int_distribution<uint32_t> bulk_order_size_dist(m_options.bulk_order_size.a, m_options.bulk_order_size.b);
	std::uniform_real_distribution<double> bulk_order_chance(0.f, 1.f);
	std::uniform_int_distribution<uint32_t> product_type_count_dist(m_options.product_type_count.a, m_options.product_type_count.b);
	std::uniform_real_distribution<double> p_dist_select(m_options.processing_time.a, m_options.processing_time.b);
	std::uniform_real_distribution<double> s_dist_select(m_options.setup_time.a, m_options.setup_time.b);
	std::uniform_real_distribution<double> release_dist(m_options.release_date.a, m_options.release_date.b);
	std::uniform_int_distribution<uint32_t> weight_dist{m_options.weight.a, m_options.weight.b};

	std::uniform_real_distribution<double> no_processing_chance{0, 1};
	std::uniform_real_distribution<double> no_setup_chance{0, 1};

	constexpr double variance = 2.0;

	for (size_t k = 0; k < m_options.n_cases; k++) {
		sl::ProductionLine production_line;
		uint32_t prod_line_size = prod_line_size_dist(gen);
		constraint(prod_line_size, m_options.stage_count);
		for (uint32_t i = 0; i < prod_line_size; i++) {
			uint32_t stage_size = stage_size_dist(gen);
			constraint(stage_size, m_options.machines_per_stage);
			std::vector<sl::Machine> machines;
			machines.reserve(stage_size);
			for (size_t j = 0; j < stage_size; j++) {
				double speed = machine_speed_dist(gen);
				constraint(speed, m_options.machine_speed);
				machines.emplace_back(std::format("M{}", j), speed / static_cast<double>(stage_size));
			}
			production_line.add_stage(std::format("S{}", i), std::move(machines));
		}

		uint32_t product_types = product_type_count_dist(gen);
		constraint(product_types, m_options.product_type_count);
		FFS_ASSERT(product_types > 0, "product-types = {}", product_types);
		std::uniform_int_distribution<uint32_t> prod_type_dist(0, product_types - 1);
		std::uniform_real_distribution<double> complexity_dist(0.3, 1);
		const size_t order_count = job_count_dist(gen);
		std::vector<Order> orders;
		orders.reserve(order_count);
		for (size_t i = 0; i < order_count; i++) {
			orders.push_back(Order{
				.family_name = std::format("Product type #{}", prod_type_dist(gen)),
				.release = release_dist(gen),
				.weight = static_cast<double>(weight_dist(gen)),
				.complexity = complexity_dist(gen),
				.size = bulk_order_chance(gen) < m_options.bulk_order_contribution
					? bulk_order_size_dist(gen)
					: 1,
			});
		}

		sl::JobBuffer job_buffer(production_line.stage_count(), order_count);
		for (size_t i = 0; const Order& order : orders) {
			std::normal_distribution p_dist(static_cast<double>(p_dist_select(gen)), variance);
			std::normal_distribution s_dist(static_cast<double>(s_dist_select(gen)), variance);
			sl::TaskBuffer task_buffer(production_line.stage_count());
			for (size_t j = 0; j < production_line.stage_count(); j++) {
				double processing_time = p_dist(gen);
				double setup_time = s_dist(gen);
				constraint(processing_time, m_options.processing_time);
				constraint(setup_time, m_options.setup_time);
				if (no_processing_chance(gen) > order.complexity) {
					processing_time = 0;
				}
				if (no_setup_chance(gen) > m_options.no_setup_chance) {
					setup_time = 0;
				}
				processing_time *= order.size;
				task_buffer.add(processing_time, setup_time, order.family_name);
			}
			job_buffer.push(std::format("Order #{}", i++), order.release, order.release, std::move(task_buffer.tasks()), order.weight);
		}

		/* Cmax estimate */{
			sl::JobBuffer copy = job_buffer;
			sl::FlexibleFlowShop solver(production_line, std::move(copy));
			const double Cmax = solver.bpss().makespan();
			for (auto& job : *job_buffer.jobs()) {
				const double weight_zone = (weight_dist.b() - weight_dist.a() + 1) / (2 * job.weight());
				job.due_date(job.release_date() + Cmax / weight_zone);
			}
		}

		sl::FlexibleFlowShop ffshop(std::move(production_line), std::move(job_buffer));
		FFS_ASSERT(ffshop.validate());
		ffshop.dump(m_options.dataset_dir / std::format("{}.yaml", k));
	}
}
