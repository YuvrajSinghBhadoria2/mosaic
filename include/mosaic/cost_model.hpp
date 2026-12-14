#pragma once
#include "block_manager.hpp"
#include "pressure.hpp"
#include <string>
#include <vector>

namespace mosaic {

// Online-calibrated cost model. All costs in SECONDS (wall time).
// Each action cost is an EMA of measured (seconds / byte) or (seconds/token)
// rates; predictions = rate × size. Uncalibrated actions fall back to
// conservative defaults (labelled via `calibrated` flags) — never zero-cost.
struct CostModel {
    // rates (seconds per byte unless noted), EMA alpha = 0.2
    double ssd_read_s_per_byte = 2e-9;    // ~500 MB/s default prior
    double ssd_write_s_per_byte = 2e-9;
    double compress_s_per_byte = 5e-9;   // default prior (codec-dependent EMA below)
    double decompress_s_per_byte = 5e-9;
    double recompute_s_per_token = 6.22e-3; // RES-01 v4 G1 linear coef prior (was 1e-3, ~6x low); driver calibrates via observe
    double memcpy_s_per_byte = 1e-10;    // ~10 GB/s prior
    bool calibrated_ssd_read = false, calibrated_ssd_write = false;
    bool calibrated_compress = false, calibrated_decompress = false;
    bool calibrated_recompute = false;
    // prediction error tracking (relative error of last N observations)
    double last_rel_err_ssd_read = 0, last_rel_err_recompute = 0;
    uint64_t obs_ssd_read = 0, obs_decompress = 0, obs_recompute = 0;

    // overhead_s: expected fixed per-call overhead already included in
    // `seconds` (subtracted before EMA so predict's overhead term is not
    // double-counted; RES-01 follow-up from independent review).
    void observe_ssd_read(uint64_t bytes, double seconds, double overhead_s = 0.0);
    void observe_ssd_write(uint64_t bytes, double seconds, double overhead_s = 0.0);
    void observe_compress(uint64_t bytes, double seconds, double overhead_s = 0.0);
    void observe_decompress(uint64_t bytes, double seconds, double overhead_s = 0.0);
    void observe_recompute(uint64_t tokens, double seconds);

    // RES-01 per-call overhead terms, calibrated on Exp J v4 fresh grid
    // (F1 fits: ssd b=76.5us/block, decomp b~=10-24us/block; G1 recompute
    // a=6.22e-3 s/tok, b=7.26e-6 s/tok^2). Controller predicts per-BLOCK
    // costs, so overhead applies once per prediction. Write overhead is
    // unmeasured (restore-only grid) and intentionally left at 0.
    double ssd_read_overhead_s = 7.65e-5;
    double decompress_overhead_s = 1.0e-5;
    double recompute_quad_s_per_tok2 = 7.26e-6;
    double predict_ssd_read(size_t bytes) const { return ssd_read_s_per_byte * (double)bytes + ssd_read_overhead_s; }
    double predict_ssd_write(size_t bytes) const { return ssd_write_s_per_byte * (double)bytes; }
    double predict_compress(size_t bytes) const { return compress_s_per_byte * (double)bytes; }
    double predict_decompress(size_t bytes) const { return decompress_s_per_byte * (double)bytes + decompress_overhead_s; }
    double predict_recompute(uint64_t tokens) const {
        double t = (double)tokens;
        return recompute_s_per_token * t + recompute_quad_s_per_tok2 * t * t;
    }
    double predict_ram_copy(size_t bytes) const { return memcpy_s_per_byte * (double)bytes; }
};

struct DecisionRecord {
    uint64_t seq = 0;
    int layer = 0;
    int block_idx = 0;
    std::string action;          // retain_ram | compress_int8 | compress_fp16 | ssd | drop_recompute
    double pred_cost_s = 0;      // predicted restore cost if demoted (or retain cost 0)
    double alt_ram_s = 0, alt_ssd_s = 0, alt_decomp_s = 0, alt_recompute_s = 0;
    size_t bytes_freed = 0;
    std::string reason;
};

// Adaptive controller: when RAM is over budget, demote blocks with the
// smallest predicted restore-cost increase per byte freed (greedy), subject
// to: min-residency hysteresis, quality gate (lossy only if allowed),
// recompute only when tokens retained. Executes moves via BlockManager and
// returns/records decisions. Safe fallback when costs uncalibrated: SSD.
class AdaptiveController {
public:
    AdaptiveController(BlockManager& mgr, CostModel& costs)
        : mgr_(mgr), costs_(costs) {}
    void set_min_residency_ticks(uint64_t t) { min_residency_ = t; }
    void set_allow_lossy(bool v) { allow_lossy_ = v; }
    // Ensure ram_used <= budget (as much as possible). Returns #demoted.
    int enforce_budget();
    const std::vector<DecisionRecord>& log() const { return log_; }
    std::string log_csv() const;
    // DEPRECATED (AUD-15): retained only for API compatibility. This hook is
    // a deliberate no-op and is NOT used in ranking — per-block last-access
    // ticks already encode recency for enforce_budget(). The former
    // "per-sequence reuse EMA used for ranking" claim was inaccurate.
    // New code must not call this expecting an effect.
    void note_sequence_access(uint64_t seq, uint64_t now_tick);
    // AUD-16: OS pressure sampled at each enforce_budget() decision point
    // (-1 until first sampled). Observation only: demotion is driven by the
    // exact accounted RAM budget, never by this heuristic signal.
    double last_os_pressure_ratio() const { return last_os_pressure_ratio_; }

private:
    BlockManager& mgr_;
    CostModel& costs_;
    uint64_t min_residency_ = 4;
    bool allow_lossy_ = false;
    std::vector<DecisionRecord> log_;
    double last_os_pressure_ratio_ = -1.0;
};

} // namespace mosaic
