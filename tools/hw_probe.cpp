#include "mosaic/hwinfo.hpp"
#include "mosaic/pressure.hpp"
#include <cstdio>

int main() {
    auto hw = mosaic::detect_hardware();
    mosaic::calibrate_memcpy(hw);
    std::printf("%s\n", mosaic::hwinfo_to_json(hw).c_str());
    mosaic::PressureMonitor pm;
    auto r = pm.raw();
    std::printf("pressure_ratio=%.4f free_pages=%llu active=%llu inactive=%llu speculative=%llu compressor=%llu page_size=%llu\n",
                pm.pressure_ratio(),
                (unsigned long long)r.free_pages, (unsigned long long)r.active_pages,
                (unsigned long long)r.inactive_pages, (unsigned long long)r.speculative_pages,
                (unsigned long long)r.compressor_pages, (unsigned long long)r.page_size);
    return hw.accel_kernel_ok() ? 0 : 2; // 2 = AVX2 path unavailable (documented, not error)
}
