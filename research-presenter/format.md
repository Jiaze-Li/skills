# Format: visual judgment standards

Reference: the signed-off model slide of the current deck (usually slide 2). Mechanical bounds (sizes, arrow widths, minimum gaps, dead zone) live in `tokens.py` and are enforced by `diagram_builder.py`, `equation_builder.py` (with `role=`), `audit_deck.py`, and the `deck_install.py apply` gate (`--skip image-ocr` / `--skip spacing` waives only heuristic checks; XML hard rules always run). Scientific accuracy and faithful sources remain hard rules.

## 1. Text roles and phrasing
- **Two zones only (no 15–19 pt dead zone):** choose the role first, then let `tokens.py` / builders enforce the size.
  - *Body* — what the audience must read (titles, equations, labels, captions, key sentence, box text). Scale key numbers/conclusions up for hierarchy; never shrink body to fit (simplify or split slides instead). Box titles are optional and carry content, never format words like "LOGIC CHAIN".
  - *Remark* — secondary context (citations/DOIs, source tags, colour key, axis labels/ticks, footer). Test: if the audience skipped it, would the talk still work? Yes = remark.
  - Section tag is the only exception between the two zones.
- **Explicit size & phrasing:** set explicit sizes on new/modified runs (preserve untouched user runs). Use short phrases for quick scanning and full sentences when the logic needs them; break at meaning boundaries.

## 2. Equations
- Build anything mathematical with `equation_builder.py` (never pictures or typed Unicode). Plain words and simple condition numbers (`~8 nm LSMO`, `~6× lower`) stay Arial.
- **One colour per equation** unless colour is the point of the slide (e.g. drift blue, relaxation red). A script keeps the colour of its base.
- **One symbol, one typesetting across the deck:** match the form and marks where each symbol was introduced (e.g. `E_y^{3ω}`, not bare `E_y`). Hats and vectors bold; emphasis on one symbol shows its power in the response order.

## 3. Layout
- **Balance & edges:** fill the space between title and footer rule evenly (no top-heavy stack with empty lower half); judge spacing by rendered edges, leaving clear breathing room around fractions, superscripts and figures.
- **Alignment:** deliberate alignment on shared elements (the `ω`, the `=`) or a common left edge. Arrow glyphs between steps sit alone in one centred column.
- **Accent & pacing:** orange bar marks a key box; the one key message may be orange. Group related items with light-tint cards or whitespace, and vary slide structure across consecutive slides.

## 4. Figures
- **Figure first, text second:** size the central figure as large as the panel allows, then place labels in empty margins/corners (never over data).
- **Readable information first:** if a source figure's essential text cannot stay legible, show fewer panels larger and move the full figure to a backup slide.
- **Series & wrapping:** align items of a series at the same relative position with equal visible gaps; wrap long series like an equation (`+` starts line 2, `=`/`→` at the end).
- **Operators carry meaning:** `→` (orange) when the right side is not a strict sum, `=` only for strict equality. Cause marks sit beside their sign and animate with it.
- **Paper figures & citations:** crop only stray fragments; preserve aspect ratio and axes. Place each citation beside the figure/value/claim it supports (footer only for whole-slide sources): 12 pt black Arial, surnames (`A & B` or `A et al.`), italic journal, bold volume, page/article, parenthesized year, e.g. Sala & Gambardella, *Phys. Rev. Research* **4**, 033037 (2022), Fig. 3. Link verified DOIs without printing URLs; keep internal labels consistent (`Manuscript Fig. 2a,b`, `SI Fig. S19`, `Response Letter Fig. R7b,e`).
- **Own drawings:** use `diagram_builder.py` for native flat shapes, vector arrows (solid or `dashed=True`), role-checked labels and `stack_vertical()`. Keep graphics and readable text separate; when text must stay in a plotted image (e.g. ticks), set `figsize` 1:1 to its placed slide size.

## 5. Pre-flight (visual glance)
Check rendered slides for blank equations, layering behind filled boxes, and directional sign checks (`representation.md`).
