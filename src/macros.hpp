#pragma once

#include <source_location>
#include <csignal>

#include "logger.hpp"


// Logs info message
#define FFS_INFO(msg, ...) 		::_internal::GlobalLogger::info(msg, ## __VA_ARGS__)
// Logs warning message
#define FFS_WARNING(msg, ...) 	::_internal::GlobalLogger::warning(msg, ## __VA_ARGS__)
// Logs error message - does not abort
#define FFS_ERROR(msg, ...) 	::_internal::GlobalLogger::error(msg, ## __VA_ARGS__)
// Logs error message - aborts
#define FFS_FATAL(exit_code, msg, ...) 	::_internal::GlobalLogger::fatal(exit_code, msg, ## __VA_ARGS__)
// Logs internal error message - aborts
#define FFS_INTERNAL_ERROR(msg, ...) ::_internal::GlobalLogger::internal_error(__FILE__, __LINE__, msg, ## __VA_ARGS__)
// Set log level
#define FFS_LOG_LEVEL(level) do { \
		::_internal::GlobalLogger::set_level(level); \
	} while (false)

// TODO: remove after full g++-16 support for the latest Ubuntu LTS
namespace _internal {

	template <typename... Args>
	void _assert(const bool result, const std::string_view expression, const std::source_location location, const std::format_string<Args...> format_str = "", Args&&... args)
	{
		if constexpr (is_debug) {
			if (!result) {
				std::string message = std::format(format_str, std::forward<Args>(args)...);
				GlobalLogger::fatal("ASSERTION FAILED: {}", expression);
				std::println(std::cerr, "\033[2m| {}:{}:{}", location.file_name(), location.line(), location.column());
				std::println(std::cerr, "| in '{}':\033[0m", location.function_name());
				if (!message.empty()) {
					std::println(std::cerr, "\033[2m| msg: {}\033[0m", std::move(message));
				}
#ifdef __cpp_lib_debugging
				if (std::is_debugger_present()) {
					std::breakpoint();
				} else {
					std::terminate();
				}
#else
				std::raise(SIGTRAP);
#endif
			}
		}
	}
}


#define FFS_ASSERT(expression, ...) ::_internal::_assert(static_cast<bool>(expression), #expression, std::source_location::current(), ## __VA_ARGS__)
