# Build workflow: make one slide, install it safely, check it, clean up

Rule behind it (2026-11-03, a slide shipped with a 10 pt tag nobody measured): every number on the slide is checked by a tool, not by eye. Do not report a slide until stage 6 is clean.

## 0. Map and choose a layout
- Map handnote section(s) to the slide. Jack owns the logic; the layout is mine.
- Pick the layout from the logic of the slide, not from the previous slide ("logic stays, presentation form is free"): chain A→B→C = row of boxes; one quantity changing = figure left, equations right; comparison = two columns; derivation = stacked equation lines with a figure strip. Look for outside examples only when none fits.
- Write the click story (choreography.md) now; the layout must leave room for what appears later.

## 1. Frame first
Copy the section tag, title, rule line, footer and page number from the last signed-off slide of this deck (new deck: from the reference slide of `template.pptx`; never from another deck). Change only the words. This keeps tag 16 pt, title 28 pt and positions identical.

## 2. Figure first
Largest size the panel allows (format.md "Figure first"), from the sign table (content.md). Native shapes, flat, labels as native equations or 20 pt+ text. Reuse an existing figure of the deck when the same object appears again.

## 3. Then the words
Native equations, then the one key sentence; apply the text rule (content.md). For each text decide body (≥ 20 pt) or remark (12–14 pt at the edge). Arial; Cambria Math inside equations. Set the size explicitly on every run, never inherit.

## 4. Then the animation
Clicks from the story (choreography.md); count the clicks.

## 5. Install safely
**Before the edit**
1. The deck must be closed in PowerPoint. An open copy can be stale and can save itself over my edit. If it is open: close it myself **with saving**, confirm the open count is 0 (a failed close leaves the stale copy in memory and `open` then only shows the old copy; on 2026-12-02 this happened). If it will not close and the disk already holds my version, close with `saving no`.
2. Compare the saved deck with my last version or backup. Anything new is Jack's work: keep it, never rebuild it. If the file changes between my read and my install, Jack is editing live: stop, tell him, ask him to close the deck. `cmp` right before copying.
3. Back up the saved state to the scratchpad. One working deck only; no extra copies in his folder.

**Doing the edit**
- python-pptx does not see shapes inside `mc:AlternateContent` (native equations); use lxml or raw XML and write the zip back with every other part unchanged. A deck opened and saved by python-pptx keeps them.
- New shapes go last in the shape tree (earlier ones hide under later filled boxes).
- Native equation: `a14:m` inside `mc:AlternateContent` (Choice requires `a14`, Fallback a plain text box). An equation-only paragraph needs the `m:oMathPara` wrapper or nothing renders. Some math-italic Greek (𝜔) renders blank: use the plain letter.
- Replace text by exact match and assert the match count first.
- Picture: `add_picture` (gets the relationship right), then move into a group if needed. Write computed images to the scratchpad, never into Jack's folder.
- Equations from structure helpers (sub, sup, subsup, bar, delimiters, big operators), never symbol + index concatenated; one colour on every run. Before installing, copy how an earlier slide builds the same quantity. The audit fails on baseline-typed indices, index packed into a symbol run, script colour ≠ base colour.
- EMF figures: render with Quick Look (`qlmanage -t -s 4000`), crop, insert the PNG (format.md).
- Animated figures: mp4 (H.264, yuv420p) via `add_movie` with a poster frame, not GIF; text inside the video ≥ 14 pt at slide size. Details in choreography.md.

**Never let a stale copy overwrite the install.** PowerPoint saves its in-memory document when closed or when Jack saves. Order: close, read disk, compare, install, wait 15 s, open once, check. Do not click into the deck while an old copy could still be open. If the render lacks my change, first check the file on disk.

**Repair prompt ("PowerPoint found a problem with content")** = invalid XML. Never click Repair; cancel, restore backup, find the cause. Known: `a:pPr algn` takes `l`/`ctr`/`r`/`just`, not `"c"` (looks fine everywhere else); `m:jc` takes `left`/`center`; duplicate shape ids on a slide (an equation's Choice/Fallback pair legitimately shares one). Bisect with variants (frame only, no equations, no timing), restoring the backup between runs. Whitespace-only `m:t`, empty `a:t`, `m:acc` are valid. Run the audit before installing (it parses every slide); only a passing file goes into the deck folder.

After an animation target is deleted in PowerPoint (e.g. he replaces the = sign), its click disappears and the effects merge into the previous click: re-read the click structure and rebuild.

## 6. Audit, then look
- `python3 ~/.claude/skills/research-presenter/audit_deck.py DECK.pptx N` and fix everything printed for the slide. It checks: tag/title size and one-line title; text under 12 pt outside the footer (problem); 12–19 pt (note: fine for a remark, wrong for body); fonts other than Arial / Cambria Math; shapes touching the slide edge; duplicate ids; clicks; missing animation targets; deck-wide notation (same symbol typeset the same, no spelled-out "tau"/"hbar"; bold/italic differences are notes). It does not demand animation on every shape and does not flag a box wider than its panel.
- Blind spots: sizes inherited from the theme are reported as "without explicit size"; text inside pictures is not checked; equation text outside the margin is judged by its box; group children are checked only for size and font.
- Run it for the whole deck once per session; report problems on slides Jack hand-edited, do not fix his hand-made work without asking.
- **Look without taking the desktop:** save a one-slide copy in the scratchpad and run `qlmanage -t -s 1400 -o <dir> copy.pptx` (macOS Quick Look, no window). It shows what is in the file (it renders EMF that PowerPoint for Mac may drop), so use it for layout and balance. Use PowerPoint (computer use) only for the final animation and equation check; it opens on slide 1: click the thumbnail, press down one key at a time with a wait between, confirm the slide number by zooming. If the view shows old content: close, touch, wait, reopen.
- Zoom into every equation and compare index placement and colour with an earlier slide; walk the format.md checklist.
- Never report a slide as checked without having seen it.

## 7. Report
The usual short report plus the click list (choreography.md). State what the audit covered and what it cannot see (slideshow playback, video). If an edit was undone or anything unexpected happened (stale copy, lost text), say so plainly, and tell Jack to close any open copy without saving if it may be stale.

## 8. Clean up before delivery ("不要留尾巴交付")
- List and delete what this session created outside the deliverable: scratch copies, exported PNGs and screenshots, unpacked archives, helper scripts, extracted figures, copies in PowerPoint's sandbox (`~/Library/Containers/com.microsoft.Powerpoint/Data/`). Look at each target before `rm`; a same-named file that predates the session is not mine. Check the deck folder for `~$*.pptx` and extra copies.
- Close every presentation this session opened (without saving). Never close, move or save a window Jack opened himself, except the deck being edited (hard rule 2).
- While work continues keep only the minimum needed (build script, source figures) and say so; delete those at the end.
