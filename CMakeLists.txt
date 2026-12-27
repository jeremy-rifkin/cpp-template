cmake_minimum_required(VERSION 3.20)

include(cmake/PreventInSourceBuilds.cmake)

project(
  projectname
  LANGUAGES C CXX
)

include(cmake/ProjectIsTopLevel.cmake)
include(cmake/NinjaColor.cmake)
include(cmake/Ccache.cmake)
include(cmake/Mold.cmake)

# --------- Dependencies ---------

find_package(fmt REQUIRED)
find_package(spdlog REQUIRED)
find_package(lyra REQUIRED)
find_package(cpptrace REQUIRED)
find_package(libassert REQUIRED)

# --------- Presets ---------

if(MSVC)
  set(CMAKE_CXX_FLAGS_RELEASE "/O2 /DNDEBUG")
  set(CMAKE_C_FLAGS_RELEASE "/O2 /DNDEBUG")
  add_link_options(/DEBUG)
  # /DEBUG turns these two linker optimizations off by default
  string(APPEND CMAKE_EXE_LINKER_FLAGS_RELEASE " /OPT:REF /OPT:ICF")
else()
  set(CMAKE_CXX_FLAGS_RELEASE "-O3 -DNDEBUG -march=native")
  set(CMAKE_C_FLAGS_RELEASE "-O3 -DNDEBUG -march=native")
endif()

# --------- Options ---------

set(BUILD_TYPE_FLAGS "" CACHE STRING "Extra compile and link flags of the build type, from build.py")
add_compile_options(${BUILD_TYPE_FLAGS})
add_link_options(${BUILD_TYPE_FLAGS})

set(
  COMMON_LIBS
  fmt::fmt
  spdlog::spdlog
  cpptrace::cpptrace
  libassert::assert
  bfg::lyra
)

set(
  WARNING_FLAGS
  $<$<NOT:$<CXX_COMPILER_ID:MSVC>>:-Wall -Wextra -Werror=return-type -Wundef>
  $<$<CXX_COMPILER_ID:GNU>:-Wuseless-cast -Wmaybe-uninitialized>
  $<$<CXX_COMPILER_ID:MSVC>:/W4 /permissive->
)

set(
  FLAGS
  $<IF:$<CXX_COMPILER_ID:MSVC>,/Zi,-g>
  # libassert's gtest integration needs the standard-conforming preprocessor
  $<$<CXX_COMPILER_ID:MSVC>:/Zc:preprocessor>
)

set(STD cxx_std_23)

set(
  DEFINITIONS
  SPDLOG_FMT_EXTERNAL
)

# --------- Binary/Library Creation ---------

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR})

include(CheckIPOSupported)
check_ipo_supported(RESULT HAS_LTO)
if(HAS_LTO)
  set(CMAKE_INTERPROCEDURAL_OPTIMIZATION_RELEASE TRUE)
endif()

function(configure_target TARGET)
  cmake_parse_arguments(ARGUMENT "" "" "SOURCES;LIBS;FLAGS;DEFS" ${ARGN})
  target_sources(${TARGET} PRIVATE ${ARGUMENT_SOURCES})
  target_link_libraries(${TARGET} PUBLIC ${COMMON_LIBS} ${ARGUMENT_LIBS})
  target_compile_definitions(${TARGET} PUBLIC ${DEFINITIONS} ${ARGUMENT_DEFS})
  target_compile_options(${TARGET} PUBLIC ${WARNING_FLAGS} ${FLAGS} ${ARGUMENT_FLAGS})
  target_compile_features(${TARGET} PUBLIC ${STD})
  target_include_directories(${TARGET} PUBLIC ${PROJECT_SOURCE_DIR}/src)
endfunction()

function(binary TARGET)
  add_executable(${TARGET} main.cpp)
  configure_target(${TARGET} ${ARGN})
endfunction()

function(library TARGET)
  add_library(${TARGET} STATIC)
  configure_target(${TARGET} ${ARGN})
endfunction()

enable_testing()

add_subdirectory(src)
add_subdirectory(test)
add_subdirectory(benchmark)
