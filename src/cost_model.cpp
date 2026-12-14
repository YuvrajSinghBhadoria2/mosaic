#include "mosaic/cost_model.hpp"

#include <cmath>
#include <algorithm>
#include <cstdio>

namespace mosaic {
namespace {
constexpr double kAlpha = 0.2;
double ema_observe(double cur, uint64_t bytes, double seconds, bool& calibrated) {
    if (bytes == 0 || seconds <= 0) return cur;
    double rate = seconds / (double)bytes;
    if (!calibrated) { calibrated = true; return rate; }
    return cur * (1 - kAlpha) + rate * kAlpha;
}
}

static double effective_seconds(double seconds, double overhead_s) {
    double eff = seconds - overhead_s;
    double floor_s = seconds * 0.05;  // never let subtraction erase the signal
    return eff > floor_s ? eff : floor_s;
}

void CostModel::observe_ssd_read(uint64_t bytes, double seconds, double overhead_s) {
    double pred = predict_ssd_read((size_t)bytes);
    if (pred > 0 && seconds > 0) last_rel_err_ssd_read = std::fabs(seconds - pred) / seconds;
    obs_ssd_read++;
    ssd_read_s_per_byte = ema_observe(ssd_read_s_per_byte, bytes, effective_seconds(seconds, overhead_s), calibrated_ssd_read);
}
void CostModel::observe_ssd_write(uint64_t bytes, double seconds, double overhead_s) {
    ssd_write_s_per_byte = ema_observe(ssd_write_s_per_byte, bytes, effective_seconds(seconds, overhead_s), calibrated_ssd_write);
}
void CostModel::observe_compress(uint64_t bytes, double seconds, double overhead_s) {
    compress_s_per_byte = ema_observe(compress_s_per_byte, bytes, effective_seconds(seconds, overhead_s), calibrated_compress);
}
void CostModel::observe_decompress(uint64_t bytes, double seconds, double overhead_s) {
    obs_decompress++;
    decompress_s_per_byte = ema_observe(decompress_s_per_byte, bytes, effective_seconds(seconds, overhead_s), calibrated_decompress);
}
void CostModel::observe_recompute(uint64_t tokens, double seconds) {
    double pred = predict_recompute(tokens);
    if (pred > 0 && seconds > 0) last_rel_err_recompute = std::fabs(seconds - pred) / seconds;
    obs_recompute++;
    { double tk = (double)tokens;
      double eff = effective_seconds(seconds, recompute_quad_s_per_tok2 * tk * tk);
      recompute_s_per_token = ema_observe(recompute_s_per_token, tokens, eff, calibrated_recompute); }
}

void AdaptiveController::note_sequence_access(uint64_t, uint64_t) {
    // AUD-15: deprecated no-op (see header). Intentionally does nothing:
    // block last-access ticks encode recency; no sequence-level EMA exists.
}

int AdaptiveController::enforce_budget() {
    // AUD-16: sample OS pressure at decision time (logged via stats_json
    // os_pressure_ratio; does not alter demotion choices).
    last_os_pressure_ratio_ = PressureMonitor().pressure_ratio();
    // v2 (post-pilot fix): single-pass ranking. v1 rescanned + re-sorted all
    // candidates after EVERY demotion (O(n^2) with allocations), which
    // dominated place time in workload_shift v1 (see BENCHMARK_RESULTS.md).
    auto t_start = std::chrono::steady_clock::now();
    auto record_rank = [&]() {
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
        mgr_.record_decision_compute(dt);
    };
    int demoted = 0;
    if (!mgr_.over_budget()) { record_rank(); return 0; }
    {
        auto metas = mgr_.all_metas();
        if (metas.empty()) { record_rank(); return 0; }
        uint64_t now_tick_hint = 0;
        for (auto& m : metas) now_tick_hint = std::max(now_tick_hint, m.last_access_tick);
        struct Cand { BlockMeta meta; double score; Tier to; Codec codec; std::string action; double pred; size_t freed; };
        std::vector<Cand> cands;
        cands.reserve(metas.size());
        for (auto& m : metas) {
            if (m.tier == Tier::SSD || m.tier == Tier::DROPPED) continue;
            if (now_tick_hint - m.last_access_tick < min_residency_ && metas.size() > 1) continue;
            size_t raw = 2 * (size_t)m.token_count * (size_t)mgr_.config().kv_dim * 4;
            // AUD-13: only alt_ssd/alt_recompute are consumed below; the
            // DecisionRecord built here was discarded (the logged record is
            // constructed fresh for the chosen candidate). Use plain locals.
            const double alt_ssd_s = costs_.predict_ssd_write(raw) + costs_.predict_ssd_read(raw);
            const double alt_recompute_s = costs_.predict_recompute((uint64_t)(m.token_start + m.token_count));
            // Candidate actions with predicted RESTORE cost (not demote cost):
            struct Opt { Tier to; Codec codec; std::string action; double restore; size_t freed; bool lossy; };
            std::vector<Opt> opts;
            // SSD with RAW payload (lossless, safe fallback):
            opts.push_back({Tier::SSD, Codec::RAW, "ssd_raw", alt_ssd_s, m.ram_bytes, false});
            // Compressed RAM (decompress to restore; stays in budget accounting at blob size)
            {
                size_t enc = codec_encoded_size(Codec::ZLIB, 2 * (size_t)m.token_count, (size_t)mgr_.config().kv_dim);
                size_t freed = (m.ram_bytes > enc) ? (m.ram_bytes - enc) : 0;
                if (freed > 0) opts.push_back({Tier::COMPRESSED_RAM, Codec::ZLIB, "compress_zlib",
                                               costs_.predict_decompress(raw), freed, false});
            }
            if (allow_lossy_) {
                size_t enc = codec_encoded_size(Codec::FP16, 2 * (size_t)m.token_count, (size_t)mgr_.config().kv_dim);
                size_t freed = (m.ram_bytes > enc) ? (m.ram_bytes - enc) : 0;
                if (freed > 0) opts.push_back({Tier::COMPRESSED_RAM, Codec::FP16, "compress_fp16",
                                               costs_.predict_decompress(raw), freed, true});
                size_t enc8 = codec_encoded_size(Codec::INT8, 2 * (size_t)m.token_count, (size_t)mgr_.config().kv_dim);
                size_t freed8 = (m.ram_bytes > enc8) ? (m.ram_bytes - enc8) : 0;
                if (freed8 > 0) opts.push_back({Tier::COMPRESSED_RAM, Codec::INT8, "compress_int8",
                                                costs_.predict_decompress(raw), freed8, true});
            }
            // Drop + recompute (valid only with tokens; cost amortized per prefix)
            if (mgr_.has_sequence_tokens(m.id.seq, m.token_start + m.token_count)) {
                opts.push_back({Tier::DROPPED, Codec::RAW, "drop_recompute",
                                alt_recompute_s, m.ram_bytes, false});
            }
            for (auto& o : opts) {
                if (o.freed == 0) continue;
                double score = o.restore / (double)o.freed; // seconds per byte freed
                // Slight preference for lossless when scores tie (safety):
                if (!o.lossy) score *= 0.999;
                cands.push_back({m, score, o.to, o.codec, o.action, o.restore, o.freed});
            }
        }
        if (cands.empty()) { record_rank(); return demoted; } // cannot free more (all recent) — hard stop, no thrash
        std::sort(cands.begin(), cands.end(),
                  [](const Cand& a, const Cand& b){ return a.score < b.score; });
        record_rank(); // ranking compute ends here; demote loop below is data movement (C4)
        for (const Cand& best : cands) {
            if (!mgr_.over_budget()) break;
            bool ok = false;
            if (best.to == Tier::SSD) ok = mgr_.demote_to_ssd(best.meta.id, best.codec);
            else if (best.to == Tier::COMPRESSED_RAM) ok = mgr_.demote_to_compressed(best.meta.id, best.codec);
            else if (best.to == Tier::DROPPED) ok = mgr_.demote_drop(best.meta.id);
            if (!ok) break; // movement failed: stop (fallback: stay over budget, logged by caller)
            DecisionRecord rec;
            rec.seq = best.meta.id.seq; rec.layer = best.meta.id.layer; rec.block_idx = best.meta.id.block_idx;
            rec.action = best.action; rec.pred_cost_s = best.pred;
            rec.bytes_freed = best.freed;
            size_t rawb = 2 * (size_t)best.meta.token_count * mgr_.config().kv_dim * 4;
            rec.alt_ram_s = costs_.predict_ram_copy(rawb);
            rec.alt_ssd_s = costs_.predict_ssd_write(rawb) + costs_.predict_ssd_read(rawb);
            rec.alt_decomp_s = costs_.predict_decompress(rawb);
            rec.alt_recompute_s = costs_.predict_recompute((uint64_t)(best.meta.token_start + best.meta.token_count));
            rec.reason = "min predicted restore cost per byte freed (single-pass ranking v2)";
            log_.push_back(rec);
            demoted++;
        }
    }
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
    (void)dt;
    return demoted;
}

std::string AdaptiveController::log_csv() const {
    std::string s = "seq,layer,block_idx,action,pred_cost_s,bytes_freed,alt_ram_s,alt_ssd_s,alt_decomp_s,alt_recompute_s,reason\n";
    char buf[512];
    for (auto& r : log_) {
        std::snprintf(buf, sizeof(buf), "%llu,%d,%d,%s,%.9g,%zu,%.9g,%.9g,%.9g,%.9g,%s\n",
            (unsigned long long)r.seq, r.layer, r.block_idx, r.action.c_str(),
            r.pred_cost_s, r.bytes_freed, r.alt_ram_s, r.alt_ssd_s,
            r.alt_decomp_s, r.alt_recompute_s, r.reason.c_str());
        s += buf;
    }
    return s;
}

} // namespace mosaic
