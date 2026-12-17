#pragma once
// C ABI for the Python driver (ctypes). All functions are thread-safe via the
// manager mutex. Observation hooks let the driver feed REAL measured times
// (e.g. decode/replay timings) into the cost model; MOSAIC never invents them.
#ifdef __cplusplus
extern "C" {
#endif

typedef struct MosaicHandle MosaicHandle;
// Recompute callback (Python side): returns 1 on success.
// k_out/v_out: [n_layers][tok_count][kv_dim] floats.
typedef int (*MosaicRecomputeFn)(void* user, unsigned long long seq,
                                 int tok_start, int tok_count,
                                 int n_layers, int kv_dim,
                                 float* k_out, float* v_out);

MosaicHandle* mosaic_create(unsigned long long ram_budget_bytes, const char* ssd_dir,
                            int kv_dim, int n_layers, int tokens_per_block,
                            int ssd_fsync, int ssd_nocache);
// AUD-17: 1 if CPU has AVX2+F16C+FMA required by the Torchless kernel, else 0.
// Unverified/unknown features count as 0 (do-not-run-accelerated-path).
int mosaic_accel_kernel_ok(void);
int mosaic_psi_snapshot_json(char* buf, int cap);
void mosaic_destroy(MosaicHandle* h);
void mosaic_set_ram_budget(MosaicHandle* h, unsigned long long bytes);
void mosaic_set_allow_lossy(MosaicHandle* h, int allow);
void mosaic_set_min_residency(MosaicHandle* h, unsigned long long ticks);
void mosaic_set_recompute(MosaicHandle* h, MosaicRecomputeFn fn, void* user);
void mosaic_set_tokens(MosaicHandle* h, unsigned long long seq, const int* ids, int n);
// Returns 1 ok, 0 fail.
int mosaic_put_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                     int token_start, int token_count, const float* k, const float* v);
int mosaic_get_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                     float* k_out, float* v_out); // buffers sized token_count*kv_dim (queried via meta)
// AUD-18 capacity-checked variant: capacity_floats_each is the element count
// of EACH output buffer. Returns 0 (writing nothing) if either buffer is
// null or capacity < token_count*kv_dim; otherwise behaves like v1.
int mosaic_get_block_cap(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                         float* k_out, float* v_out, unsigned long long capacity_floats_each);
int mosaic_get_meta(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                    int* token_start, int* token_count, int* tier, int* codec,
                    unsigned long long* ram_bytes, unsigned long long* ssd_bytes);
int mosaic_erase_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx);
void mosaic_erase_sequence(MosaicHandle* h, unsigned long long seq);
int mosaic_block_count(MosaicHandle* h);
unsigned long long mosaic_ram_used(MosaicHandle* h);
unsigned long long mosaic_ssd_used(MosaicHandle* h);
int mosaic_over_budget(MosaicHandle* h);
// tier: 0 RAM,1 COMPRESSED_RAM,2 SSD,3 DROPPED. codec: 0 RAW,1 ZLIB,2 FP16,3 INT8.
int mosaic_move_block(MosaicHandle* h, unsigned long long seq, int layer, int block_idx,
                      int tier, int codec);
// Run controller enforcement. Returns number demoted.
int mosaic_enforce_budget(MosaicHandle* h);
// Feed a real measurement into the cost model (seconds).
void mosaic_observe_recompute(MosaicHandle* h, unsigned long long tokens, double seconds);
void mosaic_observe_ssd_read(MosaicHandle* h, unsigned long long bytes, double seconds);
void mosaic_observe_ssd_write(MosaicHandle* h, unsigned long long bytes, double seconds);
void mosaic_observe_decompress(MosaicHandle* h, unsigned long long bytes, double seconds);
// CSV decision log into buf (NUL-terminated). Returns bytes written (excl NUL).
int mosaic_decision_log(MosaicHandle* h, char* buf, int cap);
// JSON stats: ram/ssd used+budget, counts, tier bytes, cost-model rates, flags.
int mosaic_stats_json(MosaicHandle* h, char* buf, int cap);
// Force-sync cost model from manager stats (call after tier ops to calibrate).
void mosaic_sync_costs(MosaicHandle* h);

#ifdef __cplusplus
}
#endif
