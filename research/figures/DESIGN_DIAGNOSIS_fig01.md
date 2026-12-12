# Figure 1 redesign — diagnosis of the rejected version (2026-12-12)

Source inspected: `scripts/fig01_overview.py` (matplotlib FancyBboxPatch)
and its render `final/png/fig01_overview.png`. Previous version preserved
under `before/` for comparison.

## Why it failed
1. **Uniform boxes, no hierarchy.** Every component was the same rounded
   rectangle with centered bold title + grey subtitle at fixed offsets.
   Kernel, manager, controller, tiers, and driver were visually identical,
   so nothing read as primary/secondary/infrastructure.
2. **Forced three-column layout.** Architecture, strategy list, and results
   were compressed side-by-side; each column was too narrow for its text,
   causing systematic overflow (controller title spilling into BlockManager,
   tier subs wider than tier boxes, findings lines clipped at panel edge).
3. **Strategy list as vertical cards** duplicated what the architecture
   column already showed (tiers), wasting the middle third.
4. **Results as a bullet panel** inside the architecture figure — decorative
   callout card, exactly what analytical figures should replace. It also
   forced tiny type and edge-clipping.
5. **Arrows without routing discipline.** Diagonal/curved arrows between
   adjacent boxes, labels placed at midpoints colliding with box borders
   and titles ("decide", "snapshot/restore", "serve" all struck through
   component edges). No distinction between data flow and control flow.
6. **Text-inside-everything.** Detailed explanations lived inside boxes
   instead of captions; at paper width this became illegible micro-type.

## Redesign principles (applied)
- **Separate figures by job:** Fig 1 = architecture only (no results).
  Results stay in analytical Figs 2–7. Old overview retired to `before/`.
- **Spatial grouping by zone:** Decode band / MOSAIC core band / memory
  hierarchy bands, separated by light tint + small zone labels, not boxes.
- **Memory tiers as a hierarchy:** four aligned horizontal bands with
  cost annotations, fed by one decision process (diamond + distribution
  bus) — decisions shown as a process, not a list.
- **Two arrow languages:** solid ink = KV data flow; dashed teal = control
  (decisions/budget); dashed slate = feedback (measured times → EMA).
  All routing elbowed (right-angle) on a coarse grid; labels sit in
  whitespace beside segments, never on boxes.
- **Concise in-figure text** (title + ≤2 short lines per component);
  explanation moves to the caption (`fig01_caption.md`).
- **SVG-native authoring** (`mosaicfig/svgkit.py`): hand-placed coordinates,
  editable SVG as source of truth, CairoSVG → vector PDF + 600-DPI PNG.

## Numbering impact
New Fig 1 (architecture) replaces the retired overview in slot 1; existing
Figs 2–7 keep their numbers and references unchanged.
