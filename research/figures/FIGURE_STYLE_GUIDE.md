# MOSAIC Figure Style Guide

Single source of truth: `scripts/mosaicfig/style.py`. Every figure script
imports it; ad-hoc rcParams in figure scripts are a QA failure.

## Identity — Geometric Silence (reference style, supersedes Wave-1 palette for diagrams)
Warm off-white canvas `#F7F5F0`, thin `#E2DFD7` dividers, bold `#18181B` title +
`#64748B` one-line subtitle, uppercase tracked section headers. Palette:
Deep Teal `#1A7F7A` (RAM/ingest), Crimson Coral `#D92B4B` (compression/
pressure/thresholds), Deep Slate Navy `#1E293B` (SSD/execution), Muted Gray
`#94A3B8` (evicted/inactive). KV blocks = rounded-square grids (rx=3) inside
rounded tier containers; control loops = circular node-and-arc rings; states =
pills with curved arrows and 1-2 word edge labels. Architecture diagrams are
hand-authored SVG (`mosaicfig/svg2.py`) — every `<text>` carries explicit inline
font-family/font-size/font-weight/fill (no CSS blocks; CairoSVG drops them to PNG).
Diagram label truthfulness: implementation codecs are zlib/FP16/INT8 (never LZ4)
and the dropped state is drop-for-recompute with tokens retained.

## Palette
| Token | Hex | Use |
|---|---|---|
| INK | `#1B3A5C` | adaptive (primary subject), titles |
| TEAL | `#0E7C7B` | SSD offload (lossless) |
| STEEL | `#5B7FA6` | zlib compressed (lossless) |
| AMBER | `#D98E00` | INT8 (lossy — always dashed) |
| AMBER_LT | `#E8B33D` | FP16 (lossy — always dashed) |
| SLATE | `#6B7280` | RAM-only / neutral |
| GREY_DASH | `#9AA3AD` | recompute (always dotted) |
| VERMILION | `#C0392B` | failures, limits, refuted claims |

Encoding is never color-alone: policy = color + marker + linestyle
(`POLICY_STYLE` in style.py). Lossy policies are always in the amber
family and labeled "(lossy)" in legends.

## Typography
DejaVu Sans (bundled with matplotlib; identical rendering on macOS/Linux
clean checkouts). Base 9pt; panel titles 10pt bold with `A/B/C/D` prefix
(`loc="left"`); tick labels 8pt; annotations 7.5–8.5pt. No figure may
require a font not present in a clean environment.

## Sizes & exports
- Single-column 3.5×2.6 in; double-column 7.0×3.2 in (strip) or
  7.0×4.6 in (2×2); overview 7.0×4.4 in.
- Every final figure: PDF (vector, Type42 fonts), SVG (editable, text as
  text), PNG at 600 DPI. `bbox_inches="tight"` is used; text must remain
  legible at final paper width (QA: render check at 100%).

## Axes & annotation conventions
- Spines: top/right removed; subtle dashed grid on the value axis only.
- Log scales always labeled "(log scale)" in the axis title; never silently.
- Every quantitative axis carries units. Sample sizes (`n=`) appear in
  titles or captions. Uncertainty = method + level + seed (see manifests).
- Budget lines: vermilion dashed with numeric label. Thresholds from the
  preregistration (C1 0.90/1.00, C7 +2%/98%) drawn and labeled as such.
- Refuted/failed criteria are annotated FAIL in-panel, never omitted.

## Honesty rules (binding)
1. Raw data (`benchmarks/results/`) is read-only; loaders assert internal
   consistency (JSON vs CSV) before plotting.
2. No invented CIs, no interpolated points, no simulated-as-measured data.
3. By-construction values (codec size ratios) are labeled as such, never
   plotted as measurements.
4. Missing/blocked panels are recorded in FIGURE_INDEX.md with the reason.
5. Negative results (no crossover, C7/C8 FAIL) are first-class figures.

## Regeneration (clean checkout)
```bash
python3 research/figures/scripts/make_figures.py            # all Wave-1 figures
python3 research/figures/scripts/make_figures.py fig06_statistical_evidence.py  # one figure
```
Requires: matplotlib, numpy, pandas; for SVG-native architecture figures additionally CairoSVG 2.9.1 + system libcairo (e.g. `brew install cairo && python3 -m pip install cairosvg`). Hand-authored SVG is the source of truth for diagrams; CairoSVG produces the vector PDF and 600-DPI PNG deterministically. No network needed at generation time.

## Geometric Silence identity + integrity rules (2026-12-12 addendum)
MOSAIC's visual identity is **Geometric Silence**: minimal ink, strict
alignment, quiet whitespace, semantic color only. Scientific accuracy and
readability outrank minimalism — never remove essential information for brevity.
1. **Text:** no explanatory paragraphs, decorative boxes/badges, or gratuitous
   subtitles inside figures. Main title + concise direct labels preferred.
   Axis titles/units/ticks, panel IDs (A/B/C), statistical annotations, and
   necessary methodological labels (budgets, thresholds, tier semantics) are
   required, not decoration. Overflow explanations belong in captions/manifests.
2. **Consistency:** one design system; compositions may vary by question.
   Direct labels preferred; compact legends only where direct labels would
   collide. Architecture state labels must be real system states.
3. **Data availability (verified before plotting):** every figure manifest
   carries `data_availability` ∈ {DATA AVAILABLE, PARTIAL DATA, DATA MISSING,
   DIAGRAM}. Partial/missing panels are documented, never filled with
   placeholder or simulated data. Sample counts and uncertainty preserved.
4. **Statistics:** CIs only when properly calculated (named method/seed/n in
   manifest). Median/mean/percentile/raw points visually distinguished.
   Consistent units/scales; no deceptive axis truncation — truncated axes use
   position (point) encoding, never bars, and are labeled.
5. **QA gate:** render at publication size, inspect the image, verify at
   two-column scale. No visual approval without actual inspection
   (recorded in FIGURE_QA_REPORT.md). A figure is complete only with
   source data + script + exports + manifest + visual QA result.
6. **Parallel safety:** loaders consume only stable, completed artifacts
   (never partially-written files); visualization work is confined to
   research/figures/ and must not interfere with running experiments.
