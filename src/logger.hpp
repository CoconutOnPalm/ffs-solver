#pragma once

#include <mutex>
#include <string_view>
#include <format>
#include <print>
#include <iostream>

#include "macros.hpp"


namespace _internal
{
// TODO: move to a global declaration file
	#ifdef NDEBUG
#define FFS_RELEASE
	constexpr bool is_debug = false;
	constexpr bool is_release = true;
#else
#define FFS_DEBUG
	constexpr bool is_debug = true;
	constexpr bool is_release = false;
#endif
} // namespace _internal


namespace _internal
{
	
	class GlobalLogger
	{
	private:

		static inline std::mutex print_mutex;

		constexpr static inline const char* const CYAN = "\033[36m";	// info color
		constexpr static inline const char* const MAGENTA = "\033[35m";	// fatal error color
		constexpr static inline const char* const YELLOW = "\033[33m";	// warning color
		constexpr static inline const char* const RED = "\033[31m";		// error color
		constexpr static inline const char* const GREEN = "\033[32m";	// prefix
		constexpr static inline const char* const BLUE= "\033[34m";		// prefix

		constexpr static inline const char* const FAINT = "\033[2m";	// faint
		constexpr static inline const char* const RESET = "\033[0m";	// reset

	public:

		template <typename... Args>
		static void info(const std::format_string<Args...> format_str, Args&&... args)
		{
			if constexpr (is_release) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[INFO]{}: {}", CYAN, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void warning(const std::format_string<Args...> format_str, Args&&... args)
		{
			if constexpr (is_release) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[WARNING]{}: {}", YELLOW, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void error(const std::format_string<Args...> format_str, Args&&... args)
		{
			if constexpr (is_release) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[ERROR]{}: {}", RED, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void fatal(const int exit_code, const std::format_string<Args...> format_str, Args&&... args)
		{
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[FATAL]{}: {}", MAGENTA, RESET, std::format(format_str, std::forward<Args>(args)...));
			std::exit(exit_code);
		}

		template <typename... Args>
		static void internal_error(const std::string_view file, const uint32_t line, const std::format_string<Args...> format_str, Args&&... args)
		{
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, 
				"{}| {}:{}{}\n"
				"{}[INTERNAL ERROR]{}: {}", 
				FAINT, file, line, RESET,
				RED, RESET, std::format(format_str, std::forward<Args>(args)...));
		}


	private:

		GlobalLogger() = default;
		~GlobalLogger();

	};
	
} // namespace _internal
