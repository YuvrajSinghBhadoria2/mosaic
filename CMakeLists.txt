set(CMAKE_POSITION_INDEPENDENT_CODE ON)  # -fPIC: required for libmosaic.so on Linux
cmake_minimum_required(VERSION 3.16)
project(mosaic CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
add_compile_options(-Wall -Wextra -Wno-unused-parameter)

option(MOSAIC_SANITIZERS "Build with ASan+UBSan" OFF)
option(MOSAIC_BUILD_TORCHLESS "Build vendored Torchless libq8" ON)

find_package(ZLIB REQUIRED)

add_library(mosaic_core STATIC
  src/hwinfo.cpp
  src/pressure.cpp
  src/compression.cpp
  src/block_manager.cpp
  src/cost_model.cpp
)
target_include_directories(mosaic_core PUBLIC include)
target_link_libraries(mosaic_core PUBLIC ZLIB::ZLIB)
find_package(Threads REQUIRED)
target_link_libraries(mosaic_core PUBLIC Threads::Threads)

add_library(mosaic_shared SHARED src/capi.cpp)
target_link_libraries(mosaic_shared PRIVATE mosaic_core)
set_target_properties(mosaic_shared PROPERTIES OUTPUT_NAME mosaic)

add_executable(hw_probe tools/hw_probe.cpp)
target_link_libraries(hw_probe PRIVATE mosaic_core)

enable_testing()
add_executable(mosaic_tests tests/test_main.cpp)
target_link_libraries(mosaic_tests PRIVATE mosaic_core)
add_test(NAME mosaic_tests COMMAND mosaic_tests)
# GAP-04: deterministic bounded fuzz smoke over codec_decode (see tests/fuzz_smoke.cpp)
add_executable(fuzz_smoke tests/fuzz_smoke.cpp)
target_link_libraries(fuzz_smoke PRIVATE mosaic_core)
add_test(NAME fuzz_smoke COMMAND fuzz_smoke 1 50000)

if(MOSAIC_SANITIZERS)
  foreach(tgt mosaic_core mosaic_shared hw_probe mosaic_tests fuzz_smoke)
    target_compile_options(${tgt} PRIVATE -fsanitize=address,undefined -fno-omit-frame-pointer)
    target_link_options(${tgt} PRIVATE -fsanitize=address,undefined)
  endforeach()
endif()

# Vendored Torchless kernel (patched copy; see vendor/torchless/README_PATCH.md)
if(MOSAIC_BUILD_TORCHLESS)
  find_program(CLANG clang REQUIRED)
  set(TORCHLESS_DYLIB ${CMAKE_CURRENT_BINARY_DIR}/libq8.dylib)
  if(APPLE)
    add_custom_command(
      OUTPUT ${TORCHLESS_DYLIB}
      COMMAND ${CLANG} -O3 -mavx2 -mf16c -mfma -dynamiclib
              -o ${TORCHLESS_DYLIB}
              ${CMAKE_CURRENT_SOURCE_DIR}/vendor/torchless/kernels/q8_gemv.c
              -lm -lpthread
      DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/vendor/torchless/kernels/q8_gemv.c
      COMMENT "Building vendored Torchless libq8.dylib (AVX2)")
    add_custom_target(torchless_lib ALL DEPENDS ${TORCHLESS_DYLIB})
  endif()
endif()
