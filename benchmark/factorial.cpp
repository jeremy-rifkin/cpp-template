#include <cstddef>
#include <iterator>

#include <benchmark/benchmark.h>

#include "core/factorial.hpp"

static void Factorial(benchmark::State& state) {
    int numbers[] = {1, 0, 5, 10, 2, 7};
    std::size_t index = 0;
    for(auto _ : state) {
        benchmark::DoNotOptimize(factorial(numbers[index]));
        index = (index + 1) % std::size(numbers);
    }
}
BENCHMARK(Factorial);
