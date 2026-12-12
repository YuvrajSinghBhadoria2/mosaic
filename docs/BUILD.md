# MOSAIC — Build

Requirements (verified on i7-9750H macOS): clang 21+, CMake 4.x, zlib
(system), Python 3.13 + numpy + regex. No GPU, no network needed for build
(models referenced from `~/open-discovery/torchless/models/` or set
`MOSAIC_MODEL` env var; see USAGE.md).

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
# produces: build/libmosaic.dylib, build/libmosaic_core.a,
#           build/mosaic_tests, build/hw_probe, build/libq8.dylib
cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib
cp build/libmosaic.dylib ./libmosaic.dylib
./build/mosaic_tests
./build/hw_probe
```

Options:
- `-DMOSAIC_SANITIZERS=ON` — ASan+UBSan build (tests).
- `-DMOSAIC_BUILD_TORCHLESS=OFF` — skip vendored kernel (C++ core only).

Fresh-build verification: see TESTING.md (clean-tree rebuild procedure).
