#include "mosaic/capi.h"
#include "mosaic/block_manager.hpp"
#include "mosaic/cost_model.hpp"
#include "mosaic/hwinfo.hpp"
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>

struct MosaicHandle {
    std::unique_ptr<mosaic::BlockManager> mgr;
    mosaic::CostModel costs;
    std::unique_ptr<mosaic::AdaptiveController> ctrl;
    std::mutex mu;
    // last synced tier-stat snapshots for delta calibration
    uint64_t last_ssd_read_bytes = 0, last_ssd_write_bytes = 0;
    uint64_t last_ssd_read_ops = 0;
    double last_ssd_read_s = 0, last_ssd_write_s = 0;
    uint64_t last_decomp_ops = 0;
    double last_decomp_s = 0;
    uint64_t last_decomp_bytes = 0;
    double last_decomp_ram_s = 0;
    uint64_t last_comp_bytes = 0;
    double last_comp_s = 0;
    uint64_t last_recomp_tokens = 0;
    double last_recomp_s = 0;
};

#define HOK(h) ((h) && (h)->mgr)

extern "C" {

int mosaic_accel_kernel_ok(void) {
    try { return mosaic::detect_hardware().accel_kernel_ok() ? 1 : 0; } catch (...) { return 0; }
}

int mosaic_psi_snapshot_json(char* buf, int cap) {
    try {
        if (!buf || cap <= 0) return 0;
        auto s = mosaic::read_psi_snapshot();
        return std::snprintf(buf, (size_t)cap,
            "{\"available\":%s,\"some_avg10\":%.3f,\"some_avg60\":%.3f,\"some_avg300\":%.3f,"
            "\"full_avg10\":%.3f,\"full_avg60\":%.3f,\"full_avg300\":%.3f,"
            "\"some_total_us\":%lld,\"full_total_us\":%lld}",
            s.available ? "true" : "false", s.some_avg10, s.some_avg60, s.some_avg300,
            s.full_avg10, s.full_avg60, s.full_avg300, s.some_total_us, s.full_total_us);
    } catch (...) { return 0; }
}

MosaicHandle* mosaic_create(unsigned long long ram_budget_bytes, const char* ssd_dir,
                            int kv_dim, int n_layers, int tokens_per_block,
                            int ssd_fsync, int ssd_nocache) {
    try {
        // AUD-12: invalid geometry fails loudly (nullptr) instead of silently
        // substituting defaults (192/30/16) — caller bugs must not become
        // wrong-geometry managers.
        if (kv_dim <= 0 || n_layers <= 0 || tokens_per_block <= 0) return nullptr;
        mosaic::ManagerConfig cfg;
        cfg.ram_budget_bytes = (size_t)ram_budget_bytes;
        cfg.ssd_dir = ssd_dir ? ssd_dir : "";
        cfg.kv_dim = kv_dim;
        cfg.n_layers = n_layers;
        cfg.tokens_per_block = tokens_per_block;
        cfg.ssd_fsync = ssd_fsync != 0;
        cfg.ssd_nocache = ssd_nocache != 0;
        std::unique_ptr<MosaicHandle> h(new MosaicHandle());
        h->mgr.reset(new mosaic::BlockManager(cfg));
        h->ctrl.reset(new mosaic::AdaptiveController(*h->mgr, h->costs));
        return h.release();
    } catch (...) {
        return nullptr;
    }
}

void mosaic_destroy(MosaicHandle* h) {
    try { delete h; } catch (...) {}
}

void mosaic_set_ram_budget(MosaicHandle* h, unsigned long long bytes) {
    try {
        if (!HOK(h)) return;
        // Budget lives in ManagerConfig (immutable after create in v1): enforce
        // via a shim — controller compares against mgr budget; to change budget
        // we recreate is overkill. Instead: store override in costs? Simplest
        // honest approach: keep budget in a handle field used by enforce wrapper.
        // (BlockManager::cfg_ is const-ref exposed; we cannot mutate. The Python
        // driver creates handles with the right budget per phase, OR we extend
        // ManagerConfig mutability here via const_cast on our own owned object.)
        auto* cfg = const_cast<mosaic::ManagerConfig*>(&h->mgr->config());
        cfg->ram_budget_bytes = (size_t)bytes;
    } catch (...) {}
}

void mosaic_set_allow_lossy(MosaicHandle* h, int allow) {
    try { if (HOK(h)) h->ctrl->set_allow_lossy(allow != 0); } catch (...) {}
}
void mosaic_set_min_residency(MosaicHandle* h, unsigned long long ticks) {
    try { if (HOK(h)) h->ctrl->set_min_residency_ticks(ticks); } catch (...) {}
}

void mosaic_set_recompute(MosaicHandle* h, MosaicRecomputeFn fn, void* user) {
    try {
        if (!HOK(h)) return;
        if (!fn) { h->mgr->set_recompute_fn(nullptr); return; }
        h->mgr->set_recompute_fn([fn, user](uint64_t seq, int ts, int tc, int nl, int kd,
                                            float* ko, float* vo) {
            return fn(user, (unsigned long long)seq, ts, tc, nl, kd, ko, vo) != 0;
        });
    } catch (...) {}
}

void mosaic_set_tokens(MosaicHandle* h, unsigned long long seq, const int* ids, int n) {
    try {
        if (!HOK(h) || !ids || n < 0) return;
        h->mgr->set_sequence_tokens(seq, std::vector<int>(ids, ids + n));
    } catch (...) {}
}

int mosaic_put_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                     int token_start, int token_count, const float* k, const float* v) {
    try {
        if (!HOK(h)) return 0;
        return h->mgr->put_block(mosaic::BlockId{seq, layer, block_idx}, token_start, k, v, token_count) ? 1 : 0;
    } catch (...) { return 0; }
}

int mosaic_get_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                     float* k_out, float* v_out) {
    try {
        if (!HOK(h)) return 0;
        return h->mgr->get_block(mosaic::BlockId{seq, layer, block_idx}, k_out, v_out) ? 1 : 0;
    } catch (...) { return 0; }
}

int mosaic_get_block_cap(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                         float* k_out, float* v_out, unsigned long long capacity_floats_each) {
    try {
        if (!HOK(h) || !k_out || !v_out) return 0;
        // Capacity checked inside BlockManager under the materialization lock
        // (no meta/get TOCTOU window). See BlockManager::get_block_cap.
        return h->mgr->get_block_cap(mosaic::BlockId{seq, layer, block_idx}, k_out, v_out,
                                     (size_t)capacity_floats_each) ? 1 : 0;
    } catch (...) { return 0; }
}

int mosaic_get_meta(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                    int* token_start, int* token_count, int* tier, int* codec,
                    unsigned long long* ram_bytes, unsigned long long* ssd_bytes) {
    try {
        if (!HOK(h)) return 0;
        mosaic::BlockMeta m;
        if (!h->mgr->get_meta(mosaic::BlockId{seq, layer, block_idx}, m)) return 0;
        if (token_start) *token_start = m.token_start;
        if (token_count) *token_count = m.token_count;
        if (tier) *tier = (int)m.tier;
        if (codec) *codec = (int)m.codec;
        if (ram_bytes) *ram_bytes = (unsigned long long)m.ram_bytes;
        if (ssd_bytes) *ssd_bytes = (unsigned long long)m.ssd_bytes;
        return 1;
    } catch (...) { return 0; }
}

int mosaic_erase_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx) {
    try {
        if (!HOK(h)) return 0;
        return h->mgr->erase_block(mosaic::BlockId{seq, layer, block_idx}) ? 1 : 0;
    } catch (...) { return 0; }
}
void mosaic_erase_sequence(MosaicHandle* h, unsigned long long seq) {
    try { if (HOK(h)) h->mgr->erase_sequence(seq); } catch (...) {}
}
int mosaic_block_count(MosaicHandle* h) {
    try { return HOK(h) ? (int)h->mgr->block_count() : 0; } catch (...) { return 0; }
}
unsigned long long mosaic_ram_used(MosaicHandle* h) {
    try { return HOK(h) ? h->mgr->ram_used() : 0; } catch (...) { return 0; }
}
unsigned long long mosaic_ssd_used(MosaicHandle* h) {
    try { return HOK(h) ? h->mgr->ssd_used() : 0; } catch (...) { return 0; }
}
int mosaic_over_budget(MosaicHandle* h) {
    try { return (HOK(h) && h->mgr->over_budget()) ? 1 : 0; } catch (...) { return 0; }
}

int mosaic_move_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                      int tier, int codec) {
    try {
        if (!HOK(h)) return 0;
        mosaic::BlockId id{seq, layer, block_idx};
        bool ok = false;
        switch ((mosaic::Tier)tier) {
            case mosaic::Tier::RAM: ok = h->mgr->promote_to_ram(id); break;
            case mosaic::Tier::COMPRESSED_RAM: ok = h->mgr->demote_to_compressed(id, (mosaic::Codec)codec); break;
            case mosaic::Tier::SSD: ok = h->mgr->demote_to_ssd(id, (mosaic::Codec)codec); break;
            case mosaic::Tier::DROPPED: ok = h->mgr->demote_drop(id); break;
        }
        return ok ? 1 : 0;
    } catch (...) { return 0; }
}

int mosaic_enforce_budget(MosaicHandle* h) {
    try {
        if (!HOK(h)) return 0;
        mosaic_sync_costs(h);
        return h->ctrl->enforce_budget();
    } catch (...) { return 0; }
}

void mosaic_observe_recompute(MosaicHandle* h, unsigned long long tokens, double seconds) {
    try { if (HOK(h)) h->costs.observe_recompute(tokens, seconds); } catch (...) {}
}
void mosaic_observe_ssd_read(MosaicHandle* h, unsigned long long bytes, double seconds) {
    try { if (HOK(h)) h->costs.observe_ssd_read(bytes, seconds); } catch (...) {}
}
void mosaic_observe_ssd_write(MosaicHandle* h, unsigned long long bytes, double seconds) {
    try { if (HOK(h)) h->costs.observe_ssd_write(bytes, seconds); } catch (...) {}
}
void mosaic_observe_decompress(MosaicHandle* h, unsigned long long bytes, double seconds) {
    try { if (HOK(h)) h->costs.observe_decompress(bytes, seconds); } catch (...) {}
}

int mosaic_decision_log(MosaicHandle* h, char* buf, int cap) {
    try {
        if (!HOK(h) || !buf || cap <= 0) return 0;
        std::string s = h->ctrl->log_csv();
        int n = (int)std::min<size_t>(s.size(), (size_t)cap - 1);
        std::memcpy(buf, s.data(), n);
        buf[n] = '\0';
        return n;
    } catch (...) { return 0; }
}

void mosaic_sync_costs(MosaicHandle* h) {
    try {
        if (!HOK(h)) return;
        auto st = h->mgr->stats();
        // AUD-13: decision p50/p95/mean were computed here and discarded
        // (mosaic_stats_json recomputes them for output). Removed dead work.
        if (st.ssd_bytes_read > h->last_ssd_read_bytes)
            h->costs.observe_ssd_read(st.ssd_bytes_read - h->last_ssd_read_bytes,
                                      st.ssd_read_seconds - h->last_ssd_read_s,
                                      (double)(st.ssd_reads - h->last_ssd_read_ops) * h->costs.ssd_read_overhead_s);
        if (st.ssd_bytes_written > h->last_ssd_write_bytes)
            h->costs.observe_ssd_write(st.ssd_bytes_written - h->last_ssd_write_bytes,
                                       st.ssd_write_seconds - h->last_ssd_write_s);
        if (st.recompute_tokens > h->last_recomp_tokens)
            h->costs.observe_recompute(st.recompute_tokens - h->last_recomp_tokens,
                                       st.recompute_seconds - h->last_recomp_s);
        // RES-01: feed compress/decompress EMA rates from measured deltas
        // (previously never observed: decompress rate stayed at prior 5e-9
        // forever, biasing controller choices against compressed tiers).
        if (st.decompress_bytes > h->last_decomp_bytes) {
            double ops = (double)(st.decompress_ops - h->last_decomp_ops);
            h->costs.observe_decompress(st.decompress_bytes - h->last_decomp_bytes,
                                        st.decompress_ram_seconds - h->last_decomp_ram_s,
                                        ops * h->costs.decompress_overhead_s);
        }
        if (st.compress_bytes > h->last_comp_bytes)
            h->costs.observe_compress(st.compress_bytes - h->last_comp_bytes,
                                      st.compress_seconds - h->last_comp_s);
        h->last_ssd_read_bytes = st.ssd_bytes_read; h->last_ssd_read_s = st.ssd_read_seconds;
        h->last_ssd_read_ops = st.ssd_reads;
        h->last_ssd_write_bytes = st.ssd_bytes_written; h->last_ssd_write_s = st.ssd_write_seconds;
        h->last_recomp_tokens = st.recompute_tokens; h->last_recomp_s = st.recompute_seconds;
        h->last_decomp_ops = st.decompress_ops; h->last_decomp_s = st.decompress_seconds;
        h->last_decomp_bytes = st.decompress_bytes; h->last_decomp_ram_s = st.decompress_ram_seconds;
        h->last_comp_bytes = st.compress_bytes; h->last_comp_s = st.compress_seconds;
    } catch (...) {}
}

int mosaic_stats_json(MosaicHandle* h, char* buf, int cap) {
    try {
        if (!HOK(h) || !buf || cap <= 0) return 0;
        mosaic_sync_costs(h);
        auto st = h->mgr->stats();
        double dec_p50 = 0, dec_p95 = 0, dec_mean = 0;
        if (!st.decision_durations_s.empty()) {
            auto durs = st.decision_durations_s;
            std::sort(durs.begin(), durs.end());
            dec_p50 = durs[durs.size() / 2];
            dec_p95 = durs[std::min(durs.size() - 1, (size_t)(0.95 * (double)durs.size()))];
            dec_mean = st.decision_compute_seconds / (double)std::max<size_t>(1, st.decision_calls);
        }
        auto metas = h->mgr->all_metas();
        uint64_t by_tier[4] = {0,0,0,0};
        uint64_t cnt_tier[4] = {0,0,0,0};
        for (auto& m : metas) {
            int t = (int)m.tier;
            if (t < 0 || t >= 4) continue;  // AUD-13: guard tier index (latent OOB)
            by_tier[t] += (t == (int)mosaic::Tier::SSD) ? m.ssd_bytes : m.ram_bytes;
            cnt_tier[t]++;
        }
        char tmp[3072];
        double ram_util = h->mgr->ram_budget() ? (double)h->mgr->ram_used() / (double)h->mgr->ram_budget() : 0.0;
        std::snprintf(tmp, sizeof(tmp),
            "{\"ram_used\":%llu,\"ram_budget\":%llu,\"ssd_used\":%llu,\"blocks\":%llu,"
            "\"tier_ram_blocks\":%llu,\"tier_comp_blocks\":%llu,\"tier_ssd_blocks\":%llu,\"tier_drop_blocks\":%llu,"
            "\"ssd_bytes_read\":%llu,\"ssd_bytes_written\":%llu,\"ssd_reads\":%llu,\"ssd_writes\":%llu,"
            "\"ssd_read_seconds\":%.6f,\"ssd_write_seconds\":%.6f,"
            "\"compress_ops\":%llu,\"compress_seconds\":%.6f,\"decompress_ops\":%llu,\"decompress_seconds\":%.6f,"
            "\"recompute_ops\":%llu,\"recompute_tokens\":%llu,\"recompute_seconds\":%.6f,"
            "\"cost_ssd_read_s_per_byte\":%.3e,\"cost_ssd_write_s_per_byte\":%.3e,"
            "\"cost_decompress_s_per_byte\":%.3e,\"cost_recompute_s_per_token\":%.3e,"
            "\"calibrated_ssd_read\":%d,\"calibrated_recompute\":%d,\"calibrated_compress\":%d,\"calibrated_decompress\":%d,\" decisions\":%llu,\"decisions\":%llu,"
            "\"ram_utilization\":%.6f,\"tier_ram_bytes\":%llu,\"tier_comp_bytes\":%llu,\"tier_ssd_bytes\":%llu,\"tier_drop_bytes\":%llu,"
            "\"decision_compute_seconds\":%.6f,\"decision_calls\":%llu,\"decision_compute_max_s\":%.6f,\"decision_p50_s\":%.6f,\"decision_p95_s\":%.6f,\"decision_mean_s\":%.6f,\"os_pressure_ratio\":%.6f}",
            (unsigned long long)h->mgr->ram_used(), (unsigned long long)h->mgr->ram_budget(),
            (unsigned long long)h->mgr->ssd_used(), (unsigned long long)metas.size(),
            (unsigned long long)cnt_tier[0], (unsigned long long)cnt_tier[1],
            (unsigned long long)cnt_tier[2], (unsigned long long)cnt_tier[3],
            (unsigned long long)st.ssd_bytes_read, (unsigned long long)st.ssd_bytes_written,
            (unsigned long long)st.ssd_reads, (unsigned long long)st.ssd_writes,
            st.ssd_read_seconds, st.ssd_write_seconds,
            (unsigned long long)st.compress_ops, st.compress_seconds,
            (unsigned long long)st.decompress_ops, st.decompress_seconds,
            (unsigned long long)st.recompute_ops, (unsigned long long)st.recompute_tokens, st.recompute_seconds,
            h->costs.ssd_read_s_per_byte, h->costs.ssd_write_s_per_byte,
            h->costs.decompress_s_per_byte, h->costs.recompute_s_per_token,
            h->costs.calibrated_ssd_read ? 1 : 0, h->costs.calibrated_recompute ? 1 : 0,
        h->costs.calibrated_compress ? 1 : 0, h->costs.calibrated_decompress ? 1 : 0,
            (unsigned long long)h->ctrl->log().size(), (unsigned long long)h->ctrl->log().size(),
            ram_util, (unsigned long long)by_tier[0], (unsigned long long)by_tier[1],
            (unsigned long long)by_tier[2], (unsigned long long)by_tier[3],
            st.decision_compute_seconds, (unsigned long long)st.decision_calls,
            st.decision_compute_max_s, dec_p50, dec_p95, dec_mean, h->ctrl->last_os_pressure_ratio());
        int n = (int)std::min<size_t>(std::strlen(tmp), (size_t)cap - 1);
        std::memcpy(buf, tmp, n); buf[n] = '\0';
        return n;
    } catch (...) { return 0; }
}

} // extern "C"
