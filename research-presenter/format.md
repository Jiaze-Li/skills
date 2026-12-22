# Format: visual judgment standards

Sizes, colours, positions and the difference between text and math are fixed in code: `tokens.py` (type scale, palette, grid), `slide_builder.py` and `layouts.py`. This file holds only what needs judgment. In an existing deck, match its signed-off model slide (usually slide 2). Scientific accuracy and faithful sources remain hard rules.

## 1. Text
- **Choose the style by what the text does,** never by how much room is left:
  - `key`: the one message of the slide, at most one. `heading`: names a column or row. `body`: anything the audience must read. `equation`: a displayed equation.
  - `label`: names inside a drawing, axis names. `note`: sources and conditions. Test: if the audience skipped it, would the talk still work? If not, it is `body`.
- When text does not fit, cut words, give it more room or split the slide. Headings carry content, never format words like "LOGIC CHAIN".
- Use short phrases for quick scanning and full sentences when the logic needs them; break lines at meaning boundaries.

## 2. Equations
- Every variable and relation is `$...$`, inside a sentence too. Plain words, units and simple condition numbers (`~8 nm LSMO`, `~6× lower`) stay text.
- **One colour per equation** unless colour is the point of the slide (e.g. drift blue, relaxation red). A script keeps the colour of its base.
- **One symbol, one typesetting across the deck:** match the form and marks where each symbol was introduced (e.g. `E_y^{3ω}`, not bare `E_y`). Hats and vectors bold; emphasis on one symbol shows its power in the response order.

## 3. Layout
- **Start from `layouts.py`** and choose by what the audience must do: read one figure (`figure_takeaway`), compare two (`compare`), follow a chain of reasoning (`derivation`), connect data to a fit (`figure_params`), take stock (`summary`). Vary the arrangement across neighbouring slides.
- **Leave the layouts when the idea needs it** (a mechanism drawing, one large figure, an annotated equation), and keep the grid: `layouts.columns()`, `body_zone()`, the fixed `key()` and `source()` places. No boxes around text only to fill space.
- Balance the area between title and footer; no top-heavy stack over an empty lower half. Align shared elements (the `ω`, the `=`) or a common left edge. Arrow glyphs between steps sit alone in one centred column.

## 4. Figures
- **Figure first, text second:** size the central figure as large as the panel allows, then place labels in empty margins/corners (never over data).
- **Readable information first:** if a source figure's essential text cannot stay legible, show fewer panels larger and move the full figure to a backup slide.
- **Series & wrapping:** align items of a series at the same relative position with equal visible gaps; wrap long series like an equation (`+` starts line 2, `=`/`→` at the end).
- **Operators carry meaning:** `→` (orange) when the right side is not a strict sum, `=` only for strict equality. Cause marks sit beside their sign and animate with it.
- **Paper figures & citations:** crop only stray fragments; preserve aspect ratio and axes. Place each citation beside the figure/value/claim it supports (footer only for whole-slide sources): 12 pt black Arial, surnames (`A & B` or `A et al.`), italic journal, bold volume, page/article, parenthesized year, e.g. Sala & Gambardella, *Phys. Rev. Research* **4**, 033037 (2022), Fig. 3. Link verified DOIs without printing URLs; keep internal labels consistent (`Manuscript Fig. 2a,b`, `SI Fig. S19`, `Response Letter Fig. R7b,e`).
- **Own drawings:** native shapes and arrows from `Slide.rect()` / `Slide.arrow()`. Keep graphics and readable text separate; when text must stay in a plotted image (e.g. ticks), set `figsize` 1:1 to its placed slide size.

## 5. Pre-flight (visual glance)
Check rendered slides for blank equations, layering behind filled boxes, and directional sign checks (`representation.md`).
