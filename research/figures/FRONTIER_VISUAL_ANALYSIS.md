# How Frontier Labs Make Premium Research Visuals — Deep Analysis

Date: 2026-12-12. Method: live inspection of OpenAI (`openai.com/news`,
`openai.com/index/reconstructing-molecular-structures-with-ai/`), Anthropic
(`anthropic.com/news`, launch posts), Google DeepMind (`deepmind.google/blog`),
plus established knowledge of Distill.pub and systems venues (OSDI/NSDI/MLSys).
Purpose: extract the *production system* behind premium lab visuals and map
it, honestly, onto MOSAIC. This document analyzes; it changes no figures.

## Executive summary

Premium lab visuals are not a plotting style. They are the output of a
**staffed production system**: research-communication designers, data-viz
engineers, illustrators/3D artists, and editors, working from a shared
design system, with **dual review** (a scientist checks accuracy, a designer
checks composition) before anything ships. The visible result — restraint,
whitespace, direct labels, captions outside the image — is downstream of
that process. Teams that copy only the surface (a muted palette) without the
system produce decoration; teams that adopt the system get credibility.

Five traits recur everywhere:
1. **One design system, enforced.** Canvas, type, color, spacing, and image
   treatment come from tokens/components, not per-figure improvisation.
2. **Captions carry explanation; figures carry evidence.** Titles inside
   images are rare; explanation lives in a caption below the figure and in
   body text. The image itself stays immersed in labels only.
3. **Direct labeling over legends.** Series are named at the data (end-of-line,
   in-bar, adjacent), because legends force eye-travel and errors.
4. **Art-directed hero imagery per story.** Every launch/research post gets a
   bespoke cover (abstract 3D, illustration, or product render) — never a
   screenshot of a default chart.
5. **Accessibility as a pipeline stage.** Descriptive alt text, contrast
  checked color, light/dark and responsive image variants are generated
   mechanically at export, not remembered by authors.

## Case studies

### OpenAI — the image-operation model
Observed structure (fetched Dec 2026):
- **Bespoke cover art per post.** News cards carry unique generated/illustrated
  covers (e.g. "arc of blue and white stars… on a dark blue sky", molecular
  renders, product scenes) — art-directed, on-brief, never data screenshots.
  Alt text describes the artwork scene itself.
- **Inside articles, figures are evidence images with disciplined captions.**
  Example (CryoAnalysisBench post): a workflow diagram image, a three-donut
  composition chart, paired density-map panels **drawn to a common scale with
  an explicit scale bar**, and a scatter with a y=x reference line and **log
  scales stated in the caption**. Every figure has (a) a long descriptive alt
  text naming axes, series, colors, and values, and (b) an italic caption
  below the image that interprets, states conditions, and quantifies.
- **Image pipeline:** CDN-served responsive variants (`w=3840&q=90&fm=webp`,
  `-desktop-light` suffixes imply light/dark pairs), grid cards with a
  media on/off toggle. The same figure must survive card, article, and
  social crops — composition keeps critical content center-safe.
- **Typography/space:** near-black on white, vast whitespace, hairline rules,
  small-caps category eyebrows ("Research", "Publication"), date+type meta
  above the headline. The page feels like an editorial product, not a README.

Lesson: OpenAI's premium feel = art-directed covers + caption discipline +
industrial image pipeline. The charts themselves are conventional; the
*system around them* is the premium part.

### Anthropic — the editorial/warm system
- **Warm paper canvas** (cream/off-white), **serif display headlines** with
  generous leading, terracotta/clay accent color, muted earthy supporting
  palette. The overall register is "well-edited journal", not "tech launch".
- **Imagery:** soft illustration and photography with warm grading, video
  thumbnails for launches, spot illustrations rather than 3D spectacle.
  Diagrams (in research posts) are hand-feeling, low-contrast, annotated in
  prose-like captions — explanation is woven into reading flow.
- **Reading experience first:** long-form posts are typographically paced
  (measure ~65ch, large body size, pull sections), figures interrupt sparingly
  and are captioned in the same warm register. Restraint signals confidence.
- This warm-paper + quiet-type system is evidently the ancestor of the
  MOSAIC reference style adopted in our Fig 1 redesign (warm canvas, slate
  text, single accent families, generous whitespace, small tracked headers).

Lesson: Anthropic proves *warmth + restraint* reads more premium than
*dark + neon*. Serif display + paper background = borrowed editorial trust.

### Google DeepMind — the product-lockup system
- **Per-model SVG lockups/icons** (Gemini, Veo, Lyria, Genie… each with a
  bespoke glyph/graphic) reused across nav, cards, and posts — a logo-like
  visual identity per artifact, rendered as crisp vector SVG.
- **Card-grid news index** with generated/real imagery per story, category
  eyebrows (Models/Research/Science), consistent cropping and rounding.
- Inside posts: clean sans, Google-grade spacing, charts with direct labels
  and minimal axes; science posts pair imagery (protein structures, weather
  maps) with method diagrams.
- Ecosystem consistency: the same lockups and type scale from blog → model
  pages → papers, so a reader recognizes the lab in one glance.

Lesson: DeepMind treats every visual as a *brand asset with a system*, down
to per-product marks. Consistency compounds: the 50th figure is free because
the system answers 90% of decisions.

### Distill.pub (legacy gold standard)
The now-archived journal that defined interactive research communication:
D3-driven figures with sliders/toggles, scroll-triggered animation, math
typeset inline, diagrams annotated step-by-step. Its lesson survives in lab
blogs: **interactivity is used only where a static figure would lie by
omission** (e.g. showing a distribution you can resample), and every
interactive element has a static fallback state that still reads correctly
in print/PDF.

### Systems venues (OSDI / NSDI / MLSys / SOSP papers)
PDF-first constraints produce a different but related premium:
- **Vector everything** (PDFLaTeX/matplotlib PDF backend, Type-1/42 fonts);
  figures sized to column inches (3.5in/7in) with type ≥8pt at final size.
- **Direct labeling, no chartjunk** (Tufte lineage): strip legends where
  possible, end-of-line labels, hairline grids, muted semantic colors.
- **Figure budget discipline:** 4–8 figures per paper, each earning its
  placement; captions carry n, conditions, and takeaway in 2–3 sentences.
- Architecture diagrams are the prestige surface: aligned components,
  consistent arrow semantics (data vs control), state machines drawn as
  rings/pills — exactly the conventions in our Fig 1 redesign brief.

## Anatomy of premium visuals (the components)

### 1. Canvas and grid
Fixed page/figure sizes per surface (single/double column, card aspect,
hero aspect) with an explicit margin system. Whitespace is *allocated*,
not leftover: titles, figures, and captions sit on a shared baseline grid
so heterogeneous content aligns pixel-perfect. Our MOSAIC sizes
(3.5in/7.0in, 600-DPI PNG, vector PDF/SVG) mirror the venue constraint.

### 2. Typography hierarchy
Display (serif or tight sans, large, sentence case) → headline → body →
caption (small, often italic or grey) → eyebrowlabels (uppercase, tracked
110–200, tiny). Tabular lining figures for data so columns align. The
hierarchy does the storytelling; decoration is unnecessary. Anthropic leans
serif-display; OpenAI/DeepMind lean grotesque sans; venues use Times-class
serifs at 8–10pt inside figures.

### 3. Color systems
Semantic, not decorative: one accent per concept family (e.g. our teal =
resident/active, crimson = compression/pressure, navy = storage/execution,
grey = evicted), colorblind-safe triples (Okabe–Ito family), redundant
encoding (color + marker + linestyle), and contrast-checked text pairs.
Dark-mode variants are generated, not inverted by eye. Rainbow defaults and
per-figure hue shopping are the instant tell of an unstaffed pipeline.

### 4. Imagery taxonomy (each type has a job)
| Type | Job | Examples |
|---|---|---|
| Hero/cover art | identity, click, mood | OpenAI star-arcs, Anthropic clay illustrations, DeepMind renders |
| Schematic diagrams | architecture/state | our Fig 1: zoned bands, block grids, rings |
| Data charts | evidence | direct-labeled, caption-carried interpretation |
| Renders/photos | reality grounding | cryo-EM maps "drawn to one scale" with scale bar |
| Interactive figs | exploration | Distill-style sliders (static fallback mandatory) |
| Product lockups | recognition | DeepMind per-model SVG marks |
Confusing types (chart as hero art, diagram as evidence) is the common amateur tell.

### 5. Annotation grammar
Direct labels at the data; thresholds labeled at the line ("y=x", "C1 limit");
scale bars and units on the figure; sample sizes in captions; **explanation
below the figure, never inside it** (except 1–3 word edge labels). OpenAI's
alt texts are the extreme form: a full prose description of axes, series,
colors, and key values per figure.

### 6. Motion/interaction (web only)
Scroll-triggered reveals, hover cross-highlighting linked across panels,
and parameter sliders — used sparingly, always with a correct static state,
and never in the PDF. Labs treat motion as rhetoric: it spends attention,
so it must buy understanding.

### 7. Accessibility & export pipeline
Alt text per image; contrast ≥4.5:1 for text; colorblind-safe encodings;
responsive crops (center-safe critical content); light/dark pairs;
print = vector PDF at column size. These are export-stage transforms in a
component pipeline, which is why they never get forgotten.

## Production pipeline (how it actually gets made)
1. **Brief/storyboard** — researcher + designer agree the figure's one claim
   and its type (diagram vs chart vs render) before any pixels.
2. **Sketch/low-fi** — paper or grey-box layout fixing hierarchy and labels.
3. **Build** — vector (Figma/Illustrator/SVG-code) for diagrams; code
   (D3/Plotly/matplotlib-with-style-system) for data; 3D/render for heroes.
4. **Dual review** — scientist verifies every number/label; designer verifies
   alignment, type, contrast, overlap at final size. Both must pass.
5. **Export matrix** — PDF/SVG/PNG, light/dark, responsive crops, alt text.
6. **Publish + archive** — source data, script, and assets versioned together
   so the figure can be regenerated or corrected (our manifests mirror this).
Staffing is the point: labs employ research-communication designers and
data-viz engineers as first-class team members; the style guide is code.

## Why default plotting looks amateur (the 8 tells)
Rainbow categorical defaults; legend boxes covering data; titles restating
the axis; default font at default size (illegible at column width);
3D/shadow/gradient effects; inconsistent colors across figures of one paper;
explanatory paragraphs baked into the image; and no caption/alt discipline.
Every one is a *process* absence, not a talent absence.

## Mapping to MOSAIC (adopted vs gaps)
**Already adopted:** design-system tokens (palette/type/sizes), vector-first
exports at column sizes, direct labels, captions in manifests/docs, provenance
hashing + numeric asserts (our dual-review analog), negative-result figures,
plumbing so every figure regenerates from raw data (`make_figures.py`).
**Gaps worth closing (Wave 2, in priority order):**
1. **Alt text per figure** — add a full descriptive `alt` field to manifests
   (OpenAI-grade: axes, series, values) — cheap, high accessibility value.
2. **Hero/cover motif for the paper/blog landing** — one abstract block-grid
   artwork (our tier-grid language as identity art), clearly decorative and
   separate from evidence figures; never substituted for data.
3. **Light/dark pairs** — generate dark-canvas variants of Fig 1 set for web.
4. **Interactive exploratory figures** (Plotly) for internal analysis only,
   with static fallbacks — not for the paper PDF.
5. **Caption specimens in the paper draft** — every figure gets the
   OpenAI-style italic caption (claim + conditions + n) at integration time.
**Deliberately not adopted:** motion/scrollytelling (systems-paper PDF is the
target surface), photography/3D spectacle (would misrepresent a CPU-runtime
result), per-figure illustration freelancing (breaks the token system).

## Bottom line
Premium lab visuals = a staffed pipeline (brief → design system → dual review
→ export matrix) whose surface traits — whitespace, direct labels, captions
below, semantic color, bespoke covers — are *consequences*, not tricks.
MOSAIC already implements the pipeline core (tokens, read-only data,
asserts, manifests, QA gate). The remaining frontier-lab lesson is mostly
**discipline at the edges**: alt text, hero-art separation, and dark/responsive
variants generated mechanically — none of which may ever outrank the evidence.
