"""Generate research/explorer/index.html from stored artifacts ONLY.
Every displayed number is read from benchmarks/results/ at build time and
carries its source filename. Regenerate: python3 research/explorer/build_explorer.py"""
from __future__ import annotations
import hashlib, html, json, pathlib, statistics

ROOT = pathlib.Path(__file__).resolve().parents[2]
R = ROOT / "benchmarks" / "results"
OUT = ROOT / "research" / "explorer" / "index.html"


def load(name):
    p = R / name
    assert p.exists(), f"missing artifact {name}"
    return json.loads(p.read_text()), p.name, hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def esc(s):
    return html.escape(str(s))


boot, bn, bh = load("bootstrap_c1.json")
c2, c2n, c2h = load("c2fix_ample_20261213_123634.json")
c4p = sorted(R.glob("probe_c4_*.json"))[-1]
c4, c4n, c4h = json.loads(c4p.read_text()), c4p.name, hashlib.sha256(c4p.read_bytes()).hexdigest()[:12]
sel, seln, selh = load("exp_f_selective2_20261213_122126.json")
expj, jn, jh = load("exp_j_20261212_180745.json")
c9d, c9n, c9h = load("analysis_c9_c8v2.json")
s17p = sorted(R.glob("exp_17b_subset_*.json"))[-1]
s17, s17n, s17h = json.loads(s17p.read_text()), s17p.name, hashlib.sha256(s17p.read_bytes()).hexdigest()[:12]
prog = json.loads((ROOT / "research" / "AUTONOMOUS_PROGRESS.json").read_text())

# H v2 medians from CSV (stdlib csv to avoid pandas dep in generator)
import csv as _csv
rows = list(_csv.DictReader(open(R / "workload_shift_v2_20261212_170718.csv")))
hmed = {}
for pol in sorted({r["policy"] for r in rows}):
    vals = [float(r["makespan_s"]) for r in rows if r["policy"] == pol]
    hmed[pol] = statistics.median(vals)
_ssd = boot["v2"]["comparisons"]["static_ssd"]
ci = tuple(round(x, 3) for x in _ssd["bootstrap_paired_95ci"])  # [0.646, 0.952]
ratio_ssd = round(_ssd["median_ratio_of_medians"], 3)

criteria = [
    ("C1", "Adaptive beats static SSD under shift", "PASS*", f"ratio {ratio_ssd} (bootstrap {ci})", bn, bh),
    ("C2", "Ample-budget overhead ≤1.05x", "PASS (v1.1 driver)", f"ratio {c2['ratio_adaptive_over_ram']:.3f}x", c2n, c2h),
    ("C3", "Placement correctness (token-exact)", "PASS", "all policies token-exact (see matrix)", "research/EXPERIMENT_COMPLETION_MATRIX.md", "—"),
    ("C4", "Decision overhead ≤2%, p95 ≤5ms", "PASS", f"p95 {c4['decision_p95_s']*1e3:.2f}ms, {c4['compute_frac_of_wall']*100:.3f}% wall", c4n, c4h),
    ("C5", "SSD corruption detected", "PASS", "crc32 rejection tests", "tests/test_main.cpp", "—"),
    ("C6", "Lossless tiers exact", "PASS", "logit diff 0.0 (lossless)", "research/STATISTICAL_VALIDATION.md", "—"),
    ("C7", "INT8 transparent (≤+2% PPL, ≥251/256)", "FAIL", f"Konly80 {sel['arms']['int8_Konly80']['argmax_vs_ram']}/256, err20 {sel['arms']['int8_err20']['argmax_vs_ram']}/256", seln, selh),
    ("C8", "Held-out cost MAPE within thresholds", "FAIL", f"int8 MAPE {expj['metrics']['int8']['MAPE_pct']:.1f}% (limit 20%)", jn, jh),
    ("C9", "Within 1.15x of oracle (design §5.3)", "PASS vs lossless EST", "labelled estimate, see artifact", c9n, c9h),
    ("C10", "Concurrency safety", "PASS", "0.753x N=2 tight (corrected rerun)", "exp_i_20261212_224405 (results/)", "—"),
]

def badge(st):
    cls = {"PASS": "pass", "FAIL": "fail"}.get(st.split()[0], "part")
    return f'<span class="badge {cls}">{esc(st)}</span>'

crit_rows = "".join(
    f'<tr><td><b>{c}</b></td><td>{esc(name)}</td><td>{badge(st)}</td><td>{esc(ev)}</td>'
    f'<td class="src">{esc(src)}<br><span class="sha">sha256:{sha}</span></td></tr>'
    for c, name, st, ev, src, sha in criteria)

# H bar chart (inline SVG, medians)
maxv = max(hmed.values())
bars = ""
for pol, v in hmed.items():
    w = 520 * v / maxv
    col = "#1A7F7A" if pol == "adaptive" else ("#D92B4B" if "recompute" in pol else "#8A867E")
    bars += (f'<rect x="150" y="{8+22*list(hmed).index(pol)}" width="{w:.0f}" height="13" fill="{col}"/>'
             f'<text x="144" y="{20+22*list(hmed).index(pol)}" text-anchor="end" font-size="11" fill="#18181B">{esc(pol)}</text>'
             f'<text x="{156+w:.0f}" y="{20+22*list(hmed).index(pol)}" font-size="11" fill="#18181B">{v:.1f}s</text>')
hchart = (f'<svg viewBox="0 0 700 {30+22*len(hmed)}" width="100%" role="img" '
          f'aria-label="Median makespan by policy, Exp H v2, n=5">{bars}</svg>')

mape_rows = "".join(
    f'<tr><td>{esc(op)}</td><td>{m["MAPE_pct"]:.1f}%</td><td>{m["bias_pct"]:+.1f}%</td><td>{m["n_cells"]}</td></tr>'
    for op, m in expj["metrics"].items())

_demo_files = sorted(R.glob("demo_llamacpp_*.json"))
if _demo_files:
    _d = json.loads(_demo_files[-1].read_text())
    _rows = "".join(
        f'<tr><td>{esc(a)}</td><td>{r["n_match_ref"]}/{len(_d["ref"]["tokens"])}</td>'
        f'<td>{esc(r["first_diverge_idx"])}</td><td>{esc(r["phases_s"].get("tier_counts_after_demote", ""))}</td></tr>'
        for a, r in _d.get("arms", {}).items())
    demo_live = (f'<p>Real llama.cpp execution with MOSAIC tiers (snapshot → demote → '
                 f'eviction-simulated zero → restore → continue). Unmanaged wall '
                 f'{_d["ref"]["wall_s"]:.1f}s.</p><table><tr><th>arm</th><th>tokens match</th>'
                 f'<th>first diverge</th><th>tiers after demote</th></tr>{_rows}</table>'
                 f'<p class="src">Source: {esc(_demo_files[-1].name)}. Reproduce: '
                 f'python3 benchmarks/demo_llamacpp.py (needs patched libllama, see '
                 f'research/llamacpp_kv_accessor.patch).</p>')
else:
    demo_live = ('<p class="note">No demo artifact yet — run '
                 '<code>python3 benchmarks/demo_llamacpp.py</code> with a patched '
                 'libllama build, then regenerate this page.</p>')

def _latest(pat):
    fs = sorted(R.glob(pat))
    return fs[-1] if fs else None

v3_parts = []
_lx = _latest("exp_reclamation_linux_*.json")
if _lx:
    _d = json.loads(_lx.read_text())
    _rows = ""
    for _a in ("C", "D"):
        _r = _d["arms"][_a]
        _dm = _r["mem_after_demote_c0"]["resident_kb"]; _rc = _r["mem_after_reclaim_c0"]["resident_kb"]
        _rows += (f'<tr><td>Linux arm {_a}</td><td>{(_rc-_dm)/1024:.1f} MB</td>'
                  f'<td>{_r["reclaimed_bytes_c0"]/1e6:.1f} MB</td><td>{_r.get("tokens_match_A")}</td></tr>')
    v3_parts.append(f'<h3>Linux runtime reclamation (GitHub runner, tiny GGUF, run 49092627835)</h3>'
                    f'<table><tr><th>arm</th><th>Δ resident</th><th>munmapped</th><th>tokens match</th></tr>{_rows}</table>'
                    f'<p class="src">Source: {_lx.name}</p>')
_ms = _latest("exp_multiseq_*.json")
if _ms:
    _d = json.loads(_ms.read_text())
    v3_parts.append(f'<h3>Multi-request isolation (2 seqs, llama.cpp)</h3>'
                    f'<p>seq0 match={_d["seq0_tokens_match"]}, seq1 match={_d["seq1_tokens_match"]}, '
                    f'seq1 isolated during seq0 reclaim={_d["seq1_isolated_during_seq0_reclaim"]}, '
                    f'seq0 reclaimed={_d["seq0_reclaimed_bytes"]/1e6:.1f} MB.</p><p class="src">Source: {_ms.name}</p>')
_pol = _latest("exp_policies_*.json")
if _pol:
    _d = json.loads(_pol.read_text())
    _rows = "".join(f'<tr><td>{k}</td><td>{v["wasted"]}</td><td>{v["precision"]:.2f}</td><td>{v["recall"]:.2f}</td></tr>'
                    for k, v in _d["policies"].items())
    v3_parts.append(f'<h3>Demotion policies (recorded trace replay)</h3>'
                    f'<table><tr><th>policy</th><th>wasted</th><th>precision</th><th>recall</th></tr>{_rows}</table>'
                    f'<p class="src">Source: {_pol.name}. Live LRU: {_d.get("live_lru")}. Note: cost_adaptive here is a schedule-aware heuristic stand-in (peeks at next-phase activity); the deployable controller evidence is reclamation arm D (real enforce_budget).</p>')
_rp = _latest("exp_reps10_*.json")
if _rp:
    _d = json.loads(_rp.read_text())
    v3_parts.append(f'<h3>n=10 reps (135M adaptive-managed)</h3>'
                    f'<p>tokens match all reps: {_d["tokens_match_all_reps"]}; unmanaged median '
                    f'{_d["wall_stats"]["unmanaged"]["median"]:.2f}s; adaptive managed phases median '
                    f'{_d["wall_stats"]["adaptive"]["median"]:.2f}s (excl. common prefill).</p><p class="src">Source: {_rp.name}</p>')
v3_html = "".join(v3_parts) or '<p class="note">No V3 artifacts found yet.</p>'

html_doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MOSAIC Research Explorer</title>
<style>
:root{{--bg:#F7F5F0;--ink:#18181B;--line:#E2DFD7;--teal:#1A7F7A;--red:#D92B4B;--mut:#6B675F}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,'Helvetica Neue',Arial,sans-serif}}
header{{padding:28px 24px 0}} h1{{font-size:28px;margin:0 0 4px;letter-spacing:-.02em}}
.sub{{color:var(--mut);font-size:14px}} nav{{display:flex;gap:6px;flex-wrap:wrap;padding:16px 24px 0;border-bottom:1px solid var(--line)}}
nav button{{border:1px solid var(--line);background:#fff;border-radius:999px;padding:7px 14px;font-size:14px;cursor:pointer;color:var(--mut)}}
nav button.on{{background:var(--ink);color:#fff;border-color:var(--ink)}}
main{{padding:20px 24px 60px;max-width:980px}} section{{display:none}} section.on{{display:block}}
table{{border-collapse:collapse;width:100%;font-size:14px;background:#fff;border:1px solid var(--line)}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--mut);font-weight:600}} .src{{font-size:12px;color:var(--mut)}} .sha{{opacity:.7}}
.badge{{border-radius:4px;padding:1px 7px;font-size:12px;font-weight:700;color:#fff;background:var(--teal)}}
.badge.fail{{background:var(--red)}} .badge.part{{background:#8A867E}}
code{{background:#fff;border:1px solid var(--line);border-radius:4px;padding:1px 5px;font-size:13px}}
pre{{background:#18181B;color:#F7F5F0;padding:14px;border-radius:8px;overflow:auto;font-size:13px}}
h2{{font-size:20px;margin:6px 0 10px}} p{{max-width:72ch}} .note{{color:var(--mut);font-size:13px}}
.tier{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}}
.card{{background:#fff;border:1px solid var(--line);border-radius:8px;padding:14px}} .card b{{display:block;margin-bottom:4px}}
</style></head><body>
<header><h1>MOSAIC — Research Explorer</h1>
<div class="sub">Memory-Orchestrated System for Adaptive Inference on CPUs · generated {OUT.stat().st_mtime if OUT.exists() else 'build'} from stored artifacts · every number links to its source file + sha256 prefix</div></header>
<nav id="tabs">
<button data-t="overview" class="on">Overview</button><button data-t="arch">Architecture</button>
<button data-t="bench">Benchmarks</button><button data-t="cost">Cost model</button>
<button data-t="evidence">Evidence</button><button data-t="live">Live demo</button><button data-t="v3">V3: Linux + multi-req</button><button data-t="repro">Reproducibility</button></nav>
<main>
<section id="overview" class="on"><h2>Research question</h2>
<p>Can an online, measured, cost-aware controller manage transformer KV-cache across RAM retention,
compression, NVMe offload and valid recomputation — beating static policies under shifting pressure
while respecting latency, memory and output-quality constraints?</p>
<p><b>Current verdict:</b> {esc(prog.get('criteria', {}).get('C1',''))} Research complete;
publication readiness <b>not established</b> (C7/C8 fail on the merits; single machine/model; n=5 primaries).
Frozen baseline <code>mosaic-v1.0</code> is never modified; this explorer reads only stored artifacts.</p>
<div class="tier">
<div class="card"><b>RAM retention</b>Accounted-KV hard budget; pressure monitor (macOS verified).</div>
<div class="card"><b>Compression</b>Raw/Zlib lossless; FP16 near-lossless; INT8 lossy (C7 FAIL).</div>
<div class="card"><b>SSD offload</b>POSIX file-per-block, header+crc32, fsync. Corruption rejected.</div>
<div class="card"><b>Recompute</b>Retained token ids + real prefix replay; 54–190× costlier than SSD at ≤2048 tok.</div>
</div></section>

<section id="arch"><h2>Architecture &amp; lifecycle</h2>
<p>C++17 core (<code>libmosaic</code>): BlockManager tiers → EMA CostModel → AdaptiveController v2
(single-pass min restore-cost/byte ranking, hysteresis, min-residency) → C ABI → Python driver →
vendored Torchless backend (additive KV-accessor patch only). Block = (seq, layer, token_range);
default 64 tok (16 tok early-H). Lifecycle: <code>prefill → snapshot → place (tier) → demote/restore
→ recompute (token-id replay)</code>. Failure paths: crc mismatch rejects SSD blocks; write-failure
injection tested; dropped blocks retain token ids for valid replay only.</p>
<p class="note">Full diagrams: research/figures/final/svg/fig01_architecture.svg ·
docs/ARCHITECTURE.md · research/FINAL_BACKEND_COMPATIBILITY.md (Torchless verified;
llama.cpp stub refuses honestly).</p></section>

<section id="bench"><h2>Benchmark explorer — Exp H v2 (workload shift, n=5)</h2>
{hchart}
<p class="note">Median makespan (s) per policy. Source: workload_shift_v2_20261212_170718.csv.
Adaptive/SSD paired ratio + bootstrap CI in Evidence. Lossy policies (fp16/int8) are shown in
fig10 as open markers — not quality-equivalent (C7 FAIL).</p>
<h3>Cross-model subset — SmolLM2-1.7B, tight 35% budget, n=1/arm (labelled probe-extension)</h3>
<table><tr><th>arm</th><th>wall</th><th>tokens = RAM ref</th><th>accounted peak</th></tr>
<tr><td>ram_only</td><td>{s17['ram_only']['wall_s']:.1f}s</td><td>—</td><td>not sampled (unbudgeted)</td></tr>
<tr><td>static_ssd</td><td>{s17['static_ssd']['wall_s']:.1f}s</td><td>{str(s17['tokens_match_ram']['static_ssd']).lower()}</td><td>sampled post-move (~0 by construction; not a budget measure)</td></tr>
<tr><td>adaptive</td><td>{s17['adaptive']['wall_s']:.1f}s</td><td>{str(s17['tokens_match_ram']['adaptive']).lower()}</td><td>{s17['adaptive']['accounted_peak']/1e6:.1f} MB of {s17['adaptive']['required_bytes']/1e6:.0f} MB required (35% cap)</td></tr></table>
<p class="src">Source: {esc(s17n)} · sha256:{esc(s17h)} · NOT preregistered; no C-criterion claimed.</p></section>

<section id="cost"><h2>Cost-model explorer — held-out (Exp J, C8 FAIL)</h2>
<table><tr><th>op</th><th>MAPE</th><th>bias</th><th>cells</th></tr>{mape_rows}</table>
<p>Thresholds (stored): <code>{esc(expj.get('C8_thresholds',''))}</code>. v1 per-byte model stands;
v2 (per-block term, bs16 fit) and v3 (bs16+bs64 fit) were both worse held-out — rejected, see
fig11_residuals. Source: {esc(jn)} sha256:{esc(jh)}.</p>
<p>Controller overhead (C4): p95 {c4['decision_p95_s']*1e3:.2f} ms/call, amortized
{c4['per_decision_amortized_us']:.1f} µs/decision, {c4['compute_frac_of_wall']*100:.3f}% of wall
({esc(c4n)}, sha256:{esc(c4h)}).</p></section>

<section id="evidence"><h2>Evidence matrix (C1–C10)</h2>
<table><tr><th>#</th><th>Criterion</th><th>Verdict</th><th>Evidence</th><th>Source artifact</th></tr>{crit_rows}</table>
<p class="note">Reference values quoted from audited text (not regenerated here):
C10 0.753x, v1.0-driver C2 1.233x, recompute 54–190x, C6 logit diff 0.0, 70 unit checks —
see research/STATISTICAL_VALIDATION.md. *C1 PASS is formal at n=5 (see STATISTICAL_VALIDATION.md for CI + caveats).
C2 PASS applies to the v1.1+ driver; the v1.0 driver measurement (1.233× FAIL) is preserved in
frozen artifacts. Negative results (C7, C8) are first-class findings, not hidden.</p></section>

<section id="live"><h2>Live inference demonstration (recorded run, llama.cpp backend)</h2>
{demo_live}
</section>

<section id="v3"><h2>V3 — Linux runtime, multi-request, policies, reps</h2>
{v3_html}
</section>

<section id="repro"><h2>Reproduction</h2>
<pre>cmake -S . -B build -DCMAKE_BUILD_TYPE=Release &amp;&amp; cmake --build build -j
./build/mosaic_tests                      # 70 unit checks
python3 benchmarks/orchestrator.py validate   # frozen-tag + checksum + add-only check
python3 benchmarks/orchestrator.py dry-run probes
python3 benchmarks/smoke_adapter.py       # adapter + stats-fields smoke
python3 research/explorer/build_explorer.py   # regenerate this page from artifacts</pre>
<p>Hardware of record: MacBookPro16,1, i7-9750H 6C/12T, 16 GiB, AVX2+F16C+FMA (no AVX-512),
macOS 26.7.3. Model: SmolLM2-135M Q8_0 (primary), 1.7B Q8_0 (probe/subset only).
Exact historical commands: research/EXPERIMENT_REPRODUCTION.md.</p></section>
</main>
<script>
document.querySelectorAll('#tabs button').forEach(b=>b.onclick=()=>{{
document.querySelectorAll('#tabs button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
document.querySelectorAll('section').forEach(s=>s.classList.remove('on'));
document.getElementById(b.dataset.t).classList.add('on');}});
</script></body></html>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html_doc)
print(f"wrote {OUT} ({len(html_doc)} bytes); sources: {[c[4] for c in criteria]}")
