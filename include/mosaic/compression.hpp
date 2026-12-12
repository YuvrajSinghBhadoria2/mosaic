#pragma once
#include "types.hpp"
#include <vector>

namespace mosaic {

// Block codec transforms operate on a flat float array of n_rows rows, each
// row_len floats (one row = one token's K vector or V vector).
// `out` receives the encoded blob. decode needs the same n_rows/row_len.
// Round-trip guarantees:
//   RAW / ZLIB  : bit-exact.
//   FP16        : each float → IEEE half → float (max err measured by callertests).
//   INT8        : per-row symmetric scale + int8 (LOSSY, ~4x smaller).
bool codec_encode(Codec c, const float* data, size_t n_rows, size_t row_len,
                  std::vector<uint8_t>& out);
bool codec_decode(Codec c, const uint8_t* blob, size_t blob_bytes,
                  size_t n_rows, size_t row_len, float* out);
size_t codec_encoded_size(Codec c, size_t n_rows, size_t row_len); // exact except ZLIB (upper bound n*4+slack)
uint32_t crc32_of(const uint8_t* data, size_t bytes);

} // namespace mosaic
