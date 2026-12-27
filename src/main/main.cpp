#include <cstdio>
#include <exception>
#include <string>
#include <typeinfo>

#include <cpptrace/cpptrace.hpp>
#include <cpptrace/from_current.hpp>
#include <fmt/format.h>
#include <fmt/ostream.h>
#include <lyra/lyra.hpp>
#include <spdlog/spdlog.h>

#include "core/factorial.hpp"

template<> struct fmt::formatter<lyra::cli> : ostream_formatter {};

int main(int argc, char** argv) CPPTRACE_TRY {
    bool show_help = false;
    std::string log_level = "info";
    int number = 0;
    auto cli = lyra::cli()
        | lyra::help(show_help)
        | lyra::opt(log_level, "log level")["--log-level"]("Spdlog log level")
            .choices("trace", "debug", "info", "warn", "err", "critical", "off")
        | lyra::opt(number, "number")["-n"]["--number"]("What number?").required();
    if(auto result = cli.parse({ argc, argv }); !result) {
        fmt::println(stderr, "Error in command line: {}", result.message());
        return 1;
    }
    if(show_help) {
        fmt::println("{}", cli);
        return 0;
    }
    spdlog::set_level(spdlog::level::from_str(log_level));

    spdlog::debug("Computing factorial of {}", number);
    fmt::println("Factorial: {}", factorial(number));
    return 0;
} CPPTRACE_CATCH(const std::exception& exception) {
    fmt::println(stderr, "Caught exception {}: {}", cpptrace::demangle(typeid(exception).name()), exception.what());
    cpptrace::from_current_exception().print();
    return 1;
}
