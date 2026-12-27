find_package(benchmark REQUIRED)

add_custom_target(run_benchmarks)
function(benchmark TARGET)
  add_executable(${TARGET}_benchmark EXCLUDE_FROM_ALL)
  configure_target(${TARGET}_benchmark ${ARGN})
  target_link_libraries(${TARGET}_benchmark PUBLIC benchmark::benchmark_main)
  add_dependencies(run_benchmarks ${TARGET}_benchmark)
  add_custom_command(TARGET run_benchmarks POST_BUILD COMMAND ${TARGET}_benchmark USES_TERMINAL)
endfunction()

benchmark(
  factorial
  SOURCES
  factorial.cpp
  LIBS
  core
)
