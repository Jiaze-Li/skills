# Build workflow: implement, validate and deliver

## 0. Build from the design (L2/L3)

Use the chosen slide message, representation and speaking sequence, not a fixed layout recipe. For local edits work within the discussed scope. Reuse the approved frame (tag, title, footer and page number) from the current deck or template. Apply format.md; use native editable equations and shapes where suitable. Place central visual information at a useful readable size, then arrange text, labels and other elements. For relevant animation use the click intent in representation.md and implementation guidance in choreography.md.

## 1. Install safely (L1)
**Before the edit**
1. The deck must be closed in PowerPoint. An open copy can be stale and can save itself over my edit. If it is open: close it myself **with saving**, confirm this specific deck is no longer open; never close unrelated presentations. If the close fails or the saved state is uncertain, stop rather than discard unsaved work.
2. Compare the saved deck with my last version or backup. Preserve any user changes; if no previous baseline exists, treat the current saved deck as authoritative. If the file changes between my read and my install, Jack is editing live: stop, tell him, ask him to close the deck. `cmp` right before copying.
3. Back up the saved state to the scratchpad before editing. One authoritative deck only; no check copies in his folder. Retain the backup until successful validation; do not delete the only recovery copy if validation fails.

**Doing the edit**
- python-pptx does not see shapes inside `mc:AlternateContent` (native equations); use lxml or raw XML and write the zip back with every other part unchanged. A deck opened and saved by python-pptx keeps them.
- New shapes go last in the shape tree (earlier ones hide under later filled boxes).
- For an editable 3D device illustration, use a simple oblique projection of the device and substrate as freeform faces, flat shading, no outlines, and group the faces so the object moves as one. Use this technique when a 3D representation is appropriate; it is not a required representation.
- Native equation: `a14:m` inside `mc:AlternateContent` (Choice requires `a14`, Fallback a plain text box). An equation-only paragraph needs the `m:oMathPara` wrapper or nothing renders. Some math-italic Greek (𝜔) renders blank: use the plain letter.
- Replace text by exact match and assert the match count first.
- Picture: `add_picture` (gets the relationship right), then move into a group if needed. Write computed images to the scratchpad, never into Jack's folder.
- Equations from structure helpers (sub, sup, subsup, bar, delimiters, big operators), never symbol + index concatenated; one colour on every run. Before installing, copy how an earlier slide builds the same quantity. The audit fails on baseline-typed indices, index packed into a symbol run, script colour ≠ base colour.
- EMF figures: render with Quick Look (`qlmanage -t -s 4000`), crop, insert the PNG (format.md).
- Animated figures: mp4 (H.264, yuv420p) via `add_movie` with a poster frame, not GIF; text inside the video ≥ 14 pt at slide size. Details in choreography.md.

**Never let a stale copy overwrite the install.** PowerPoint saves its in-memory document when closed or when Jack saves. Order: close, read disk, compare, install, wait 15 s, open once, check. Do not click into the deck while an old copy could still be open. If the render lacks my change, first check the file on disk. After a successful safe edit, the default is to reopen the authoritative original deck in PowerPoint, bring it to the foreground and navigate to the changed slide for Jack's review (for multiple slides, the first affected slide unless he requested another). Confirm the deck identity and slide number. If desktop access, safe reopening or navigation is unavailable, or Jack requests otherwise, disclose any unfinished action; never open a scratch copy as a substitute.

**Repair prompt ("PowerPoint found a problem with content")** = invalid XML. Never click Repair; cancel, restore backup, find the cause. Known: `a:pPr algn` takes `l`/`ctr`/`r`/`just`, not `"c"` (looks fine everywhere else); `m:jc` takes `left`/`center`; duplicate shape ids on a slide (an equation's Choice/Fallback pair legitimately shares one). Bisect with variants (frame only, no equations, no timing), restoring the backup between runs. Whitespace-only `m:t`, empty `a:t`, `m:acc` are valid. Run the audit before installing where available; investigate failures. Do not install a structurally suspect file. Formatting-only exceptions or false positives may be documented rather than blocking a safe edit.

After an animation target is deleted in PowerPoint (e.g. he replaces the = sign), its click disappears and the effects merge into the previous click: re-read the click structure and rebuild.

## 2. Audit and visual inspection (L2)
- `python3 ~/.claude/skills/research-presenter/audit_deck.py DECK.pptx N` Review its output and fix real integrity defects or material visual issues on the affected slide; document justified exceptions and false positives. A clean audit is not proof of a valid or effective presentation. It checks: tag/title size and a title-length heuristic; text under 12 pt outside the footer (problem); 12–19 pt (note: fine for a remark, wrong for body); fonts other than Arial / Cambria Math; shapes touching the slide edge; duplicate ids; clicks; missing animation targets; deck-wide notation (same symbol typeset the same, no spelled-out "tau"/"hbar"; bold/italic differences are notes). It does not demand animation on every shape and does not flag a box wider than its panel.
- Blind spots: sizes inherited from the theme are reported as "without explicit size"; text inside pictures is not checked; equation text outside the margin is judged by its box; group children are checked only for size and font.
- For a new deck or restructure, inspect the whole deck; for a local edit use the affected slides and the script's deck-wide notation check. Report relevant unrelated problems rather than silently changing hand-edited slides. The existing script assumes template coordinates and slide XML numbering; after slide reorder or a nonstandard template verify the target slide and interpret its results cautiously.
- **Look without taking the desktop:** save a one-slide copy in the scratchpad and run `qlmanage -t -s 1400 -o <dir> copy.pptx` (macOS Quick Look, no window). It shows what is in the file (it renders EMF that PowerPoint for Mac may drop), so use it for layout and balance. Use PowerPoint (computer use) when available for final equation and animation checks; it opens on slide 1: click the thumbnail, press down one key at a time with a wait between, confirm the slide number by zooming. If the view shows old content: close, touch, wait, reopen.
- Inspect new/changed equations and relevant consistency with earlier slides; walk the applicable format.md checklist.
- Never report visual inspection without seeing the render or actual slide. If the environment cannot render or play the deck, do what can safely be verified and state the limitation.

## 3. Rehearsal II — after building (L2)

For a new deck or significant restructure, rehearse the actual presentation with the planned spoken explanation, using the available visual output in slide order. On a materially changed mechanism or animated slide, do the same locally. Check whether the visible information at each meaningful beat supports the spoken idea; look for unexplained symbols, premature reveals, unclear evidence, excess text that a better representation could replace, visual overload and major story gaps. Improve important issues and stop at a usable, editable foundation. For cosmetic edits, inspect the affected render instead of rehearsing the whole talk.

Record the actual coverage, not a self-awarded quality score:

- Structural only: read the file/outline, shapes and animation metadata; this is not visual or playback verification.
- Static visual: inspect actual rendered slides/screenshots with the spoken story; static renders do not establish the initial or intermediate animation state.
- Playback/real states: inspect real slideshow click-state screenshots or actual playback for significant animated slides where possible. Distinguish real screenshots from inferred states and state which clicks/slides were checked. Screenshots cannot establish continuous motion timing.

A fresh audience critic is optional for important talks; if used, give it the spoken context and visible state in order, without future answers or source material that the audience would not have. Treat findings as suggestions, not a proof of audience comprehension. No mandatory subagent, screenshot automation, exhaustive review loop or fixed pass count.

If rendering or playback is unavailable, disclose the lower coverage and outstanding checks; never imply that structural inspection is equivalent to seeing the presentation. Do not block an otherwise safe and useful draft solely for lack of optional playback capability.

## 4. Report and stop

Briefly report what changed, what Jack will see, meaningful click changes, material scientific choices/gaps, deviations, and what was or was not verified. Keep the common outline synced as described in SKILL.md. If a stale copy or failed edit occurred, say what was restored and what is still at risk. Do not claim the deck is scientifically proven or fully rehearsed merely because the audit passes. Stop after addressing major issues; optional polish belongs to Jack.

## 5. Clean up before delivery
- List and delete what this session created outside the deliverable: scratch copies, exported PNGs and screenshots, unpacked archives, helper scripts, extracted figures, copies in PowerPoint's sandbox (`~/Library/Containers/com.microsoft.Powerpoint/Data/`). Look at each target before `rm`; a same-named file that predates the session is not mine. Check the deck folder for extra copies or live Office lock files; do not delete live lock files or files not created by this session.
- Close only auxiliary presentations opened by this session, if any. By default leave the successfully edited original open and in front on the changed slide as specified in the safe-install procedure; do not close it during cleanup. Never close, move or save unrelated user windows.
- While work continues keep only the minimum needed (build script, source figures) and say so; delete those at the end.
