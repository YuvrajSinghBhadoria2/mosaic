# MOSAIC — Testing

## C++ unit tests (dependency-free runner)
```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j
./build/mosaic_tests        # 68 checks: hwinfo, pressure, codecs (exact/lossy bounds,
                            # corrupt-zlib), RAM accounting, SSD round-trip + crc
                            # corruption rejection, write-failure injection, fp16
                            # demote/promote, drop+recompute mock, controller budget
                            # enforcement, 4-thread concurrency hammer, cost model.
```

## Sanitizer run
```bash
cmake -S . -B build-asan -DMOSAIC_SANITIZERS=ON -DCMAKE_BUILD_TYPE=Debug
cmake --build build-asan -j && ./build-asan/mosaic_tests
```

## Python integration checks
```bash
cp build/libq8.dylib vendor/torchless/kernels/libq8.dylib
cp build/libmosaic.dylib ./libmosaic.dylib
python3 benchmarks/baseline_check.py --n 16
# oracle-vs-native argmax agreement + every policy switch round-trip vs RAM-only
```

## Fresh-build verification (release gate)
```bash
rm -rf build_fresh && cmake -S . -B build_fresh -DCMAKE_BUILD_TYPE=Release
cmake --build build_fresh -j && ./build_fresh/mosaic_tests && ./build_fresh/hw_probe
```
Record date + result in EXECUTION_LOG.md when done.
