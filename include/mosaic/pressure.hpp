#pragma once
#include <cstdint>
#include <string>

namespace mosaic {

// Memory-pressure monitor. Portable: macOS via host_statistics64 (VM page
// accounting) / Linux via /proc/meminfo. Returns a ratio in [0,1]:
// 0 = essentially idle, 1 = exhausted (compressor/swap saturated).
// This is a HEURISTIC signal for the controller, NOT a kernel guarantee;
// MOSAIC's hard constraint is its own byte budget, always enforced exactly.
class PressureMonitor {
public:
    double pressure_ratio() const;
    // Raw counters for logging (pages). Best-effort, 0 if unavailable.
    struct Raw { uint64_t free_pages=0, active_pages=0, inactive_pages=0,
                        speculative_pages=0, compressor_pages=0, page_size=0; };
    Raw raw() const;
};

// Linux PSI snapshot (/proc/pressure/memory); available=false off-Linux.
struct PsiSnapshot {
    bool available = false;
    double some_avg10 = 0, some_avg60 = 0, some_avg300 = 0;
    double full_avg10 = 0, full_avg60 = 0, full_avg300 = 0;
    long long some_total_us = 0, full_total_us = 0;
};
bool parse_psi_snapshot_text(const std::string& text, PsiSnapshot& out);
PsiSnapshot read_psi_snapshot();

} // namespace mosaic
