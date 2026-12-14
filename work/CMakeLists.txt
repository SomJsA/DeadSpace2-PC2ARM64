cmake_minimum_required(VERSION 3.20)
project(ds2core C CXX)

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

# Android-equivalent AOT module: the checked lift of one real PC function plus
# the guest runtime, built on the host with the same sources the APK uses.
set(DS2_AOT_BODY ${CMAKE_CURRENT_SOURCE_DIR}/build/aot/keyhash_body.c)
if(NOT EXISTS ${DS2_AOT_BODY})
  message(FATAL_ERROR
    "Missing ${DS2_AOT_BODY}. Run: python -B work/tools/lift_keyhash.py")
endif()
add_executable(ds2_aot_host
  host/aot_test.cpp
  aot/aot_runtime.cpp
  aot/recomp_state.cpp
  aot/recomp_core.cpp
  ${DS2_AOT_BODY})
target_include_directories(ds2_aot_host PRIVATE aot)
if(MSVC)
  target_compile_options(ds2_aot_host PRIVATE /W4 /utf-8 /O2)
  target_compile_definitions(ds2_aot_host PRIVATE _CRT_SECURE_NO_WARNINGS)
else()
  target_compile_options(ds2_aot_host PRIVATE -Wall -Wextra -O2)
endif()

# Startup-chain harness: 207 lifted functions + host stubs + the real PE image.
set(DS2_STARTUP_DIR ${CMAKE_CURRENT_SOURCE_DIR}/build/aot/startup)
if(EXISTS ${DS2_STARTUP_DIR}/startup_tables.c)
  file(GLOB DS2_STARTUP_SOURCES ${DS2_STARTUP_DIR}/generated/*.c)
  list(APPEND DS2_STARTUP_SOURCES
    ${DS2_STARTUP_DIR}/startup_tables.c)
  add_executable(ds2_startup_host
    aot/startup_harness.cpp
    aot/recomp_state.cpp
    aot/recomp_core.cpp
    ${DS2_STARTUP_SOURCES})
  target_include_directories(ds2_startup_host PRIVATE aot ${DS2_STARTUP_DIR})
  if(MSVC)
    target_compile_options(ds2_startup_host PRIVATE /W3 /utf-8 /O2)
    target_compile_definitions(ds2_startup_host PRIVATE _CRT_SECURE_NO_WARNINGS)
    target_link_options(ds2_startup_host PRIVATE /MAP)
  else()
    target_compile_options(ds2_startup_host PRIVATE -Wall -Wextra -O2)
  endif()
endif()
