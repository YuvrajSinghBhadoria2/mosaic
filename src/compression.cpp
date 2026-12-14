#include "mosaic/compression.hpp"
#include <cstring>
#include <cmath>
#include <algorithm>
#include <zlib.h>

namespace mosaic {
namespace {

// IEEE 754 binary16 conversions (portable, no F16C dependency).
uint16_t f32_to_f16(float f) {
    uint32_t x;
    std::memcpy(&x, &f, 4);
    uint16_t sign = (uint16_t)((x >> 16) & 0x8000);
    int exp = (int)((x >> 23) & 0xFF) - 112;           // biased for half
    uint32_t mant = x & 0x7FFFFF;
    if (exp >= 31) return sign | 0x7C00 | (mant ? 0x200 : 0); // inf/nan
    if (exp <= 0) {
        if (exp < -10) return sign;                    // → 0
        mant |= 0x800000;
        uint32_t shift = (uint32_t)(14 - exp);
        uint32_t h = mant >> shift;
        // round to nearest even
        uint32_t rem = mant & ((1u << shift) - 1);
        uint32_t halfway = 1u << (shift - 1);
        if (rem > halfway || (rem == halfway && (h & 1))) h++;
        return (uint16_t)(sign | h);
    }
    uint32_t h = sign | ((uint32_t)exp << 10) | (mant >> 13);
    uint32_t rem = mant & 0x1FFF;
    if (rem > 0x1000 || (rem == 0x1000 && (h & 1))) h++;
    return (uint16_t)h;
}

float f16_to_f32(uint16_t h) {
    uint32_t sign = ((uint32_t)(h & 0x8000)) << 16;
    int exp = (h >> 10) & 0x1F;
    uint32_t mant = h & 0x3FF;
    uint32_t x;
    if (exp == 0) {
        if (mant == 0) { x = sign; }
        else {
            // subnormal → normalize
            int e = -14;
            while ((mant & 0x400) == 0) { mant <<= 1; e--; }
            mant &= 0x3FF;
            x = sign | ((uint32_t)(e + 127) << 23) | (mant << 13);
        }
    } else if (exp == 31) {
        x = sign | 0x7F800000 | (mant << 13);
    } else {
        x = sign | ((uint32_t)(exp - 15 + 127) << 23) | (mant << 13);
    }
    float f;
    std::memcpy(&f, &x, 4);
    return f;
}

} // namespace

uint32_t crc32_of(const uint8_t* data, size_t bytes) {
    uLong v = ::crc32(0L, Z_NULL, 0);
    v = ::crc32(v, data, (uInt)bytes);
    return (uint32_t)v;
}

size_t codec_encoded_size(Codec c, size_t n_rows, size_t row_len) {
    size_t n = n_rows * row_len;
    switch (c) {
        case Codec::RAW: return n * 4;
        case Codec::ZLIB: return n * 4 + 1024; // upper-bound slack only
        case Codec::FP16: return n * 2;
        case Codec::INT8: return n_rows * (4 + row_len);
    }
    return n * 4;
}

bool codec_encode(Codec c, const float* data, size_t n_rows, size_t row_len,
                  std::vector<uint8_t>& out) {
    size_t n = n_rows * row_len;
    if (!data && n > 0) return false;
    switch (c) {
        case Codec::RAW: {
            out.assign(reinterpret_cast<const uint8_t*>(data),
                       reinterpret_cast<const uint8_t*>(data) + n * 4);
            return true;
        }
        case Codec::ZLIB: {
            uLongf bound = compressBound((uLong)(n * 4));
            out.resize(bound);
            uLongf dest_len = bound;
            int rc = compress2(out.data(), &dest_len,
                               reinterpret_cast<const uint8_t*>(data),
                               (uLong)(n * 4), 6);
            if (rc != Z_OK) return false;
            out.resize(dest_len);
            return true;
        }
        case Codec::FP16: {
            out.resize(n * 2);
            uint16_t* h = reinterpret_cast<uint16_t*>(out.data());
            for (size_t i = 0; i < n; i++) h[i] = f32_to_f16(data[i]);
            return true;
        }
        case Codec::INT8: {
            out.resize(n_rows * (4 + row_len));
            uint8_t* p = out.data();
            for (size_t r = 0; r < n_rows; r++) {
                const float* row = data + r * row_len;
                float amax = 0.f;
                for (size_t j = 0; j < row_len; j++) amax = std::max(amax, std::fabs(row[j]));
                float scale = amax > 0.f ? amax / 127.f : 1.f;
                std::memcpy(p, &scale, 4); p += 4;
                for (size_t j = 0; j < row_len; j++) {
                    long q = std::lround(row[j] / scale);
                    q = std::clamp(q, -127L, 127L);
                    *p++ = (uint8_t)(int8_t)q;
                }
            }
            return true;
        }
    }
    return false;
}

bool codec_decode(Codec c, const uint8_t* blob, size_t blob_bytes,
                  size_t n_rows, size_t row_len, float* out) {
    size_t n = n_rows * row_len;
    if (!blob || !out) return false;
    switch (c) {
        case Codec::RAW: {
            if (blob_bytes < n * 4) return false;
            std::memcpy(out, blob, n * 4);
            return true;
        }
        case Codec::ZLIB: {
            uLongf dest_len = (uLongf)(n * 4);
            int rc = uncompress(reinterpret_cast<uint8_t*>(out), &dest_len, blob, (uLong)blob_bytes);
            return rc == Z_OK && dest_len == (uLongf)(n * 4);
        }
        case Codec::FP16: {
            if (blob_bytes < n * 2) return false;
            const uint16_t* h = reinterpret_cast<const uint16_t*>(blob);
            for (size_t i = 0; i < n; i++) out[i] = f16_to_f32(h[i]);
            return true;
        }
        case Codec::INT8: {
            if (blob_bytes < n_rows * (4 + row_len)) return false;
            const uint8_t* p = blob;
            for (size_t r = 0; r < n_rows; r++) {
                float scale;
                std::memcpy(&scale, p, 4); p += 4;
                // AUD-14: validate per-row scale before trusting it. Encoder
                // scales are amax/127 (or 1.0 for all-zero rows), hence finite
                // and positive; NaN/Inf/negative/huge scales mean corruption
                // (e.g. in-memory COMPRESSED_RAM blob, not CRC-protected).
                if (!std::isfinite(scale) || scale <= 0.0f || scale > 1e30f) return false;
                float* row = out + r * row_len;
                for (size_t j = 0; j < row_len; j++) row[j] = (float)(int8_t)*p++ * scale;
            }
            return true;
        }
    }
    return false;
}

} // namespace mosaic
