#pragma once

#include <source_location>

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
#ifdef __cpp_lib_debugging
#include <debugging>
namespace _internal
{
	inline void _assert(const bool result, const std::string_view expression, const std::source_location location = std::source_location::current())
	{
		if constexpr (is_debug) {
			if (!result) {
				std::println(std::cerr, "\033[2m| {}:{}:{}", location.file_name(), location.line(), location.column());
				std::println(std::cerr, "| in '{}':\033[0m", location.function_name());
				GlobalLogger::fatal(1, "ASSERTION FAILED: {}", expression);
				std::breakpoint();
			}
		}
	}
}

#define FFS_UNREACHABLE do { FFS_INTERNAL_ERROR("should not have reached"); std::breakpoint(); } while (false)

#else
#include <csignal>
namespace _internal
{
	inline void _assert(const bool result, const std::string_view expression, const std::source_location location = std::source_location::current())
	{
		if constexpr (is_debug) {
			if (!result) {
				std::println(std::cerr, "\033[2m| {}:{}:{}", location.file_name(), location.line(), location.column());
				std::println(std::cerr, "| in '{}':\033[0m", location.function_name());
				GlobalLogger::fatal(1, "ASSERTION FAILED: {}", expression);
				std::raise(SIGTRAP);
			}
		}
	}
}

#define FFS_UNREACHABLE do { FFS_INTERNAL_ERROR("should not have reached"); std::raise(SIGTRAP); } while (false)

#endif


#define FFS_ASSERT(expression) ::_internal::_assert(static_cast<bool>(expression), #expression)