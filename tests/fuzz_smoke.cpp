// GAP-04 fuzz smoke harness (deterministic, bounded): exercises
// codec_decode over (a) mutated valid encodings and (b) fully random blobs
// with bounded output dimensions. Any crash/abort under ASan/UBSan fails the
// run. Deterministic PRNG: same seed => same cases => reproducible.
// Usage: fuzz_smoke [seed] [iterations]   (defaults: 1 200000)
#include "mosaic/compression.hpp"
#include "mosaic/block_manager.hpp"
#include <algorithm>
#include <filesystem>
#include <fstream>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

using namespace mosaic;

static uint64_t rng_state = 1;
static uint64_t rnd() {  // xorshift64*
    uint64_t x = rng_state;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    rng_state = x;
    return x * 0x2545F4914F6CDD1DULL;
}

int main(int argc, char** argv) {
    uint64_t seed = argc > 1 ? strtoull(argv[1], nullptr, 10) : 1;
    long iters = argc > 2 ? atol(argv[2]) : 200000;
    rng_state = seed ? seed : 1;
    static const Codec codecs[4] = {Codec::RAW, Codec::ZLIB, Codec::FP16, Codec::INT8};
    long ok_count = 0, fail_count = 0;
    std::vector<float> in(64 * 64), out(64 * 64);
    for (long i = 0; i < iters; i++) {
        const size_t rows = 1 + rnd() % 64;
        const size_t cols = 1 + rnd() % 64;
        std::vector<uint8_t> blob;
        const Codec enc = codecs[rnd() % 4];
        if (rnd() % 2 == 0) {
            // mutate a valid encoding
            for (size_t j = 0; j < rows * cols; j++) in[j] = (float)((int)(rnd() % 2000) - 1000) * 0.01f;
            if (!codec_encode(enc, in.data(), rows, cols, blob)) continue;
            const size_t flips = rnd() % 16;
            for (size_t f = 0; f < flips && !blob.empty(); f++)
                blob[rnd() % blob.size()] ^= (uint8_t)(1 + rnd() % 255);
            if (rnd() % 8 == 0 && blob.size() > 2) blob.resize(rnd() % blob.size());  // truncate
        } else {
            blob.resize(rnd() % 4096);
            for (auto& b : blob) b = (uint8_t)rnd();
        }
        // decode with bounded dims (sometimes mismatched vs encode dims on purpose)
        const size_t drows = 1 + rnd() % 64;
        const size_t dcols = 1 + rnd() % 64;
        const Codec dec = codecs[rnd() % 4];
        std::fill(out.begin(), out.end(), 0.0f);
        const bool ok = codec_decode(dec, blob.data(), blob.size(), drows, dcols, out.data());
        if (ok) ok_count++; else fail_count++;
    }
    std::printf("fuzz_smoke seed=%llu iterations=%ld ok=%ld rejected=%ld (no crash)\n",
                (unsigned long long)seed, iters, ok_count, fail_count);

    // Phase 2 (GAP-04): SSD file fuzz via public BlockManager API. Demote a
    // block, mutate its on-disk bytes (header fields, CRC-covered payload,
    // truncation), then get_block must never crash. The payload_bytes field
    // (offset 40..47) is exempt from mutation: oversized-payload handling is
    // AUD-01's scope (regression-tested there); here it stays at its valid
    // value so allocations remain bounded by construction.
    {
        namespace fs = std::filesystem;
        const std::string dir = (fs::temp_directory_path() / "mosaic_fuzz_ssd").string();
        std::error_code ec; fs::remove_all(dir, ec); fs::create_directories(dir, ec);
        ManagerConfig cfg;
        cfg.ram_budget_bytes = 1ull << 30; cfg.ssd_dir = dir;
        cfg.kv_dim = 8; cfg.n_layers = 2; cfg.tokens_per_block = 16; cfg.ssd_fsync = false;
        const long ssd_iters = iters / 100 + 100;
        long ssd_ok = 0, ssd_rej = 0;
        std::vector<float> K(16 * 8), V(16 * 8), ko(16 * 8), vo(16 * 8);
        for (auto& x : K) x = 1.0f;
        for (auto& x : V) x = 2.0f;
        long ssd_exceptions = 0;
        try {
            for (long i = 0; i < ssd_iters; i++) {
              try {
                BlockManager mgr(cfg);
                const BlockId id{0, 0, 0};
                if (!mgr.put_block(id, 0, K.data(), V.data(), 16)) continue;
                if (!mgr.demote_to_ssd(id, Codec::RAW)) { mgr.erase_block(id); continue; }
                const std::string path = dir + "/blk_0_0_0.bin";
                std::vector<uint8_t> bytes;
                { std::ifstream f(path, std::ios::binary); bytes.assign(std::istreambuf_iterator<char>(f), {}); }
                if (bytes.size() > 56) {
                    const size_t flips = 1 + rnd() % 24;
                    for (size_t fl = 0; fl < flips; fl++) {
                        size_t off = rnd() % bytes.size();
                        if (off >= 40 && off < 48) continue;  // payload_bytes exempt (AUD-01 scope)
                        bytes[off] ^= (uint8_t)(1 + rnd() % 255);
                    }
                    if (rnd() % 4 == 0) bytes.resize(56 + rnd() % (bytes.size() - 56));  // truncate >= header
                    std::ofstream f(path, std::ios::binary | std::ios::trunc);
                    f.write(reinterpret_cast<const char*>(bytes.data()), (std::streamsize)bytes.size());
                }
                if (mgr.get_block(id, ko.data(), vo.data())) ssd_ok++; else ssd_rej++;
                mgr.erase_block(id);
              } catch (const std::exception& e) {
                ssd_exceptions++; ssd_rej++;
                std::printf("fuzz_smoke SSD iter exception (counted rejected): %s\n", e.what());
              }
            }
        } catch (const std::exception& e) {
            std::printf("fuzz_smoke SSD phase fatal exception: %s\n", e.what());
            return 1;
        }
        fs::remove_all(dir, ec);
        std::printf("fuzz_ssd seed=%llu iterations=%ld ok=%ld rejected=%ld exceptions=%ld (no crash)\n",
                    (unsigned long long)seed, ssd_iters, ssd_ok, ssd_rej, ssd_exceptions);
        if (ssd_exceptions > 0) return 1;
    }
    return 0;
}
