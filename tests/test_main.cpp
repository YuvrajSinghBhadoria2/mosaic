// MOSAIC dependency-free test runner. Exit 0 = all pass. Prints PASS/FAIL per check.
#include "mosaic/hwinfo.hpp"
#include "mosaic/pressure.hpp"
#include "mosaic/compression.hpp"
#include "mosaic/block_manager.hpp"
#include "mosaic/cost_model.hpp"
#include <cmath>
#include <limits>
#include <cstdio>
#include <unistd.h>
#include <atomic>
#include <map>
#include <random>
#include <cstring>
#include <filesystem>
#include <thread>
#include <vector>

static int g_pass = 0, g_fail = 0;
#define CHECK(cond, name) do { \
    if (cond) { g_pass++; std::printf("PASS %s\n", name); } \
    else { g_fail++; std::printf("FAIL %s (line %d)\n", name, __LINE__); } } while (0)

using namespace mosaic;
namespace fs = std::filesystem;

static std::vector<float> randvec(size_t n, float scale, uint32_t seed) {
    std::mt19937 rng(seed);
    std::uniform_real_distribution<float> d(-scale, scale);
    std::vector<float> v(n);
    for (auto& x : v) x = d(rng);
    return v;
}
static bool exact_eq(const std::vector<float>& a, const std::vector<float>& b) {
    return a.size() == b.size() && std::memcmp(a.data(), b.data(), a.size()*4) == 0;
}
static double max_abs_err(const std::vector<float>& a, const std::vector<float>& b) {
    double m = 0;
    for (size_t i = 0; i < a.size() && i < b.size(); i++) m = std::max(m, (double)std::fabs(a[i]-b[i]));
    return m;
}

static ManagerConfig test_cfg(const std::string& dir, size_t budget = 1ull<<30) {
    ManagerConfig c;
    c.ram_budget_bytes = budget;
    c.ssd_dir = dir;
    c.kv_dim = 192;
    c.n_layers = 30;
    c.tokens_per_block = 16;
    c.ssd_fsync = false;
    return c;
}

int main() {
    std::string base = (fs::temp_directory_path() / "mosaic_test_ssd").string();  // portable (was macOS-only sandbox path)
    std::error_code ec; fs::remove_all(base, ec); fs::create_directories(base);

    // --- HW info ---
    {
        auto hw = detect_hardware();
        CHECK(hw.logical_cores >= 1, "hw.logical_cores>=1");
        CHECK(hw.ram_bytes > 0, "hw.ram_bytes>0");
        CHECK(!hw.cpu_brand.empty(), "hw.cpu_brand nonempty");
        calibrate_memcpy(hw, 8*1024*1024, 3);
        CHECK(hw.memcpy_gbps > 0.1, "hw.memcpy calibrated >0.1 GB/s");
        // Regression (AUD-22): calibrate_memcpy must work with non-page-multiple
        // buffer sizes and must not assume a 4096-byte page (stride uses
        // sysconf(_SC_PAGESIZE); 16KB on Apple Silicon, 4KB on x86_64).
        HwInfo hw2;
        calibrate_memcpy(hw2, (256 * 1024) + 137, 3);
        CHECK(hw2.memcpy_gbps > 0.1, "AUD-22 hw.memcpy non-page-multiple size calibrates");
        // Also exercise a sub-4KB buffer to ensure small sizes are handled.
        HwInfo hw3;
        calibrate_memcpy(hw3, 100, 2);
        CHECK(hw3.memcpy_gbps > 0.0, "AUD-22 hw.memcpy sub-page buffer calibrates");
        std::printf("  hw: %s\n", hwinfo_to_json(hw).c_str());
    }
    // --- AUD-17: SIMD gate predicate (unit-testable without non-AVX2 hw) ---
    {
        HwInfo hw;
        hw.has_avx2 = true; hw.has_f16c = true; hw.has_fma = true;
        CHECK(hw.accel_kernel_ok(), "AUD-17 accel ok when AVX2+F16C+FMA present");
        hw.has_avx2 = false;
        CHECK(!hw.accel_kernel_ok(), "AUD-17 accel refused without AVX2");
        hw.has_avx2 = true; hw.has_f16c = false;
        CHECK(!hw.accel_kernel_ok(), "AUD-17 accel refused without F16C");
        hw.has_f16c = true; hw.has_fma = false;
        CHECK(!hw.accel_kernel_ok(), "AUD-17 accel refused without FMA");
        // real detection must be self-consistent on this host
        auto real = detect_hardware();
        CHECK(real.accel_kernel_ok() == (real.has_avx2 && real.has_f16c && real.has_fma),
              "AUD-17 detect_hardware gate self-consistent");
    }
    // --- Pressure ---
    {
        PressureMonitor pm;
        double p = pm.pressure_ratio();
        CHECK(p >= 0.0 && p <= 1.0, "pressure in [0,1]");
        // AUD-09: page size must come from OS, not hardcoded 4096.
        auto raw = pm.raw();
        CHECK(raw.page_size > 0, "AUD-09 pressure page_size > 0");
#if defined(__APPLE__) || defined(__linux__)
        const long ps = ::sysconf(_SC_PAGESIZE);
        if (ps > 0) {
            CHECK(raw.page_size == static_cast<uint64_t>(ps), "AUD-09 pressure page_size matches sysconf");
        }
#endif
    }
    // --- Codecs ---
    {
        size_t rows = 32, rowlen = 192;
        auto data = randvec(rows*rowlen, 3.0f, 42);
        for (auto codec : {Codec::RAW, Codec::ZLIB}) {
            std::vector<uint8_t> blob;
            CHECK(codec_encode(codec, data.data(), rows, rowlen, blob), "codec encode lossless");
            std::vector<float> out(data.size());
            CHECK(codec_decode(codec, blob.data(), blob.size(), rows, rowlen, out.data()), "codec decode lossless");
            CHECK(exact_eq(data, out), codec == Codec::RAW ? "RAW exact" : "ZLIB exact");
        }
        {
            std::vector<uint8_t> blob;
            CHECK(codec_encode(Codec::FP16, data.data(), rows, rowlen, blob), "fp16 encode");
            CHECK(blob.size() == data.size()*2, "fp16 size 2x smaller");
            std::vector<float> out(data.size());
            CHECK(codec_decode(Codec::FP16, blob.data(), blob.size(), rows, rowlen, out.data()), "fp16 decode");
            CHECK(max_abs_err(data, out) < 0.01, "fp16 max err < 0.01 (|x|<=3)");
        }
        {
            std::vector<uint8_t> blob;
            CHECK(codec_encode(Codec::INT8, data.data(), rows, rowlen, blob), "int8 encode");
            double ratio = (double)blob.size() / (data.size()*4);
            CHECK(ratio > 0.24 && ratio < 0.27, "int8 ratio ~0.25");
            std::vector<float> out(data.size());
            CHECK(codec_decode(Codec::INT8, blob.data(), blob.size(), rows, rowlen, out.data()), "int8 decode");
            double e = max_abs_err(data, out);
            CHECK(e > 0 && e < 0.05, "int8 err bounded nonzero <0.05");
        }
        // AUD-14: corrupt INT8 scales (NaN/Inf/negative) must be rejected
        {
            std::vector<uint8_t> blob;
            CHECK(codec_encode(Codec::INT8, data.data(), rows, rowlen, blob), "aud14 int8 encode for tamper");
            auto tamper_scale = [&](float bad) {
                std::vector<uint8_t> b2 = blob;
                std::memcpy(b2.data(), &bad, 4);  // first row scale
                std::vector<float> out(data.size(), 0.0f);
                return codec_decode(Codec::INT8, b2.data(), b2.size(), rows, rowlen, out.data());
            };
            const float nan_v = std::numeric_limits<float>::quiet_NaN();
            const float inf_v = std::numeric_limits<float>::infinity();
            CHECK(!tamper_scale(nan_v), "AUD-14 NaN scale rejected");
            CHECK(!tamper_scale(inf_v), "AUD-14 Inf scale rejected");
            CHECK(!tamper_scale(-1.0f), "AUD-14 negative scale rejected");
            CHECK(!tamper_scale(0.0f), "AUD-14 zero scale rejected");
            CHECK(!tamper_scale(1e31f), "AUD-14 huge scale rejected");
            std::vector<float> out(data.size());
            CHECK(codec_decode(Codec::INT8, blob.data(), blob.size(), rows, rowlen, out.data()),
                  "AUD-14 valid scales still decode");
        }
        // Corrupt blob must not decode as valid zlib data silently:
        {
            std::vector<uint8_t> blob;
            codec_encode(Codec::ZLIB, data.data(), rows, rowlen, blob);
            blob[0] ^= 0xFF; blob[1] ^= 0xFF;
            std::vector<float> out(data.size());
            CHECK(!codec_decode(Codec::ZLIB, blob.data(), blob.size(), rows, rowlen, out.data()),
                  "zlib corrupt blob rejected");
        }
    }
    // --- Block manager RAM round-trip + accounting ---
    {
        BlockManager mgr(test_cfg(base + "/ram"));
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 1), V = randvec((size_t)tok*kd, 2.0f, 2);
        BlockId id{1, 0, 0};
        CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "put RAM block");
        CHECK(!mgr.put_block(id, 0, K.data(), V.data(), tok), "duplicate put rejected");
        CHECK(mgr.ram_used() == 2ull*tok*kd*4, "ram accounting = payload");
        std::vector<float> ko((size_t)tok*kd), vo((size_t)tok*kd);
        CHECK(mgr.get_block(id, ko.data(), vo.data()), "get RAM block");
        CHECK(exact_eq(K, ko) && exact_eq(V, vo), "RAM round-trip exact");
        CHECK(!mgr.get_block(BlockId{9,9,9}, ko.data(), vo.data()), "get missing rejected");
        CHECK(mgr.erase_block(id), "erase block");
        CHECK(mgr.ram_used() == 0 && mgr.block_count() == 0, "accounting zero after erase");
        CHECK(!mgr.erase_block(id), "double erase rejected");
    }
    // --- SSD tier round-trip + corruption ---
    {
        BlockManager mgr(test_cfg(base + "/ssd"));
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 3), V = randvec((size_t)tok*kd, 2.0f, 4);
        BlockId id{2, 5, 1};
        CHECK(mgr.put_block(id, 16, K.data(), V.data(), tok), "ssd put");
        CHECK(mgr.demote_to_ssd(id, Codec::RAW), "demote to SSD");
        CHECK(mgr.ram_used() == 0 && mgr.ssd_used() > 0, "ssd accounting");
        std::vector<float> ko((size_t)tok*kd), vo((size_t)tok*kd);
        CHECK(mgr.get_block(id, ko.data(), vo.data()), "get from SSD");
        CHECK(exact_eq(K, ko) && exact_eq(V, vo), "SSD round-trip exact");
        // corrupt the file payload → get must fail (crc), never return garbage
        std::string path = base + "/ssd/blk_2_5_1.bin";
        {
            FILE* f = std::fopen(path.c_str(), "r+b");
            CHECK(f != nullptr, "open ssd file for corruption");
            if (f) { std::fseek(f, 100, SEEK_SET); std::fputc(0xAB, f); std::fclose(f); }
        }
        CHECK(!mgr.get_block(id, ko.data(), vo.data()), "corrupt SSD block rejected (crc)");
        mgr.erase_sequence(2);
        CHECK(mgr.block_count() == 0 && mgr.ssd_used() == 0, "erase_sequence cleans SSD accounting");
        CHECK(!fs::exists(path), "erase_sequence removes SSD file");
    }
    // --- AUD-01: corrupt header payload_bytes must fail cleanly (no OOM/crash) ---
    {
        BlockManager mgr(test_cfg(base + "/ssd_aud01"));
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 33), V = randvec((size_t)tok*kd, 2.0f, 44);
        BlockId id{21, 1, 0};
        CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "aud01 put");
        CHECK(mgr.demote_to_ssd(id, Codec::RAW), "aud01 demote to SSD");
        std::string path = base + "/ssd_aud01/blk_21_1_0.bin";
        // overwrite payload_bytes (u64 at offset 40) with absurd value
        {
            FILE* f = std::fopen(path.c_str(), "r+b");
            CHECK(f != nullptr, "aud01 open file for corruption");
            if (f) {
                uint64_t huge = (uint64_t)1 << 40; // 1 TiB
                std::fseek(f, 40, SEEK_SET);
                std::fwrite(&huge, sizeof(huge), 1, f);
                std::fclose(f);
            }
        }
        std::vector<float> ko((size_t)tok*kd), vo((size_t)tok*kd);
        CHECK(!mgr.get_block(id, ko.data(), vo.data()), "AUD-01 huge payload_bytes rejected cleanly");
        // also reject truncated/lying header (payload larger than file)
        {
            FILE* f = std::fopen(path.c_str(), "r+b");
            if (f) {
                uint64_t lying = 1024 * 1024; // 1MB but file is tiny
                std::fseek(f, 40, SEEK_SET);
                std::fwrite(&lying, sizeof(lying), 1, f);
                std::fclose(f);
            }
        }
        CHECK(!mgr.get_block(id, ko.data(), vo.data()), "AUD-01 truncated payload_bytes rejected cleanly");
        mgr.erase_sequence(21);
    }
    // --- AUD-02: real codec in header + restart recovery via recover_ssd ---
    {
        std::string dir = base + "/ssd_aud02";
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 55), V = randvec((size_t)tok*kd, 2.0f, 66);
        BlockId id{31, 2, 0};
        {
            BlockManager mgr(test_cfg(dir));
            CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "aud02 put");
            CHECK(mgr.demote_to_ssd(id, Codec::ZLIB), "aud02 demote zlib to SSD");
        }  // manager destroyed; .bin file remains (restart)
        // header codec field (offset 36) must record ZLIB=1, not hardcoded 0
        {
            FILE* f = std::fopen((dir + "/blk_31_2_0.bin").c_str(), "rb");
            CHECK(f != nullptr, "aud02 open ssd file");
            if (f) {
                int32_t codec_field = -1;
                std::fseek(f, 36, SEEK_SET);
                CHECK(std::fread(&codec_field, sizeof(codec_field), 1, f) == 1, "aud02 read codec field");
                CHECK(codec_field == 1, "AUD-02 header records real codec (ZLIB=1)");
                std::fclose(f);
            }
        }
        BlockManager mgr2(test_cfg(dir));
        CHECK(mgr2.block_count() == 0, "aud02 fresh manager empty before recover");
        CHECK(mgr2.recover_ssd() == 1, "AUD-02 recover_ssd adopts 1 orphan block");
        CHECK(mgr2.block_count() == 1 && mgr2.ssd_used() > 0, "aud02 recovered accounting");
        std::vector<float> ko((size_t)tok*kd), vo((size_t)tok*kd);
        CHECK(mgr2.get_block(id, ko.data(), vo.data()), "AUD-02 get recovered block");
        CHECK(exact_eq(K, ko) && exact_eq(V, vo), "AUD-02 recovered round-trip exact");
        CHECK(mgr2.recover_ssd() == 0, "aud02 second recover adopts nothing (idempotent)");
        mgr2.erase_sequence(31);
    }
    // --- AUD-02: invalid header fields are rejected on recovery/read ---
    for (int bad_kind = 0; bad_kind < 2; bad_kind++) {
        std::string dir = base + (bad_kind == 0 ? "/ssd_aud02_badcodec" : "/ssd_aud02_badkv");
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 77), V = randvec((size_t)tok*kd, 2.0f, 88);
        BlockId id{32, 0, 0};
        {
            BlockManager mgr(test_cfg(dir));
            CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "aud02bad put");
            CHECK(mgr.demote_to_ssd(id, Codec::RAW), "aud02bad demote");
        }
        {
            FILE* f = std::fopen((dir + "/blk_32_0_0.bin").c_str(), "r+b");
            CHECK(f != nullptr, "aud02bad open file");
            if (f) {
                if (bad_kind == 0) { int32_t v = 99; std::fseek(f, 36, SEEK_SET); std::fwrite(&v, sizeof(v), 1, f); }
                else { int32_t v = 999; std::fseek(f, 32, SEEK_SET); std::fwrite(&v, sizeof(v), 1, f); }
                std::fclose(f);
            }
        }
        BlockManager mgr2(test_cfg(dir));
        CHECK(mgr2.recover_ssd() == 0, bad_kind == 0 ? "AUD-02 codec=99 rejected on recover" : "AUD-02 kv_dim mismatch rejected on recover");
        std::vector<float> ko((size_t)tok*kd), vo((size_t)tok*kd);
        CHECK(!mgr2.get_block(id, ko.data(), vo.data()), "aud02bad get fails closed");
    }
    // --- AUD-02 review regression: token_count tamper must not be adopted ---
    for (int tamper = 0; tamper < 3; tamper++) {
        std::string tag = tamper == 0 ? "tc8" : (tamper == 1 ? "tchuge" : "layer");
        std::string dir = base + "/ssd_aud02_" + tag;
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 99), V = randvec((size_t)tok*kd, 2.0f, 111);
        BlockId id{33, 1, 0};
        {
            BlockManager mgr(test_cfg(dir));
            CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "aud02tamper put");
            CHECK(mgr.demote_to_ssd(id, Codec::RAW), "aud02tamper demote");
        }
        {
            FILE* f = std::fopen((dir + "/blk_33_1_0.bin").c_str(), "r+b");
            CHECK(f != nullptr, "aud02tamper open file");
            if (f) {
                if (tamper == 0) { int32_t v = 8; std::fseek(f, 28, SEEK_SET); std::fwrite(&v, sizeof(v), 1, f); }
                else if (tamper == 1) { int32_t v = 2000000000; std::fseek(f, 28, SEEK_SET); std::fwrite(&v, sizeof(v), 1, f); }
                else { int32_t v = 9999; std::fseek(f, 16, SEEK_SET); std::fwrite(&v, sizeof(v), 1, f); }
                std::fclose(f);
            }
        }
        BlockManager mgr2(test_cfg(dir));
        CHECK(mgr2.recover_ssd() == 0, "AUD-02 tampered header rejected on recover (tc/layer)");
        CHECK(mgr2.block_count() == 0, "aud02tamper nothing adopted");
    }
    // --- AUD-02 review regression: filename/id mismatch rejected ---
    {
        std::string dir = base + "/ssd_aud02_rename";
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 2.0f, 121), V = randvec((size_t)tok*kd, 2.0f, 122);
        BlockId id{34, 0, 0};
        {
            BlockManager mgr(test_cfg(dir));
            CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "aud02rename put");
            CHECK(mgr.demote_to_ssd(id, Codec::RAW), "aud02rename demote");
        }
        std::error_code rec;
        fs::rename(dir + "/blk_34_0_0.bin", dir + "/blk_999_9_9.bin", rec);
        BlockManager mgr2(test_cfg(dir));
        CHECK(mgr2.recover_ssd() == 0, "AUD-02 filename/id mismatch rejected on recover");
    }
    // --- SSD write-failure injection: block stays put, error reported ---
    {
        auto cfg = test_cfg(base + "/ssdfail");
        BlockManager mgr(cfg);
        int tok = 16, kd = 192;
        auto K = randvec((size_t)tok*kd, 1.0f, 5), V = randvec((size_t)tok*kd, 1.0f, 6);
        BlockId id{3, 0, 0};
        CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "failtest put");
        cfg.inject_ssd_write_fail = true; // cfg copy inside mgr unaffected; use direct flag below
        (void)cfg;
        // inject via const_cast (test-only hook access to mgr's own config copy)
        const_cast<ManagerConfig&>(mgr.config()).inject_ssd_write_fail = true;
        CHECK(!mgr.demote_to_ssd(id, Codec::RAW), "ssd write failure reported");
        BlockMeta m; CHECK(mgr.get_meta(id, m) && m.tier == Tier::RAM, "block remains RAM after ssd failure");
        const_cast<ManagerConfig&>(mgr.config()).inject_ssd_write_fail = false;
        CHECK(mgr.demote_to_ssd(id, Codec::RAW), "ssd write succeeds after clearing injection");
        // atomicity: no .tmp leftovers after success or injected failure
        bool tmp_left = false;
        for (const auto& e : fs::directory_iterator(base + "/ssdfail")) {
            if (e.path().filename().string().find(".tmp") != std::string::npos) tmp_left = true;
        }
        CHECK(!tmp_left, "no .tmp leftovers after atomic ssd writes");
    }
    // --- Crash recovery: orphan .tmp from interrupted write removed at init ---
    {
        std::string dir = base + "/orphan";
        fs::create_directories(dir);
        { FILE* f = fopen((dir + "/blk_9_9_9.bin.tmp").c_str(), "w"); fputs("partial", f); fclose(f); }
        { FILE* f = fopen((dir + "/blk_9_9_9.bin").c_str(), "w"); fputs("keepme", f); fclose(f); }
        BlockManager mgr(test_cfg(dir));
        CHECK(!fs::exists(dir + "/blk_9_9_9.bin.tmp"), "orphan .tmp cleaned at init");
        CHECK(fs::exists(dir + "/blk_9_9_9.bin"), "final .bin untouched at init");
    }
    // --- Property test: random ops vs reference model (RAW, exact) ---
    {
        BlockManager mgr(test_cfg(base + "/prop"));
        std::mt19937 rng(12345);
        const int TOK = 16, KD = 192;
        std::map<BlockId, std::pair<std::vector<float>, std::vector<float>>> model;
        for (int it = 0; it < 200; ++it) {
            BlockId id{0, (int)(rng() % 3), (int)(rng() % 6)};
            int op = (int)(rng() % 3);
            auto K = randvec((size_t)TOK * KD, 1.0f, (int)rng());
            auto V = randvec((size_t)TOK * KD, 1.0f, (int)rng());
            if (op == 0 || model.count(id) == 0) {
                if (mgr.put_block(id, id.block_idx * TOK, K.data(), V.data(), TOK)) model[id] = {K, V};
            } else if (op == 1) {
                mgr.demote_to_ssd(id, Codec::RAW);
            } else {
                std::vector<float> ko((size_t)TOK * KD), vo((size_t)TOK * KD);
                if (mgr.get_block(id, ko.data(), vo.data())) {
                    CHECK(ko == model[id].first && vo == model[id].second, "property roundtrip exact");
                }
            }
        }
        CHECK(mgr.block_count() == model.size(), "property model size matches");
    }
    // --- Compression demote/promote + dropped/recompute (mock) ---
    {
        BlockManager mgr(test_cfg(base + "/comp"));
        int tok = 16, kd = 192, nlayers = 30;
        auto K = randvec((size_t)tok*kd, 2.0f, 7), V = randvec((size_t)tok*kd, 2.0f, 8);
        mgr.set_sequence_tokens(4, std::vector<int>(64, 1234));
        // mock recompute: deterministic function of (seq, token) — same values it "replayed"
        mgr.set_recompute_fn([&](uint64_t seq, int ts, int tc, int nl, int kdim, float* ko, float* vo) {
            (void)seq; (void)nl;
            for (int l = 0; l < nl; l++)
                for (int t = 0; t < tc; t++)
                    for (int d = 0; d < kdim; d++) {
                        size_t i = ((size_t)l*tc + t)*kdim + d;
                        ko[i] = std::sin(0.01f * (ts + t) + 0.001f * d + l);
                        vo[i] = std::cos(0.01f * (ts + t) - 0.001f * d + l);
                    }
            return true;
        });
        BlockId id{4, 3, 0};
        CHECK(mgr.put_block(id, 0, K.data(), V.data(), tok), "comp put");
        CHECK(mgr.demote_to_compressed(id, Codec::FP16), "demote fp16");
        BlockMeta m; CHECK(mgr.get_meta(id, m) && m.ram_bytes > 0 && m.ram_bytes < 2ull*tok*kd*4,
                           "fp16 halves+ RAM charge");
        std::vector<float> ko((size_t)tok*kd), vo((size_t)tok*kd);
        CHECK(mgr.get_block(id, ko.data(), vo.data()), "get fp16 block");
        {   // RES-01: byte counters feed cost-model sync
            auto stx = mgr.stats();
            CHECK(stx.compress_bytes == 2ull*tok*kd*4, "RES-01 compress_bytes counted on demote encode");
            CHECK(stx.decompress_bytes == 2ull*tok*kd*4, "RES-01 decompress_bytes counted on compressed get");
        }
        CHECK(max_abs_err(K, ko) < 0.01 && max_abs_err(V, vo) < 0.01, "fp16 restored within tolerance");
        CHECK(mgr.promote_to_ram(id), "promote fp16→RAM");
        CHECK(mgr.demote_drop(id), "drop for recompute (tokens retained)");
        CHECK(mgr.ram_used() == 0, "dropped frees RAM");
        // recompute must reproduce the MOCK's values (not original K): verify wiring
        CHECK(mgr.get_block(id, ko.data(), vo.data()), "get dropped triggers recompute");
        CHECK(std::fabs(ko[0] - std::sin(0.0f + 3.0f)) < 1e-6, "recompute values come from callback");
        // drop without tokens must fail:
        BlockId id2{99, 0, 0};
        CHECK(mgr.put_block(id2, 0, K.data(), V.data(), tok), "put seq99");
        CHECK(!mgr.demote_drop(id2), "drop without tokens rejected");
    }
    // --- AUD-08: recompute_range alignment validated before callback spend ---
    {
        BlockManager mgr(test_cfg(base + "/aud08"));
        int calls = 0;
        mgr.set_recompute_fn([&](uint64_t, int, int tc, int nl, int kdim, float* ko, float* vo) {
            calls++;
            std::fill(ko, ko + (size_t)nl*tc*kdim, 0.5f);
            std::fill(vo, vo + (size_t)nl*tc*kdim, 0.25f);
            return true;
        });
        // tokens_per_block=16 in test_cfg: misaligned count/start rejected pre-callback
        CHECK(!mgr.recompute_range(7, 0, 10), "AUD-08 misaligned tok_count rejected");
        CHECK(calls == 0, "AUD-08 no callback spend on misaligned count");
        CHECK(!mgr.recompute_range(7, 8, 16), "AUD-08 misaligned tok_start rejected");
        CHECK(calls == 0, "AUD-08 no callback spend on misaligned start");
        CHECK(mgr.recompute_range(7, 0, 16), "aud08 aligned range recomputes");
        CHECK(calls == 1, "aud08 callback spent exactly once on aligned range");
        CHECK(mgr.has_block(BlockId{7, 0, 0}), "aud08 recomputed block stored");
        CHECK(mgr.recompute_range(7, 16, 32), "aud08 aligned multi-block range");
        CHECK(calls == 2, "aud08 callback spent once per aligned call");
    }
    // --- Controller: budget enforcement demotes, respects budget ---
    {
        size_t block_bytes = 2ull*16*192*4;
        auto cfg = test_cfg(base + "/ctrl", /*budget=*/block_bytes*2);
        BlockManager mgr(cfg);
        CostModel costs;
        AdaptiveController ctrl(mgr, costs);
        ctrl.set_min_residency_ticks(0); // test wants immediate demotion allowed
        mgr.set_sequence_tokens(5, std::vector<int>(160, 7));
        std::vector<float> K = randvec((size_t)16*192, 2.0f, 9), V = randvec((size_t)16*192, 2.0f, 10);
        for (int i = 0; i < 5; i++) {
            BlockId id{5, i, 0};
            CHECK(mgr.put_block(id, 0, K.data(), V.data(), 16), "ctrl put");
        }
        CHECK(mgr.over_budget(), "controller fixture over budget");
        int demoted = ctrl.enforce_budget();
        CHECK(demoted >= 3, "controller demotes enough blocks");
        CHECK(mgr.ram_used() <= mgr.ram_budget() + block_bytes, "ram within budget (+1 block slack)");
        CHECK(!ctrl.log_csv().empty(), "decision log recorded");
        std::printf("  decisions: %zu\n", ctrl.log().size());
        // With ample budget, enforce is a no-op:
        const_cast<ManagerConfig&>(mgr.config()).ram_budget_bytes = 1ull<<30;
        CHECK(ctrl.enforce_budget() == 0, "no pressure → no demotion");
        auto cst = mgr.stats();
        CHECK(cst.decision_calls >= 1 && cst.decision_compute_seconds > 0, "C4 decision compute recorded");
        CHECK(!cst.decision_durations_s.empty(), "C4 decision durations recorded for p95");
        // AUD-16: controller samples OS pressure at decision time
        double pr = ctrl.last_os_pressure_ratio();
        CHECK(pr >= 0.0 && pr <= 1.0, "AUD-16 os_pressure_ratio sampled in [0,1] at enforce_budget");
        {   // PSI parser fixture (platform-independent text parse)
            mosaic::PsiSnapshot ps;
            bool okp = mosaic::parse_psi_snapshot_text(
                "some avg10=1.50 avg60=2.50 avg300=3.50 total=123456\n"
                "full avg10=0.25 avg60=0.50 avg300=0.75 total=789\n", ps);
            CHECK(okp && ps.available && std::fabs(ps.some_avg60 - 2.50) < 1e-9 &&
                  std::fabs(ps.full_avg10 - 0.25) < 1e-9 && ps.some_total_us == 123456 &&
                  ps.full_total_us == 789, "PSI fixture parse");
        }
        // RES-01: deployed predictions include per-call overhead + quadratic recompute
        {
            CostModel cm;
            double expect_ssd = cm.ssd_read_s_per_byte * 24576 + cm.ssd_read_overhead_s;
            CHECK(std::fabs(cm.predict_ssd_read(24576) - expect_ssd) < 1e-12, "RES-01 ssd predict includes overhead");
            CHECK(cm.predict_decompress(24576) > cm.decompress_s_per_byte * 24576, "RES-01 decomp predict includes overhead");
            double q1 = cm.predict_recompute(100), q2 = cm.predict_recompute(200);
            CHECK(q2 > 2.0 * q1, "RES-01 recompute predict is superlinear (quadratic term)");
        }
        // AUD-15: deprecated hook is a harmless no-op (documented, no callers/ranking effect)
        {
            size_t decisions_before = ctrl.log().size();
            ctrl.note_sequence_access(5, 12345);
            CHECK(ctrl.log().size() == decisions_before, "AUD-15 note_sequence_access deprecated no-op");
        }
    }
    // --- Concurrency hammer: distinct blocks from 4 threads ---
    {
        BlockManager mgr(test_cfg(base + "/conc"));
        std::atomic<bool> ok{true};
        std::vector<std::thread> ths;
        for (int t = 0; t < 4; t++) {
            ths.emplace_back([&, t] {
                auto K = randvec((size_t)16*192, 1.0f, (uint32_t)(100+t));
                auto V = randvec((size_t)16*192, 1.0f, (uint32_t)(200+t));
                std::vector<float> ko(K.size()), vo(V.size());
                for (int i = 0; i < 100 && ok.load(); i++) {
                    BlockId id{(uint64_t)(10+t), i % 30, i / 30};
                    if (!mgr.put_block(id, 0, K.data(), V.data(), 16)) { ok = false; break; }
                    if (!mgr.get_block(id, ko.data(), vo.data())) { ok = false; break; }
                    if (std::memcmp(K.data(), ko.data(), K.size()*4) != 0) { ok = false; break; }
                    mgr.erase_block(id);
                }
            });
        }
        for (auto& th : ths) th.join();
        CHECK(ok.load(), "concurrent put/get/erase consistent");
    }
    // --- CostModel calibration sanity ---
    {
        CostModel cm;
        CHECK(!cm.calibrated_ssd_read, "cost model starts uncalibrated");
        cm.observe_ssd_read(1ull<<20, 0.002); // 1 MiB in 2ms
        CHECK(cm.calibrated_ssd_read, "ssd read calibrated after observe");
        double pred = cm.predict_ssd_read(1ull<<20);
        // RES-01: first observation sets the per-byte rate; prediction adds the per-call overhead term
        CHECK(std::fabs(pred - (0.002 + cm.ssd_read_overhead_s)) < 1e-12, "prediction matches first observation + overhead (RES-01)");
    }

    std::printf("\n%d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}
