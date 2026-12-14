// GAP-04 fuzz smoke harness (deterministic, bounded): exercises
// codec_decode over (a) mutated valid encodings and (b) fully random blobs
// with bounded output dimensions. Any crash/abort under ASan/UBSan fails the
// run. Deterministic PRNG: same seed => same cases => reproducible.
// Usage: fuzz_smoke [seed] [iterations]   (defaults: 1 200000)
#include "mosaic/compression.hpp"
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
    return 0;
}
