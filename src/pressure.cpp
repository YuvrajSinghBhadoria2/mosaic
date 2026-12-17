#include "mosaic/pressure.hpp"
#include <algorithm>
#include <sstream>

#if defined(__APPLE__)
#include <mach/mach.h>
#include <mach/vm_statistics.h>
#include <unistd.h>
#elif defined(__linux__)
#include <unistd.h>
#include <fstream>
#include <string>
#endif

namespace mosaic {

PressureMonitor::Raw PressureMonitor::raw() const {
    Raw r;
#if defined(__APPLE__)
    vm_statistics64_data_t vm {};
    mach_msg_type_number_t count = HOST_VM_INFO64_COUNT;
    if (host_statistics64(mach_host_self(), HOST_VM_INFO64,
                          (host_info64_t)&vm, &count) == KERN_SUCCESS) {
        r.page_size = (uint64_t)getpagesize();
        r.free_pages = vm.free_count;
        r.active_pages = vm.active_count;
        r.inactive_pages = vm.inactive_count;
        r.speculative_pages = vm.speculative_count;
        r.compressor_pages = vm.compressor_page_count;
    }
#elif defined(__linux__)
    std::ifstream f("/proc/meminfo");
    std::string line;
    const long ps = ::sysconf(_SC_PAGESIZE);
    r.page_size = (ps > 0) ? static_cast<uint64_t>(ps) : 4096;
    while (std::getline(f, line)) {
        auto get = [&](const char* key) -> uint64_t {
            if (line.rfind(key, 0) != 0) return 0;
            uint64_t kb = 0;
            std::sscanf(line.c_str() + std::string(key).size(), "%llu",
                        (unsigned long long*)&kb);
            return kb * 1024 / r.page_size;
        };
        r.free_pages += get("MemFree:");
        r.inactive_pages += get("Inactive:");
        // Linux has no direct compressor-page counter in this heuristic.
        r.compressor_pages += get("SwapCached:") + get("Shmem:");
    }
#endif
    return r;
}

double PressureMonitor::pressure_ratio() const {
    Raw r = raw();
    if (r.page_size == 0) return 0.0;
    double total = (double)(r.free_pages + r.active_pages + r.inactive_pages +
                            r.speculative_pages + r.compressor_pages);
    if (total <= 0) return 0.0;
    // Heuristic: reusable (free+inactive+speculative) counts against pressure;
    // compressor occupancy is the strongest pressure signal on macOS.
    double reusable = (double)(r.free_pages + r.inactive_pages + r.speculative_pages);
    double free_ratio = reusable / total;
    double compressor_ratio =
        (double)r.compressor_pages / std::max(1.0, (double)(r.active_pages + r.compressor_pages));
    double p = 0.6 * (1.0 - free_ratio) + 0.4 * compressor_ratio;
    return std::clamp(p, 0.0, 1.0);
}

bool parse_psi_snapshot_text(const std::string& text, PsiSnapshot& out) {
    out = PsiSnapshot{};
    std::istringstream iss(text);
    std::string kind;
    while (iss >> kind) {
        bool is_some = (kind == "some"), is_full = (kind == "full");
        if (!is_some && !is_full) continue;
        std::string tok;
        for (int i = 0; i < 4 && (iss >> tok); ++i) {
            auto eq = tok.find('=');
            if (eq == std::string::npos) continue;
            std::string key = tok.substr(0, eq), val = tok.substr(eq + 1);
            try {
                if (key == "avg10") { (is_some ? out.some_avg10 : out.full_avg10) = std::stod(val); out.available = true; }
                else if (key == "avg60") { (is_some ? out.some_avg60 : out.full_avg60) = std::stod(val); out.available = true; }
                else if (key == "avg300") { (is_some ? out.some_avg300 : out.full_avg300) = std::stod(val); out.available = true; }
                else if (key == "total") { (is_some ? out.some_total_us : out.full_total_us) = std::stoll(val); out.available = true; }
            } catch (...) {}
        }
    }
    return out.available;
}

PsiSnapshot read_psi_snapshot() {
    PsiSnapshot s;
#if defined(__linux__)
    std::ifstream f("/proc/pressure/memory");
    if (!f) return s;
    std::string text((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    parse_psi_snapshot_text(text, s);
#endif
    return s;
}

} // namespace mosaic
