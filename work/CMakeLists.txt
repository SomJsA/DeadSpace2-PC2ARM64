cmake_minimum_required(VERSION 3.20)
project(ds2core CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_executable(ds2_host
  host/ds2_host.cpp
  core/ds2_core.cpp
  core/ds2_hash.cpp
  core/ds2_validate.cpp)
target_include_directories(ds2_host PRIVATE core)

if(MSVC)
  target_compile_options(ds2_host PRIVATE /W4 /utf-8 /O2)
  target_compile_definitions(ds2_host PRIVATE _CRT_SECURE_NO_WARNINGS)
else()
  target_compile_options(ds2_host PRIVATE -Wall -Wextra -O2)
endif()
