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
	
	enum class LogLevel : uint8_t {
		Debug,
		Info,
		Warning,
		Error,
		None,
	};

	class GlobalLogger
	{
	private:

		static inline std::mutex print_mutex;
		// bool m_destroyed{ false };

		constexpr static inline const char* const BLUE = "\033[34m";	// prefix
		constexpr static inline const char* const CYAN = "\033[36m";	// debug color
		constexpr static inline const char* const GREEN = "\033[32m";	// info color
		constexpr static inline const char* const YELLOW = "\033[33m";	// warning color
		constexpr static inline const char* const RED = "\033[31m";		// error color
		constexpr static inline const char* const MAGENTA = "\033[35m";	// fatal error color

		constexpr static inline const char* const FAINT = "\033[2m";	// faint
		constexpr static inline const char* const RESET = "\033[0m";	// reset

		static inline LogLevel log_level = is_debug ? LogLevel::Info : LogLevel::None;

	public:

		template <typename... Args>
		static void debug(const std::format_string<Args...> format_str, Args&&... args)
		{
			if constexpr (is_release) {
				return;
			}
			if (!in_level(LogLevel::Debug)) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[debug]{}: {}", CYAN, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void info(const std::format_string<Args...> format_str, Args&&... args)
		{
			if (!in_level(LogLevel::Info)) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[info]{}: {}", GREEN, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void warning(const std::format_string<Args...> format_str, Args&&... args)
		{
			if (!in_level(LogLevel::Warning)) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[warning]{}: {}", YELLOW, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void error(const std::format_string<Args...> format_str, Args&&... args)
		{
			if (!in_level(LogLevel::Error)) {
				return;
			}
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[error]{}: {}", RED, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void fatal(const std::format_string<Args...> format_str, Args&&... args)
		{
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, "{}[fatal]{}: {}", MAGENTA, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		template <typename... Args>
		static void internal_error(const std::string_view file, const uint32_t line, const std::format_string<Args...> format_str, Args&&... args)
		{
			std::lock_guard lock(print_mutex);
			std::println(std::cerr, 
				"{}| {}:{}{}\n"
				"{}{} {}[internal error]{}: {}", 
				FAINT, file, line, RESET, 
				PREFIX_COLOR, prefix,
				RED, RESET, std::format(format_str, std::forward<Args>(args)...));
		}

		static void set_level(const LogLevel level)
		{
			log_level = level;
		}


	private:

		GlobalLogger() = default;
		~GlobalLogger() = default;

		inline static bool in_level(const LogLevel level) {
			return static_cast<uint8_t>(level) >= static_cast<uint8_t>(log_level);
		}

	};
	
} // namespace _internal
