# Format: default visual standards (L3)

Reference: the signed-off model slide of the current deck (usually slide 2). Match it by default. These are visual standards, not universal scientific constraints; allow a reasoned exception if clarity or the source requires it. Report material deviations. Scientific accuracy and faithful sources remain L1.

## 1. Text: sizes, kinds, fonts
- **Explicit size:** set the intended point size on every generated or modified text/equation run, including tags, labels, captions and remarks; do not rely on inherited theme sizes. Preserve untouched user-authored runs. Verify effective size in the rendered slide and use the audit where applicable.
- **Page title:** 28 pt, bold, black, Arial, one line, left, same position on every slide.
- **Section tag** (e.g. "01 / MOTIVATION"): 16 pt, bold, dark blue, small orange bar to its left, same position on every slide.
- **Two kinds of text:** decide the kind for each text before choosing its size.
  - *Body* = information the audience is expected to read: titles, equations, labels, captions next to or inside a figure (including small analogy sketches), the key sentence, text in boxes. **20 pt or more, black.** Make room by adjusting layout, simplifying content or splitting slides before shrinking essential text. Box titles are optional; if used, 22–24 pt and they carry content, never format words like "LOGIC CHAIN".
  - *Remark* = there for another reason (citation or DOI, paper source tag, "E exaggerated" under the big E, colour key, a definition kept for completeness, footer, supplementary notation). **12–14 pt**, at the side or edge, **never grey**, never under 12 pt. Test: if the audience skipped it, would the talk still work? Yes = remark. Avoid shrinking body to make room or making remarks compete with the main message.
- **Fonts:** Arial throughout for words (titles, tags, captions, key sentences, remarks, words in boxes). Math symbols and formulas are native equations (Cambria Math, rendered by the equation engine) at the size of the surrounding role: equations in boxes 22–24 pt, big figure labels about 30 pt. This includes single symbol labels in a figure (∫f₀Ω, Q_xxz, j_y⁽³⁾, E, Ω): do not type them as text boxes even with Cambria Math set (typed text gets wrong sub/superscripts, no bold-italic Greek, different integral signs). Copy the run properties (size, colour, bold/italic) of an existing equation of the same quantity. Labels Jack typed himself stay unless he asks.

## 2. Equations
- Anything mathematical is a **native, editable equation in standard typesetting**, however small: formulas, symbols, indices, hats, bars, integrals, sums. Never pictures, never Unicode typed as text; `audit_deck.py` flags math symbols typed as Cambria Math text.
- Sub/superscripts come from equation structure, never a letter typed on the baseline or packed into the symbol's run: ∂ₐ∂ᵦ is ∂ with subscript a, ∂ with subscript b; f₀ₙ is f with subscript 0n. Build generated equations with the structure functions; copy the form from an earlier slide (slide 9 shows Q_abc, ∂ₐ∂ᵦΩ, f₀ₙ).
- **One colour per equation** unless the colour is the point of the slide (e.g. drift term blue, relaxation term red). A script has the colour of its base (Ω_{n,c} entirely orange). Pass the colour to every run, including indices, brackets, bars, big operators.
- **One symbol, one typesetting across the deck:** f⁽ⁿ⁾ is a superscript, f₀ a subscript, same bold/italic for vectors; also inside text-box labels (their baseline setting). Before building a slide look at how earlier slides typeset each symbol; at the end scan the other slides for the same symbols. The marks a quantity carries belong to it: if E_y is E_y^{3ω} where introduced, later slides write E_y^{3ω}, not bare E_y. Copy the exact form from the slide where it was introduced; the audit lists bare/marked mismatches as notes, judge each.
- Readable at the back of the room; hats, vectors bold. Emphasis on one symbol (e.g. E) shows its power in the response order.

## 3. Layout
- **Margins:** one common margin for title, tag, text columns and footer. Panels and figures may be wider than the title but never touch the slide edge (keep ~0.3 cm); nothing touches a panel or box edge inside a panel. Panels resize freely; content inside keeps equal padding.
- **Judge by what the audience sees:** a text/equation box wider than its panel is fine if the visible text stays inside. Presentation first, audit second.
- **Balanced layout:** content fills the area between title and footer rule. No list/outline/row of boxes in the top half with the lower half empty: spread it as cards (equal height, equal gaps, number or label left, one-line explanation) or enlarge the figure. Left and right halves carry comparable weight; margins above and below about equal. Squint at the render: no large empty band, no crowded corner.
- **Alignment:** centred or aligned deliberately, never accidentally off-centre. Text and equations share a clear alignment (proportionality signs lined up). Items in a series (stacked labels 1ω/2ω/3ω, rows of steps, equation lines) align on their shared element (the ω, the =), or on one common left edge when the shared part is at the start; equal sizes. Arrow glyphs between steps sit alone in one centred column, thick, aligned with each other.
- **Accent:** orange bar marks a key box; the one key message may be orange.

## 4. Figures
- **Figure first, text second (when a figure is central):** fix figure size and position first, as large as the panel allows; then place labels, signs and notes around it in its empty corners and margins. A label's position never caps the figure's size. Image margins are transparent, so labels may sit over them; place labels in empty space, never over data. Row layout: one line per series, equal map sizes, just enough gap for the sign.
- **Readable information first:** text inside a picture cannot be resized. Decide which text the audience must read (peak index, material, curve label) and size/crop the figure until it is about 12 pt or more on the slide. Panel letters and axis titles stay; they may be small. If the whole figure cannot be that large, show fewer panels larger (the full figure goes to a backup slide). Labels the figure lacks (e.g. material name) are added as 20 pt Arial text.
- **Series items align abstractly:** items of one series (titles f0, f(1), f(2); maps; signs) sit at the same relative position in their own cell (e.g. top-left corner of their map, same height). Equal gaps between items and equal margins to the panel edge on both sides. Check visible edges, not image edges: transparent margins hide real distances.
- **Wrap a long series like an equation:** break where the equation would break; the operator (+) starts the second line; the result (= or →) goes at the end.
- **Operators carry meaning:** → (orange, like the key arrows) when the right side is not a strict sum (e.g. the total contains all orders), = only for strict equality. Cause marks sit next to the sign they belong to (the E arrow right above the first +) and animate with it.
- **Paper figures:** crop only stray fragments from neighbouring panels; never stretch; keep citation and axis meaning intact.
- **EMF:** PowerPoint for Mac (16.115.2) draws Windows-made vector EMF (Origin) only partly, while Quick Look and PowerPoint Online show it fully. Do not paste such EMF. Render with Quick Look (`qlmanage -t -s 4000`), crop the white margin, insert the PNG; keep the original untouched. Check every paper figure for this.
- **Own drawings:** prefer flat shading, no outlines and native editable grouped shapes when suitable. Labels reuse the equation symbols.

## 5. Pre-flight checklist (look at the rendered slide)
1. Title 28 pt, one line; tag 16 pt in the standard spot.
2. All body text ≥ 20 pt; only remarks/footer smaller (≥ 12 pt, not grey). Check explicit sizes on changed text and equations.
3. Layout balanced; title, text, footer inside the margin; panels not touching the slide edge; nothing clipped; visible text inside its panel.
4. Information the audience must read inside figures is readable.
5. Equations render (none blank); arrows centred and aligned; series items aligned on their shared element.
6. New shapes not hidden behind a filled box.
7. Relevant directional figures match their equation-derived sign check (representation.md).
