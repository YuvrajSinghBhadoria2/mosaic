#pragma once
#include <cstdint>
#include <cstddef>
#include <functional>
#include <string>
#include <vector>

namespace mosaic {

// A KV block: one layer's K and V for a contiguous token range of one sequence.
struct BlockId {
    uint64_t seq = 0;
    int layer = 0;
    int block_idx = 0;
    bool operator==(const BlockId& o) const {
        return seq == o.seq && layer == o.layer && block_idx == o.block_idx;
    }
    bool operator<(const BlockId& o) const {
        if (seq != o.seq) return seq < o.seq;
        if (layer != o.layer) return layer < o.layer;
        return block_idx < o.block_idx;
    }
};

struct BlockIdHash {
    std::size_t operator()(const BlockId& b) const noexcept {
        // splitmix64-ish mix
        uint64_t x = b.seq + 0x9e3779b97f4a7c15ull;
        x ^= (uint64_t)(uint32_t)(b.layer + 1) * 0xbf58476d1ce4e5b9ull;
        x ^= (uint64_t)(uint32_t)(b.block_idx + 1) * 0x94d049bb133111ebull;
        x ^= x >> 29; x *= 0xbf58476d1ce4e5b9ull; x ^= x >> 32;
        return (std::size_t)x;
    }
};

enum class Tier : int { RAM = 0, COMPRESSED_RAM = 1, SSD = 2, DROPPED = 3 };
enum class Codec : int { RAW = 0, ZLIB = 1, FP16 = 2, INT8 = 3 };

inline const char* tier_name(Tier t) {
    switch (t) {
        case Tier::RAM: return "ram";
        case Tier::COMPRESSED_RAM: return "compressed_ram";
        case Tier::SSD: return "ssd";
        case Tier::DROPPED: return "dropped_recompute";
    }
    return "?";
}
inline const char* codec_name(Codec c) {
    switch (c) {
        case Codec::RAW: return "raw";
        case Codec::ZLIB: return "zlib";
        case Codec::FP16: return "fp16";
        case Codec::INT8: return "int8";
    }
    return "?";
}
// Lossy codecs change values (error reported, never hidden). FP16 is
// near-lossless; INT8 is lossy. RAW/ZLIB are bit-exact.
inline bool codec_is_lossless(Codec c) { return c == Codec::RAW || c == Codec::ZLIB; }

// Recompute callback: fill K,V for tokens [tok_start, tok_start+tok_count)
// for ALL layers: k_out/v_out laid out [layer][token][kv_dim].
// Returns false on failure. Timing is measured by the caller (manager).
using RecomputeFn = std::function<bool(uint64_t seq, int tok_start, int tok_count,
                                       int n_layers, int kv_dim,
                                       float* k_out, float* v_out)>;

struct ManagerConfig {
    size_t ram_budget_bytes = 256ull * 1024 * 1024;
    std::string ssd_dir;                 // created if missing
    int kv_dim = 192;                    // per-token K (or V) float count
    int n_layers = 30;
    int tokens_per_block = 16;
    bool ssd_fsync = true;               // durability; costs latency (measured)
    bool ssd_nocache = false;            // macOS F_NOCACHE attempt when true
    // Test hooks (failure injection). Default off.
    bool inject_ssd_write_fail = false;
    bool inject_ssd_read_fail = false;
};

struct TierStats {
    uint64_t ssd_bytes_written = 0;
    uint64_t ssd_bytes_read = 0;
    uint64_t ssd_writes = 0;
    uint64_t ssd_reads = 0;
    double ssd_write_seconds = 0.0;
    double ssd_read_seconds = 0.0;
    uint64_t compress_ops = 0;
    uint64_t decompress_ops = 0;
    double compress_seconds = 0.0;
    double decompress_seconds = 0.0;
    // RES-01: byte counters so sync_costs can feed compress/decompress EMA
    // rates from measured deltas (previously decompress_bytes did not exist
    // and the controller's decompress rate stayed at its prior forever).
    uint64_t compress_bytes = 0;
    uint64_t decompress_bytes = 0;          // COMPRESSED_RAM + SSD-branch decodes (RES-01)
    double decompress_ram_seconds = 0.0;    // paired seconds for decompress_bytes
    uint64_t recompute_ops = 0;
    uint64_t recompute_tokens = 0;
    double recompute_seconds = 0.0;
    uint64_t decisions = 0;
    double decision_seconds = 0.0;
    // Controller ranking/compute time only (excludes demote data movement),
    // for preregistered C4 (<=2% e2e, per-decision p95 <=5ms). Durations are
    // per enforce_budget() call (single-pass ranking, v2).
    double decision_compute_seconds = 0.0;
    uint64_t decision_calls = 0;
    double decision_compute_max_s = 0.0;
    std::vector<double> decision_durations_s;
};

} // namespace mosaic
