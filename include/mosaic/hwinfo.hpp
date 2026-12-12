#pragma once
#include <cstdint>
#include <string>

namespace mosaic {

// Runtime hardware detection. Never assumes cores/RAM/ISA from compile flags.
// On x86_64 uses CPUID; on other arches reports features as unknown/false
// (callers must treat false as "not verified", not merely "absent" — for the
// AVX2 kernel gate, unverified means do-not-run-accelerated-path).
struct HwInfo {
    std::string cpu_brand;
    int physical_cores = 0;
    int logical_cores = 0;
    uint64_t ram_bytes = 0;
    uint64_t cache_line_bytes = 0;
    uint64_t l1d_bytes = 0, l2_bytes = 0, l3_bytes = 0; // 0 = unknown
    bool has_sse42 = false;
    bool has_avx = false;
    bool has_avx2 = false;
    bool has_avx512f = false;
    bool has_f16c = false;
    bool has_fma = false;
    bool has_aes = false;
    std::string os_name;      // e.g. "Darwin 25.6.0 x86_64"
    double memcpy_gbps = 0;   // measured by calibrate_memcpy()
    bool accel_kernel_ok() const { return has_avx2 && has_f16c && has_fma; }
};

HwInfo detect_hardware();
void calibrate_memcpy(HwInfo& hw, size_t bytes = 64ull * 1024 * 1024, int iters = 5);
std::string hwinfo_to_json(const HwInfo& hw);

} // namespace mosaic
