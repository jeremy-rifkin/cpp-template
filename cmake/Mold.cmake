include(cmake/ProjectIsTopLevel.cmake)
# mold only links ELF, so it's only looked for on Linux
if(PROJECT_IS_TOP_LEVEL AND CMAKE_SYSTEM_NAME STREQUAL "Linux")
  find_program(MOLD mold)
  if(MOLD)
    add_link_options(-fuse-ld=mold)
  endif()
endif()
