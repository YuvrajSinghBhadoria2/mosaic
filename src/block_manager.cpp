#include "mosaic/block_manager.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>

namespace mosaic {
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

static double secs_since(Clock::time_point t0) {
    return std::chrono::duration<double>(Clock::now() - t0).count();
}

// Exact encoded payload size for fixed-size codecs (overflow-checked).
// ZLIB is variable-size and returns false (decode-validation required).
static bool expected_payload_bytes(Codec c, int64_t token_count, int64_t kv_dim, uint64_t& out) {
    if (token_count <= 0 || kv_dim <= 0) return false;
    __int128 tc = token_count, kd = kv_dim, v = 0;
    switch (c) {
        case Codec::RAW: v = (__int128)8 * tc * kd; break;
        case Codec::FP16: v = (__int128)4 * tc * kd; break;
        case Codec::INT8: v = (__int128)2 * tc * (kd + 4); break;
        case Codec::ZLIB: return false;
    }
    if (v <= 0 || v > (__int128)UINT64_MAX) return false;
    out = (uint64_t)v;
    return true;
}

BlockManager::BlockManager(ManagerConfig cfg) : cfg_(std::move(cfg)) {
    if (!cfg_.ssd_dir.empty()) {
        std::error_code ec;
        fs::create_directories(cfg_.ssd_dir, ec);
        // Crash recovery: remove orphan temp files from interrupted atomic
        // writes (see ssd_write). Final .bin files are never touched here;
        // corrupt finals are detected by CRC on read, never silently used.
        if (fs::exists(cfg_.ssd_dir, ec)) {
            for (const auto& e : fs::directory_iterator(cfg_.ssd_dir, ec)) {
                const std::string name = e.path().filename().string();
                if (name.size() > 4 && name.compare(name.size() - 4, 4, ".tmp") == 0) {
                    fs::remove(e.path(), ec);
                }
            }
        }
    }
}
BlockManager::~BlockManager() {
    // SSD files are deleted on erase; leftovers on destruction are the
    // caller's responsibility (documented). No silent deletion here either:
    // destruction does not unlink files (blocks may be inspected post-mortem).
}

bool BlockManager::put_block(const BlockId& id, int token_start, const float* k,
                             const float* v, int token_count) {
    if (!k || !v || token_count <= 0 || token_start < 0) return false;
    std::lock_guard<std::mutex> lk(mu_);
    if (blocks_.count(id)) return false;
    Block b;
    b.meta.id = id;
    b.meta.token_start = token_start;
    b.meta.token_count = token_count;
    b.meta.tier = Tier::RAM;
    b.meta.codec = Codec::RAW;
    b.meta.sealed = true;
    b.meta.created_tick = ++tick_;
    b.meta.last_access_tick = tick_;
    size_t n = (size_t)token_count * (size_t)cfg_.kv_dim;
    b.ram.resize(2 * n);
    std::memcpy(b.ram.data(), k, n * 4);
    std::memcpy(b.ram.data() + n, v, n * 4);
    charge_locked(b);
    ram_used_ += b.meta.ram_bytes;
    blocks_.emplace(id, std::move(b));
    return true;
}

void BlockManager::charge_locked(Block& b) {
    size_t raw = 2 * (size_t)b.meta.token_count * (size_t)cfg_.kv_dim * 4;
    b.meta.ram_bytes = 0;
    b.meta.ssd_bytes = 0;
    if (b.meta.tier == Tier::RAM) b.meta.ram_bytes = raw;
    else if (b.meta.tier == Tier::COMPRESSED_RAM) b.meta.ram_bytes = b.blob.size();
    // Tier::SSD charges 0 here by design: ssd_bytes is set explicitly by
    // demote_to_ssd at write time (AUD-07: was a dead self-assign after the
    // zeroing above, which also misleadingly suggested preservation).
}

bool BlockManager::has_block(const BlockId& id) const {
    std::lock_guard<std::mutex> lk(mu_);
    return blocks_.count(id) > 0;
}

bool BlockManager::get_meta(const BlockId& id, BlockMeta& out) const {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    out = it->second.meta;
    return true;
}

size_t BlockManager::block_count() const {
    std::lock_guard<std::mutex> lk(mu_);
    return blocks_.size();
}

void BlockManager::touch(const BlockId& id) {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it != blocks_.end()) it->second.meta.last_access_tick = ++tick_;
}

std::vector<BlockMeta> BlockManager::all_metas() const {
    std::lock_guard<std::mutex> lk(mu_);
    std::vector<BlockMeta> v;
    v.reserve(blocks_.size());
    for (auto& kv : blocks_) v.push_back(kv.second.meta);
    std::sort(v.begin(), v.end(), [](const BlockMeta& a, const BlockMeta& b){ return a.id < b.id; });
    return v;
}

bool BlockManager::materialize_locked(Block& b, float* k_out, float* v_out) {
    size_t n = (size_t)b.meta.token_count * (size_t)cfg_.kv_dim;
    size_t rows = 2 * (size_t)b.meta.token_count;
    auto t0 = Clock::now();
    bool ok = false;
    if (b.meta.tier == Tier::RAM) {
        if (b.ram.size() == 2 * n) {
            std::memcpy(k_out, b.ram.data(), n * 4);
            std::memcpy(v_out, b.ram.data() + n, n * 4);
            ok = true;
        }
    } else if (b.meta.tier == Tier::COMPRESSED_RAM) {
        std::vector<float> tmp(2 * n);
        if (codec_decode(b.meta.codec, b.blob.data(), b.blob.size(), rows,
                         (size_t)cfg_.kv_dim, tmp.data())) {
            std::memcpy(k_out, tmp.data(), n * 4);
            std::memcpy(v_out, tmp.data() + n, n * 4);
            ok = true;
            stats_.decompress_bytes += 2 * (uint64_t)n * 4;  // RES-01
        }
        stats_.decompress_ops++;
        { double ds = secs_since(t0); stats_.decompress_seconds += ds; stats_.decompress_ram_seconds += ds; }
    } else if (b.meta.tier == Tier::SSD) {
        std::vector<uint8_t> blob;
        if (ssd_read(b.ssd_path, blob)) {
            std::vector<float> tmp(2 * n);
            if (codec_decode(b.meta.codec, blob.data(), blob.size(), rows,
                             (size_t)cfg_.kv_dim, tmp.data())) {
                std::memcpy(k_out, tmp.data(), n * 4);
                std::memcpy(v_out, tmp.data() + n, n * 4);
                ok = true;
                // RES-01: count SSD-branch decodes too, else the decompress
                // rate only calibrates when compressed tiers are restored
                // (chicken-and-egg: controller avoids them at the prior).
                // Blended across codecs actually restored; see commit notes.
                stats_.decompress_bytes += 2 * (uint64_t)n * 4;
            }
        }
        stats_.decompress_ops++;
        { double ds = secs_since(t0); stats_.decompress_seconds += ds; stats_.decompress_ram_seconds += ds; }
    } else if (b.meta.tier == Tier::DROPPED) {
        // Caller (get_block) handles recompute which needs cross-block range;
        // here single-block recompute via callback for just this block's range
        // is intentionally NOT done (replay cost is per-range, all layers).
        ok = false;
    }
    if (ok) b.meta.last_access_tick = ++tick_;
    return ok;
}

bool BlockManager::get_block_cap(const BlockId& id, float* k_out, float* v_out, size_t capacity_floats_each) {
    if (!k_out || !v_out) return false;
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    const size_t need = (size_t)it->second.meta.token_count * (size_t)cfg_.kv_dim;
    if (capacity_floats_each < need) return false;  // checked under same lock as materialization (AUD-18 TOCTOU fix)
    return get_block_locked(it->second, k_out, v_out);
}

bool BlockManager::get_block(const BlockId& id, float* k_out, float* v_out) {
    if (!k_out || !v_out) return false;
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    return get_block_locked(it->second, k_out, v_out);
}

bool BlockManager::get_block_locked(Block& b, float* k_out, float* v_out) {
    const BlockId id = b.meta.id;
    if (b.meta.tier == Tier::DROPPED) {
        // Recompute this block's full prefix range through the callback.
        if (!recompute_fn_) return false;
        auto& toks = seq_tokens_[id.seq];
        if ((int)toks.size() < b.meta.token_start + b.meta.token_count) return false;
        int from = 0, to = b.meta.token_start + b.meta.token_count;
        std::vector<float> kb((size_t)cfg_.n_layers * (to - from) * cfg_.kv_dim);
        std::vector<float> vb(kb.size());
        auto t0 = Clock::now();
        bool ok = recompute_fn_(id.seq, from, to - from, cfg_.n_layers, cfg_.kv_dim,
                                kb.data(), vb.data());
        stats_.recompute_seconds += secs_since(t0);
        stats_.recompute_ops++;
        stats_.recompute_tokens += (uint64_t)(to - from);
        if (!ok) return false;
        size_t n = (size_t)b.meta.token_count * cfg_.kv_dim;
        size_t off = (size_t)b.meta.token_start * cfg_.kv_dim;
        std::memcpy(k_out, kb.data() + (size_t)id.layer * (to - from) * cfg_.kv_dim + off, n * 4);
        std::memcpy(v_out, vb.data() + (size_t)id.layer * (to - from) * cfg_.kv_dim + off, n * 4);
        b.meta.last_access_tick = ++tick_;
        return true;
    }
    return materialize_locked(b, k_out, v_out);
}

bool BlockManager::encode_current_locked(Block& b, Codec codec, std::vector<uint8_t>& blob_out) {
    size_t rows = 2 * (size_t)b.meta.token_count;
    // Fast path: RAM + RAW needs no intermediate copy (v2 perf fix).
    if (b.meta.tier == Tier::RAM && codec == Codec::RAW) {
        auto t0 = Clock::now();
        blob_out.assign(reinterpret_cast<const uint8_t*>(b.ram.data()),
                        reinterpret_cast<const uint8_t*>(b.ram.data()) + b.ram.size() * 4);
        stats_.compress_seconds += secs_since(t0);
        stats_.compress_ops++;
        stats_.compress_bytes += (uint64_t)b.ram.size() * 4;  // RES-01
        return true;
    }
    std::vector<float> cur;
    const float* src = nullptr;
    if (b.meta.tier == Tier::RAM) { cur = b.ram; src = cur.data(); }
    else if (b.meta.tier == Tier::COMPRESSED_RAM) {
        cur.resize(2 * (size_t)b.meta.token_count * cfg_.kv_dim);
        if (!codec_decode(b.meta.codec, b.blob.data(), b.blob.size(), rows,
                          (size_t)cfg_.kv_dim, cur.data())) return false;
        src = cur.data();
    } else if (b.meta.tier == Tier::SSD) {
        std::vector<uint8_t> blob;
        if (!ssd_read(b.ssd_path, blob)) return false;
        cur.resize(2 * (size_t)b.meta.token_count * cfg_.kv_dim);
        if (!codec_decode(b.meta.codec, blob.data(), blob.size(), rows,
                          (size_t)cfg_.kv_dim, cur.data())) return false;
        src = cur.data();
    } else return false;
    auto t0 = Clock::now();
    bool ok = codec_encode(codec, src, rows, (size_t)cfg_.kv_dim, blob_out);
    stats_.compress_seconds += secs_since(t0);
    stats_.compress_ops++;
    if (ok) stats_.compress_bytes += (uint64_t)rows * (uint64_t)cfg_.kv_dim * 4;  // RES-01
    return ok;
}

bool BlockManager::demote_to_compressed(const BlockId& id, Codec codec) {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    Block& b = it->second;
    if (b.meta.tier == Tier::COMPRESSED_RAM && b.meta.codec == codec) return true;
    if (b.meta.tier == Tier::DROPPED) return false;
    size_t old_ram = b.meta.ram_bytes, old_ssd = b.meta.ssd_bytes;
    std::vector<uint8_t> blob;
    if (!encode_current_locked(b, codec, blob)) return false;
    if (b.meta.tier == Tier::SSD && !b.ssd_path.empty()) ::unlink(b.ssd_path.c_str());
    b.blob = std::move(blob);
    b.ram.clear(); b.ram.shrink_to_fit();
    b.ssd_path.clear();
    b.meta.tier = Tier::COMPRESSED_RAM;
    b.meta.codec = codec;
    b.meta.ssd_bytes = 0;
    b.meta.ram_bytes = b.blob.size();
    ram_used_ = ram_used_ - old_ram + b.meta.ram_bytes;
    ssd_used_ = (ssd_used_ >= old_ssd) ? ssd_used_ - old_ssd : 0;
    b.meta.last_access_tick = ++tick_;
    return true;
}

bool BlockManager::demote_to_ssd(const BlockId& id, Codec codec) {
    if (cfg_.ssd_dir.empty()) return false;
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    Block& b = it->second;
    if (b.meta.tier == Tier::DROPPED) return false;
    std::vector<uint8_t> blob;
    if (!encode_current_locked(b, codec, blob)) return false;
    std::string path;
    size_t old_ram = b.meta.ram_bytes, old_ssd = b.meta.ssd_bytes;
    if (!ssd_write(id, codec, blob.data(), blob.size(), path)) return false;
    if (!b.ssd_path.empty() && b.ssd_path != path) ::unlink(b.ssd_path.c_str());
    b.ssd_path = path;
    b.blob.clear(); b.blob.shrink_to_fit();
    b.ram.clear(); b.ram.shrink_to_fit();
    b.meta.tier = Tier::SSD;
    b.meta.codec = codec;
    b.meta.ram_bytes = 0;
    b.meta.ssd_bytes = blob.size();
    ram_used_ = ram_used_ - old_ram;
    ssd_used_ = ssd_used_ - old_ssd + b.meta.ssd_bytes;
    b.meta.last_access_tick = ++tick_;
    return true;
}

bool BlockManager::demote_drop(const BlockId& id) {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    Block& b = it->second;
    // Dropping is only valid when the prefix tokens are retained.
    auto tit = seq_tokens_.find(id.seq);
    if (tit == seq_tokens_.end() ||
        (int)tit->second.size() < b.meta.token_start + b.meta.token_count) return false;
    if (!b.ssd_path.empty()) ::unlink(b.ssd_path.c_str());
    ram_used_ -= b.meta.ram_bytes;
    ssd_used_ = (ssd_used_ >= b.meta.ssd_bytes) ? ssd_used_ - b.meta.ssd_bytes : 0;
    b.ram.clear(); b.ram.shrink_to_fit();
    b.blob.clear(); b.blob.shrink_to_fit();
    b.ssd_path.clear();
    b.meta.tier = Tier::DROPPED;
    b.meta.ram_bytes = 0;
    b.meta.ssd_bytes = 0;
    b.meta.last_access_tick = ++tick_;
    return true;
}

bool BlockManager::promote_to_ram(const BlockId& id) {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    Block& b = it->second;
    if (b.meta.tier == Tier::RAM) return true;
    size_t n = (size_t)b.meta.token_count * cfg_.kv_dim;
    std::vector<float> buf(2 * n);
    // materialize via temp buffers (recompute path handled by get_block logic)
    size_t rows = 2 * (size_t)b.meta.token_count;
    bool ok = false;
    if (b.meta.tier == Tier::COMPRESSED_RAM) {
        ok = codec_decode(b.meta.codec, b.blob.data(), b.blob.size(), rows,
                          (size_t)cfg_.kv_dim, buf.data());
    } else if (b.meta.tier == Tier::SSD) {
        std::vector<uint8_t> blob;
        ok = ssd_read(b.ssd_path, blob) &&
             codec_decode(b.meta.codec, blob.data(), blob.size(), rows,
                          (size_t)cfg_.kv_dim, buf.data());
    } else if (b.meta.tier == Tier::DROPPED) {
        if (!recompute_fn_) return false;
        int to = b.meta.token_start + b.meta.token_count;
        std::vector<float> kb((size_t)cfg_.n_layers * to * cfg_.kv_dim);
        std::vector<float> vb(kb.size());
        auto t0 = Clock::now();
        ok = recompute_fn_(id.seq, 0, to, cfg_.n_layers, cfg_.kv_dim, kb.data(), vb.data());
        stats_.recompute_seconds += secs_since(t0);
        stats_.recompute_ops++;
        stats_.recompute_tokens += (uint64_t)to;
        if (!ok) return false;
        size_t off = (size_t)b.meta.token_start * cfg_.kv_dim;
        std::memcpy(buf.data(), kb.data() + (size_t)id.layer * to * cfg_.kv_dim + off, n * 4);
        std::memcpy(buf.data() + n, vb.data() + (size_t)id.layer * to * cfg_.kv_dim + off, n * 4);
        ok = true;
    }
    if (!ok) return false;
    if (!b.ssd_path.empty()) { ::unlink(b.ssd_path.c_str()); ssd_used_ = (ssd_used_ >= b.meta.ssd_bytes) ? ssd_used_ - b.meta.ssd_bytes : 0; }
    size_t old_ram = b.meta.ram_bytes;
    b.blob.clear(); b.blob.shrink_to_fit();
    b.ssd_path.clear();
    b.ram = std::move(buf);
    b.meta.tier = Tier::RAM;
    b.meta.codec = Codec::RAW;
    b.meta.ram_bytes = 2 * n * 4;
    b.meta.ssd_bytes = 0;
    ram_used_ = ram_used_ - old_ram + b.meta.ram_bytes;
    b.meta.last_access_tick = ++tick_;
    return true;
}

bool BlockManager::recompute_range(uint64_t seq, int tok_start, int tok_count) {
    if (tok_count <= 0 || tok_start < 0) return false;
    // AUD-08: validate whole-block alignment BEFORE spending the callback
    // (previously the replay ran first and misaligned ranges were rejected
    // only afterwards, wasting the replay and truncating block indices).
    const int per = cfg_.tokens_per_block;
    if (per <= 0 || tok_count % per != 0 || tok_start % per != 0) return false;
    // AUD-08: copy the callback under the lock, invoke it unlocked (the
    // callback must not race set_recompute_fn, and holding mu_ across a
    // foreign callback risks deadlock if it re-enters the manager).
    RecomputeFn fn;
    {
        std::lock_guard<std::mutex> lk(mu_);
        fn = recompute_fn_;
    }
    if (!fn) return false;
    std::vector<float> kb((size_t)cfg_.n_layers * tok_count * cfg_.kv_dim);
    std::vector<float> vb(kb.size());
    auto t0 = Clock::now();
    bool ok = fn(seq, tok_start, tok_count, cfg_.n_layers, cfg_.kv_dim,
                 kb.data(), vb.data());
    {
        std::lock_guard<std::mutex> lk(mu_);
        stats_.recompute_seconds += secs_since(t0);
        stats_.recompute_ops++;
        stats_.recompute_tokens += (uint64_t)tok_count;
    }
    if (!ok) return false;
    for (int layer = 0; layer < cfg_.n_layers; layer++) {
        for (int off = 0; off < tok_count; off += per) {
            BlockId id{seq, layer, (tok_start + off) / per};
            size_t n = (size_t)per * cfg_.kv_dim;
            const float* ks = kb.data() + ((size_t)layer * tok_count + off) * cfg_.kv_dim;
            const float* vs = vb.data() + ((size_t)layer * tok_count + off) * cfg_.kv_dim;
            // put_block takes the lock; recompute_range does not hold it here.
            if (!has_block(id)) put_block(id, tok_start + off, ks, vs, per);
            else {
                // Refresh existing (e.g. DROPPED) block with recomputed values:
                // erase then put (bundles accounting correctly).
                erase_block(id);
                put_block(id, tok_start + off, ks, vs, per);
            }
            (void)n;
        }
    }
    return true;
}

bool BlockManager::erase_block(const BlockId& id) {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = blocks_.find(id);
    if (it == blocks_.end()) return false;
    if (!it->second.ssd_path.empty()) ::unlink(it->second.ssd_path.c_str());
    ram_used_ -= it->second.meta.ram_bytes;
    ssd_used_ = (ssd_used_ >= it->second.meta.ssd_bytes) ? ssd_used_ - it->second.meta.ssd_bytes : 0;
    blocks_.erase(it);
    return true;
}

void BlockManager::erase_sequence(uint64_t seq) {
    std::vector<BlockId> ids;
    {
        std::lock_guard<std::mutex> lk(mu_);
        for (auto& kv : blocks_) if (kv.first.seq == seq) ids.push_back(kv.first);
    }
    for (auto& id : ids) erase_block(id);
    std::lock_guard<std::mutex> lk(mu_);
    seq_tokens_.erase(seq);
}

void BlockManager::set_sequence_tokens(uint64_t seq, const std::vector<int>& tokens) {
    std::lock_guard<std::mutex> lk(mu_);
    seq_tokens_[seq] = tokens;
}

bool BlockManager::has_sequence_tokens(uint64_t seq, int need_tokens) const {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = seq_tokens_.find(seq);
    return it != seq_tokens_.end() && (int)it->second.size() >= need_tokens;
}

std::vector<int> BlockManager::sequence_tokens(uint64_t seq) const {
    std::lock_guard<std::mutex> lk(mu_);
    auto it = seq_tokens_.find(seq);
    return it == seq_tokens_.end() ? std::vector<int>{} : it->second;
}

void BlockManager::set_recompute_fn(RecomputeFn fn) {
    std::lock_guard<std::mutex> lk(mu_);
    recompute_fn_ = std::move(fn);
}

size_t BlockManager::ram_used() const { std::lock_guard<std::mutex> lk(mu_); return ram_used_; }
size_t BlockManager::ssd_used() const { std::lock_guard<std::mutex> lk(mu_); return ssd_used_; }
TierStats BlockManager::stats() const { std::lock_guard<std::mutex> lk(mu_); return stats_; }

void BlockManager::record_decision_compute(double seconds) {
    std::lock_guard<std::mutex> lk(mu_);
    stats_.decision_compute_seconds += seconds;
    stats_.decision_calls++;
    stats_.decision_compute_max_s = std::max(stats_.decision_compute_max_s, seconds);
    stats_.decision_durations_s.push_back(seconds);
}

// --- SSD file format -------------------------------------------------------
// Header (64 bytes, little-endian via memcpy of fields):
//   magic[8]="MOSAIC1\0", seq u64, layer i32, block_idx i32, token_start i32,
//   token_count i32, kv_dim i32, codec i32, payload_bytes u64, crc32 u32, pad
// Payload follows. crc32 covers payload only.
bool BlockManager::ssd_write(const BlockId& id, Codec codec, const uint8_t* data, size_t bytes, std::string& path_out) {
    if (cfg_.inject_ssd_write_fail) return false;
    char name[128];
    std::snprintf(name, sizeof(name), "/blk_%llu_%d_%d.bin",
                  (unsigned long long)id.seq, id.layer, id.block_idx);
    std::string path = cfg_.ssd_dir + name;
    const std::string tmp_path = path + ".tmp";  // atomic publish via rename
    int fd = ::open(tmp_path.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return false;
    struct Hdr { char magic[8]; uint64_t seq; int32_t layer, block_idx, token_start, token_count, kv_dim, codec; uint64_t payload_bytes; uint32_t crc; uint32_t pad; } h {};
    std::memcpy(h.magic, "MOSAIC1", 8);
    h.seq = id.seq; h.layer = id.layer; h.block_idx = id.block_idx;
    auto it = blocks_.find(id);
    h.token_start = (it != blocks_.end()) ? it->second.meta.token_start : 0;
    h.token_count = (it != blocks_.end()) ? it->second.meta.token_count : 0;
    h.kv_dim = cfg_.kv_dim;
    h.codec = (int32_t)codec; // AUD-02: record the real payload codec (was hardcoded 0/RAW)
    h.payload_bytes = bytes;
    h.crc = crc32_of(data, bytes);
    auto t0 = Clock::now();
    bool ok = true;
    size_t off = 0;
    const uint8_t* hp = reinterpret_cast<const uint8_t*>(&h);
    while (off < sizeof(h)) {
        ssize_t w = ::pwrite(fd, hp + off, sizeof(h) - off, (off_t)off);
        if (w <= 0) { ok = false; break; }
        off += (size_t)w;
    }
    size_t poff = 0;
    while (ok && poff < bytes) {
        ssize_t w = ::pwrite(fd, data + poff, bytes - poff, (off_t)(sizeof(h) + poff));
        if (w <= 0) { ok = false; break; }
        poff += (size_t)w;
    }
    if (ok && cfg_.ssd_fsync) { if (::fsync(fd) != 0) ok = false; }
    ::close(fd);
    stats_.ssd_write_seconds += secs_since(t0);
    if (ok && ::rename(tmp_path.c_str(), path.c_str()) != 0) ok = false;
    if (ok && cfg_.ssd_fsync) {
        int dfd = ::open(cfg_.ssd_dir.c_str(), O_RDONLY);
        if (dfd >= 0) { ::fsync(dfd); ::close(dfd); }
    }
    if (ok) {
        stats_.ssd_writes++;
        stats_.ssd_bytes_written += bytes + sizeof(h);
        path_out = path;
    } else {
        ::unlink(tmp_path.c_str());
    }
    return ok;
}

bool BlockManager::ssd_read(const std::string& path, std::vector<uint8_t>& out) {
    if (cfg_.inject_ssd_read_fail) return false;
    int fd = ::open(path.c_str(), O_RDONLY);
    if (fd < 0) return false;
#if defined(__APPLE__) && defined(F_NOCACHE)
    if (cfg_.ssd_nocache) (void)::fcntl(fd, F_NOCACHE, 1);
#endif
    struct Hdr { char magic[8]; uint64_t seq; int32_t layer, block_idx, token_start, token_count, kv_dim, codec; uint64_t payload_bytes; uint32_t crc; uint32_t pad; } h {};
    auto t0 = Clock::now();
    bool ok = true;
    size_t off = 0;
    uint8_t* hp = reinterpret_cast<uint8_t*>(&h);
    while (off < sizeof(h)) {
        ssize_t r = ::pread(fd, hp + off, sizeof(h) - off, (off_t)off);
        if (r <= 0) { ok = false; break; }
        off += (size_t)r;
    }
    if (ok && std::memcmp(h.magic, "MOSAIC1", 8) != 0) ok = false;
    // AUD-02: validate header fields (were ignored). Codec must be a known
    // enum, kv_dim must match this manager, token range must be sane.
    if (ok) {
        if (h.codec < 0 || h.codec > 3) ok = false;
        else if (h.kv_dim != (int32_t)cfg_.kv_dim) ok = false;
        else if (h.token_count <= 0 || h.token_start < 0) ok = false;
        else if (h.payload_bytes == 0) ok = false;
        else if (h.layer < 0 || (cfg_.n_layers > 0 && h.layer >= cfg_.n_layers)) ok = false;
        else if (h.block_idx < 0) ok = false;
        else if (h.token_count > (1 << 20)) ok = false;
        else if (h.codec != 1) {  // fixed-size codecs: exact payload size (ZLIB=1 is variable)
            uint64_t exp = 0;
            if (!expected_payload_bytes((Codec)h.codec, h.token_count, h.kv_dim, exp) || exp != h.payload_bytes) ok = false;
        }
    }
    if (ok) {
        struct stat st {};
        if (::fstat(fd, &st) != 0) ok = false;
        const uint64_t payload = h.payload_bytes;
        const uint64_t max_payload = 64ull * 1024ull * 1024ull;
        const uint64_t file_size = (st.st_size > 0) ? (uint64_t)st.st_size : 0;
        if (ok) {
            if (payload > max_payload) ok = false;
            else if (payload + (uint64_t)sizeof(h) < payload) ok = false;
            else if (payload + (uint64_t)sizeof(h) > file_size) ok = false;
        }
        if (!ok) { ::close(fd); return false; }
        out.resize((size_t)payload);
        size_t poff = 0;
        while (poff < (size_t)h.payload_bytes) {
            ssize_t r = ::pread(fd, out.data() + poff, (size_t)h.payload_bytes - poff,
                                (off_t)(sizeof(h) + poff));
            if (r <= 0) { ok = false; break; }
            poff += (size_t)r;
        }
        if (ok && crc32_of(out.data(), out.size()) != h.crc) ok = false; // corruption
    }
    ::close(fd);
    stats_.ssd_read_seconds += secs_since(t0);
    if (ok) { stats_.ssd_reads++; stats_.ssd_bytes_read += out.size() + sizeof(h); }
    return ok;
}

bool BlockManager::ssd_peek_header(const std::string& path, BlockId& id_out, int& token_start,
                                   int& token_count, Codec& codec_out, uint64_t& payload_bytes) {
    int fd = ::open(path.c_str(), O_RDONLY);
    if (fd < 0) return false;
    struct Hdr { char magic[8]; uint64_t seq; int32_t layer, block_idx, token_start, token_count, kv_dim, codec; uint64_t payload_bytes; uint32_t crc; uint32_t pad; } h {};
    size_t off = 0; bool ok = true;
    uint8_t* hp = reinterpret_cast<uint8_t*>(&h);
    while (off < sizeof(h)) {
        ssize_t r = ::pread(fd, hp + off, sizeof(h) - off, (off_t)off);
        if (r <= 0) { ok = false; break; }
        off += (size_t)r;
    }
    ::close(fd);
    if (!ok || std::memcmp(h.magic, "MOSAIC1", 8) != 0) return false;
    if (h.codec < 0 || h.codec > 3 || h.kv_dim != (int32_t)cfg_.kv_dim || h.token_count <= 0 || h.token_start < 0) return false;
    if (h.layer < 0 || (cfg_.n_layers > 0 && h.layer >= cfg_.n_layers) || h.block_idx < 0) return false;
    if (h.token_count > (1 << 20)) return false;
    id_out = BlockId{h.seq, h.layer, h.block_idx};
    token_start = h.token_start; token_count = h.token_count;
    codec_out = (Codec)h.codec; payload_bytes = h.payload_bytes;
    return true;
}

size_t BlockManager::recover_ssd() {
    if (cfg_.ssd_dir.empty()) return 0;
    std::lock_guard<std::mutex> lk(mu_);
    std::vector<std::string> files;
    std::error_code ec;
    for (const auto& e : fs::directory_iterator(cfg_.ssd_dir, ec)) {
        const std::string name = e.path().filename().string();
        if (name.rfind("blk_", 0) == 0 && name.size() > 4 &&
            name.compare(name.size() - 4, 4, ".bin") == 0)
            files.push_back(e.path().string());
    }
    size_t adopted = 0;
    for (const auto& path : files) {
        BlockId id{}; int ts = 0, tc = 0; Codec codec = Codec::RAW; uint64_t payload = 0;
        if (!ssd_peek_header(path, id, ts, tc, codec, payload)) continue;  // invalid: leave orphan, never fabricate
        if (blocks_.count(id)) continue;
        // Filename must encode the same id as the header (canonical-name check).
        {
            const std::string name = fs::path(path).filename().string();
            unsigned long long fseq = 0; int flayer = -1, fidx = -1; char extra = 0;
            int nscan = std::sscanf(name.c_str(), "blk_%llu_%d_%d%c", &fseq, &flayer, &fidx, &extra);
            if (nscan < 3 || (nscan == 4 && extra != '.')) continue;
            if (fseq != (unsigned long long)id.seq || flayer != id.layer || fidx != id.block_idx) continue;
        }
        std::vector<uint8_t> blob;
        if (!ssd_read(path, blob)) continue;  // CRC/size validation; skip corrupt
        if (codec == Codec::ZLIB) {
            // Decode-validate before adoption with a bounded output buffer:
            // adopted tc must imply <=64MiB decoded, else later get_block
            // allocation could be abused by a tampered header.
            __int128 decoded = (__int128)2 * tc * cfg_.kv_dim * 4;
            if (decoded <= 0 || decoded > (__int128)64 * 1024 * 1024) continue;
            std::vector<float> tmp((size_t)(2 * (size_t)tc * (size_t)cfg_.kv_dim));
            if (!codec_decode(codec, blob.data(), blob.size(), 2 * (size_t)tc,
                              (size_t)cfg_.kv_dim, tmp.data())) continue;
        }
        Block b;
        b.meta.id = id; b.meta.token_start = ts; b.meta.token_count = tc;
        b.meta.tier = Tier::SSD; b.meta.codec = codec; b.meta.sealed = true;
        b.meta.created_tick = ++tick_; b.meta.last_access_tick = tick_;
        b.meta.ssd_bytes = blob.size();
        b.ssd_path = path;
        blocks_[id] = std::move(b);
        ssd_used_ += blob.size();
        adopted++;
    }
    return adopted;
}

} // namespace mosaic
