#include "mosaic/hwinfo.hpp"
#include <unistd.h>  // sysconf/_SC_NPROCESSORS_ONLN (all platforms)
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <vector>

#if defined(__x86_64__) || defined(__i386__)
#include <cpuid.h>
#endif
#if defined(__APPLE__)
#include <sys/sysctl.h>
#include <sys/utsname.h>
#include <unistd.h>
#elif defined(__linux__)
#include <fstream>
#endif
#if defined(__APPLE__)
#include <mach/mach.h>
#endif

namespace mosaic {

HwInfo detect_hardware() {
    HwInfo hw;
#if defined(__APPLE__)
    auto sysctl_str = [](const char* name) -> std::string {
        char buf[256] = {0};
        size_t len = sizeof(buf);
        if (sysctlbyname(name, buf, &len, nullptr, 0) == 0) return std::string(buf);
        return {};
    };
    auto sysctl_u64 = [](const char* name) -> uint64_t {
        uint64_t v = 0; size_t len = sizeof(v);
        if (sysctlbyname(name, &v, &len, nullptr, 0) == 0) return v;
        return 0;
    };
    hw.cpu_brand = sysctl_str("machdep.cpu.brand_string");
    hw.physical_cores = (int)sysctl_u64("hw.physicalcpu");
    hw.logical_cores = (int)sysctl_u64("hw.logicalcpu");
    hw.ram_bytes = sysctl_u64("hw.memsize");
    hw.cache_line_bytes = sysctl_u64("hw.cachelinesize");
    hw.l1d_bytes = sysctl_u64("hw.l1dcachesize");
    hw.l2_bytes = sysctl_u64("hw.l2cachesize");
    hw.l3_bytes = sysctl_u64("hw.l3cachesize");
    // Feature string includes e.g. AVX2 (in leaf 7 list on this macOS).
    std::string feats = sysctl_str("machdep.cpu.features");
    std::string leaf7 = sysctl_str("machdep.cpu.leaf7_features");
    auto has = [&](const std::string& hay, const char* tok) {
        return hay.find(tok) != std::string::npos;
    };
    hw.has_avx = has(feats, "AVX1.0") || has(feats, "AVX");
    hw.has_avx2 = has(leaf7, "AVX2") || has(feats, "AVX2");
    hw.has_f16c = has(feats, "F16C");
    hw.has_fma = has(feats, "FMA");
    hw.has_sse42 = has(feats, "SSE4.2");
    hw.has_aes = has(feats, "AES");
    hw.has_avx512f = has(leaf7, "AVX512") || has(feats, "AVX512");
    struct utsname un {};
    if (uname(&un) == 0) hw.os_name = std::string(un.sysname) + " " + un.version + " " + un.machine;
#elif defined(__linux__)
    hw.logical_cores = (int)sysconf(_SC_NPROCESSORS_ONLN);
    std::ifstream f("/proc/cpuinfo");
    std::string line;
    while (std::getline(f, line)) {
        if (line.rfind("model name", 0) == 0 && hw.cpu_brand.empty()) {
            auto p = line.find(':');
            if (p != std::string::npos) hw.cpu_brand = line.substr(p + 2);
        }
        if (line.rfind("flags", 0) == 0) {
            hw.has_avx2 = line.find(" avx2") != std::string::npos;
            hw.has_avx512f = line.find(" avx512f") != std::string::npos;
            hw.has_f16c = line.find(" f16c") != std::string::npos;
            hw.has_fma = line.find(" fma") != std::string::npos;
            hw.has_avx = line.find(" avx ") != std::string::npos || hw.has_avx2;
            hw.has_sse42 = line.find("sse4_2") != std::string::npos;
        }
    }
    std::ifstream m("/proc/meminfo");
    std::string l;
    while (std::getline(m, l)) {
        if (l.rfind("MemTotal:", 0) == 0) {
            uint64_t kb = 0;
            std::sscanf(l.c_str(), "MemTotal: %llu kB", (unsigned long long*)&kb);
            hw.ram_bytes = kb * 1024;
        }
    }
    hw.os_name = "Linux";
    hw.physical_cores = hw.logical_cores;
#else
    hw.logical_cores = (int)sysconf(_SC_NPROCESSORS_ONLN);
    if (hw.logical_cores < 1) hw.logical_cores = 1;
    hw.physical_cores = hw.logical_cores;
    hw.os_name = "unknown";
#endif

#if defined(__x86_64__) || defined(__i386__)
    // CPUID cross-check (authoritative where available).
    unsigned int eax, ebx, ecx, edx;
    if (__get_cpuid_max(0, nullptr) >= 7) {
        __cpuid(1, eax, ebx, ecx, edx);
        hw.has_sse42 = hw.has_sse42 || (ecx & bit_SSE4_2);
        hw.has_avx = hw.has_avx || (ecx & bit_AVX);
        hw.has_f16c = hw.has_f16c || (ecx & bit_F16C);
        hw.has_fma = hw.has_fma || (ecx & bit_FMA);
        hw.has_aes = hw.has_aes || (ecx & bit_AES); // leaf-1 ECX (before leaf-7 overwrites)
        __cpuid(7, eax, ebx, ecx, edx);
        hw.has_avx2 = hw.has_avx2 || (ebx & bit_AVX2);
        hw.has_avx512f = hw.has_avx512f || (ebx & bit_AVX512F);
    }
    if (hw.cpu_brand.empty()) {
        // CPUID brand string fallback.
        char brand[49] = {0};
        unsigned int* p = (unsigned int*)brand;
        for (int i = 0; i < 3; i++) { __cpuid(0x80000002 + i, p[0], p[1], p[2], p[3]); p += 4; }
        hw.cpu_brand = brand;
    }
#endif
    if (hw.logical_cores <= 0) hw.logical_cores = 1;
    if (hw.physical_cores <= 0) hw.physical_cores = hw.logical_cores;
    return hw;
}

void calibrate_memcpy(HwInfo& hw, size_t bytes, int iters) {
    if (bytes == 0) bytes = 64ull * 1024 * 1024;
    if (iters < 1) iters = 1;
    std::vector<char> a(bytes), b(bytes);
    // Touch each page so the source buffer is faulted in before timing memcpy.
    // Use the runtime page size (not a hardcoded 4096) to match the actual OS
    // page granularity (e.g. 16KB on Apple Silicon, 4KB on x86_64 Linux).
    // Fallback to 4096 only if sysconf(_SC_PAGESIZE) fails; 4096 is the common
    // minimum page size and keeps the prior safe behavior as a last resort.
    long page = sysconf(_SC_PAGESIZE);
    const size_t stride = (page > 0) ? static_cast<size_t>(page) : static_cast<size_t>(4096);
    for (size_t i = 0; i < bytes; i += stride) a[i] = static_cast<char>(i);
    auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < iters; i++) std::memcpy(b.data(), a.data(), bytes);
    auto t1 = std::chrono::steady_clock::now();
    double s = std::chrono::duration<double>(t1 - t0).count();
    // volatile sink so the loop is not optimized away
    volatile char sink = b[bytes / 2];
    (void)sink;
    if (s > 0) hw.memcpy_gbps = (double)bytes * iters / s / 1e9;
}

std::string hwinfo_to_json(const HwInfo& hw) {
    char buf[1024];
    std::snprintf(buf, sizeof(buf),
        "{\"cpu_brand\":\"%s\",\"physical_cores\":%d,\"logical_cores\":%d,"
        "\"ram_bytes\":%llu,\"cache_line_bytes\":%llu,"
        "\"avx2\":%s,\"avx512f\":%s,\"f16c\":%s,\"fma\":%s,\"sse42\":%s,\"aes\":%s,"
        "\"accel_kernel_ok\":%s,\"memcpy_gbps\":%.3f,\"os\":\"%s\"}",
        hw.cpu_brand.c_str(), hw.physical_cores, hw.logical_cores,
        (unsigned long long)hw.ram_bytes, (unsigned long long)hw.cache_line_bytes,
        hw.has_avx2 ? "true" : "false", hw.has_avx512f ? "true" : "false",
        hw.has_f16c ? "true" : "false", hw.has_fma ? "true" : "false",
        hw.has_sse42 ? "true" : "false", hw.has_aes ? "true" : "false",
        hw.accel_kernel_ok() ? "true" : "false", hw.memcpy_gbps, hw.os_name.c_str());
    return buf;
}

} // namespace mosaic
