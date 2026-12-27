find_package(GTest REQUIRED)

add_custom_target(all_tests)
function(test TARGET)
  add_executable(${TARGET}_test EXCLUDE_FROM_ALL)
  configure_target(${TARGET}_test ${ARGN})
  target_link_libraries(${TARGET}_test PUBLIC gtest::gtest)
  add_test(NAME ${TARGET}_test COMMAND ${TARGET}_test)
  add_dependencies(all_tests ${TARGET}_test)
endfunction()

test(
  factorial
  SOURCES
  factorial.cpp
  LIBS
  core
)
