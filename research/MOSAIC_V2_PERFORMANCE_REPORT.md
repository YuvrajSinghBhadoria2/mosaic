# MOSAIC V2 — Performance Report (measured, stored artifacts)

llama.cpp demo (256 prompt + 24 gen, TPB=8, threads=4, n=1):
- unmanaged 135M: 3.6s. Managed phases (adaptive): snapshot 0.04s,
  controller demote 0.33s (623 blocks), evict-zero 0.03s, restore 0.06s,
  gen2 0.28s. SSD arm demote 0.55s / restore 0.08s. All arms 24/24 tokens.
- Sweep unmanaged walls: 135M-Q8 4.0s, 1.7B-Q8 24.2s, 1.7B-Q4 14.6s;
  adaptive phases <=0.33s per phase at all scales; tokens 24/24 each.
Torchless-side performance unchanged from v1.1 (see FINAL_BENCHMARK_REPORT):
C4 decision p95 0.44ms/call; C2 ample 0.999x (v1.1 driver).
Optimizations landed with before/after evidence:
- C2 demoted-set cache (meta queries 0.82s -> 0.00s; ratio 1.233x -> 0.999x).
- SSD atomic write (reliability, not speed; fsync cost unchanged, +rename).
No other optimization claimed. Profile caveats: llama one-token-at-a-time
decode in python harness (prefill not batched) inflates absolute walls vs
llama-cli; phase comparisons within harness are apples-to-apples.
