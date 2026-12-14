#pragma once
#include "types.hpp"
#include "compression.hpp"
#include <mutex>
#include <unordered_map>
#include <vector>
#include <string>

namespace mosaic {

struct BlockMeta {
    BlockId id;
    int token_start = 0;
    int token_count = 0;
    Tier tier = Tier::RAM;
    Codec codec = Codec::RAW;      // codec of resident blob (COMPRESSED_RAM / SSD payload)
    size_t ram_bytes = 0;          // bytes charged to RAM budget (0 when SSD/DROPPED)
    size_t ssd_bytes = 0;          // bytes stored on SSD (0 when not on SSD)
    uint64_t created_tick = 0;
    uint64_t last_access_tick = 0;
    int refcount = 0;
    bool sealed = false;           // sealed blocks are immutable (written once)
};

// Thread-safe KV block manager with RAM / compressed-RAM / SSD / dropped
// (recomputable) tiers. A coarse mutex guards all state (v1: correctness
// over parallelism; decode itself is single-sequence per ctx).
//
// Invariants:
//  - ram_used_ == sum of ram_bytes over blocks (maintained incrementally).
//  - A DROPPED block is valid only if its sequence token ids are retained
//    (set via set_sequence_tokens); materializing it without tokens or a
//    recompute callback fails loudly (returns false), never fabricates data.
//  - SSD payloads are crc32-checked on read; corruption → false return.
class BlockManager {
public:
    explicit BlockManager(ManagerConfig cfg);
    ~BlockManager();
    BlockManager(const BlockManager&) = delete;
    BlockManager& operator=(const BlockManager&) = delete;

    const ManagerConfig& config() const { return cfg_; }

    // --- lifecycle ---------------------------------------------------------
    // Store a sealed block in RAM. Fails if id exists or args invalid.
    bool put_block(const BlockId& id, int token_start, const float* k, const float* v, int token_count);
    bool erase_block(const BlockId& id);          // frees tier storage (+SSD file)
    void erase_sequence(uint64_t seq);
    bool has_block(const BlockId& id) const;
    bool get_meta(const BlockId& id, BlockMeta& out) const;
    size_t block_count() const;

    // --- access ------------------------------------------------------------
    // Materialize block values into caller buffers (each token_count*kv_dim).
    // Handles decompress / SSD read+verify / recompute transparently.
    // Returns false on any failure (missing block, corrupt SSD, no recompute).
    bool get_block(const BlockId& id, float* k_out, float* v_out);
    // AUD-18: capacity-checked get. Capacity (floats per buffer) is verified
    // under the SAME lock acquisition as materialization, so a concurrent
    // erase+re-put with a larger block cannot overflow the caller buffer.
    bool get_block_cap(const BlockId& id, float* k_out, float* v_out, size_t capacity_floats_each);
    void touch(const BlockId& id);

    // --- tier movement (actual data movement, timed in stats) --------------
    bool demote_to_compressed(const BlockId& id, Codec codec); // RAM→COMPRESSED_RAM
    bool demote_to_ssd(const BlockId& id, Codec codec);        // RAM/COMPRESSED→SSD (frees RAM)
    // AUD-02: adopt validated orphan .bin blocks left by a previous manager
    // (restart recovery). Skips invalid/corrupt files; returns adopted count.
    size_t recover_ssd();
    bool demote_drop(const BlockId& id);                        // →DROPPED (tokens must exist)
    bool promote_to_ram(const BlockId& id);                     // any→RAM (materialized copy kept)

    // --- sequences / recompute ---------------------------------------------
    void set_sequence_tokens(uint64_t seq, const std::vector<int>& tokens);
    bool has_sequence_tokens(uint64_t seq, int need_tokens) const;
    std::vector<int> sequence_tokens(uint64_t seq) const;
    void set_recompute_fn(RecomputeFn fn);
    // Recompute a whole token range (all layers) via callback; cache results
    // into blocks (RAM tier). Used on switch-in for dropped sequences.
    bool recompute_range(uint64_t seq, int tok_start, int tok_count);

    // --- accounting / stats --------------------------------------------------
    size_t ram_used() const;
    size_t ssd_used() const;
    size_t ram_budget() const { return cfg_.ram_budget_bytes; }
    bool over_budget() const { return ram_used() > cfg_.ram_budget_bytes; }
    TierStats stats() const;
    void record_decision_compute(double seconds); // controller ranking time (C4)
    std::vector<BlockMeta> all_metas() const; // snapshot, sorted by id

private:
    struct Block {
        BlockMeta meta;
        std::vector<float> ram;          // valid when tier==RAM
        std::vector<uint8_t> blob;       // valid when tier==COMPRESSED_RAM
        std::string ssd_path;            // valid when tier==SSD
    };
    bool ssd_write(const BlockId& id, Codec codec, const uint8_t* data, size_t bytes, std::string& path_out);
    bool ssd_read(const std::string& path, std::vector<uint8_t>& out);
    bool ssd_peek_header(const std::string& path, BlockId& id_out, int& token_start,
                         int& token_count, Codec& codec_out, uint64_t& payload_bytes);
    bool materialize_locked(Block& b, float* k_out, float* v_out);
    bool get_block_locked(Block& b, float* k_out, float* v_out);  // mu_ held by caller
    bool encode_current_locked(Block& b, Codec codec, std::vector<uint8_t>& blob_out);
    void charge_locked(Block& b); // recompute ram_bytes/ssd_bytes from storage

    ManagerConfig cfg_;
    mutable std::mutex mu_;
    std::unordered_map<BlockId, Block, BlockIdHash> blocks_;
    std::unordered_map<uint64_t, std::vector<int>> seq_tokens_;
    RecomputeFn recompute_fn_;
    size_t ram_used_ = 0;
    size_t ssd_used_ = 0;
    uint64_t tick_ = 0;
    TierStats stats_;
};

} // namespace mosaic
