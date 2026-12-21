# Build workflow: implement, validate and deliver

## 0. Build from the design

Use the chosen slide message, representation and speaking sequence, not a fixed layout recipe. For local edits work within the discussed scope. Reuse the approved frame (tag, title, footer and page number) from the current deck or template. Apply format.md; use native editable equations and shapes where suitable. Place central visual information at a useful readable size, then arrange text, labels and other elements. For relevant animation use the click intent in representation.md and implementation guidance in choreography.md.

## 1. Install safely (hard rule)
Use `deck_install.py` for every write to an existing deck; `DIR` is a new directory in the scratchpad, one per deck; keep every intermediate file (builds, one-slide copies, renders) inside it.

1. `python3 ~/.claude/skills/research-presenter/deck_install.py begin DECK.pptx --work DIR` saves and closes this deck if it is open (never another one) and backs up the saved state.
2. If `begin` lists parts changed since the last install, inspect those and preserve the user's changes; the saved deck is authoritative. Build the edited file in `DIR` from this backup.
3. Validate and audit the edited file (section 2), then `... deck_install.py install DECK.pptx NEW.pptx --work DIR --slide N`. `install` automatically runs `audit_deck.py` on changed slides and refuses if any `problem` is found (`--force` overrides justified exceptions). It also refuses if the deck was reopened or changed since `begin`: Jack may be editing, so tell him and start again from `begin`. N is the changed slide (the first one if several, unless he asked for another).

If a OneDrive deck is refused because its account is not registered, show Jack the reported URL and the local folder, and add the pair to the account file named in the message only after he confirms it; never guess it.

Exit code 2 means the file is installed but reopening or navigation is unconfirmed: check and say so. Each `begin` allows one `install`; to roll back, run `begin` again and install the earlier backup. The script keeps one backup (the state before the latest install); do not make further copies of the deck. Delete it only through `finish` (section 5). If the script cannot run, keep the same guarantees by hand or do not write the deck.

**Doing the edit**
- python-pptx does not see shapes inside `mc:AlternateContent` (native equations); use lxml or raw XML and write the zip back with every other part unchanged. A deck opened and saved by python-pptx keeps them.
- New shapes go last in the shape tree (earlier ones hide under later filled boxes).
- Native equations: `equation_builder.py` builds them (`mc:AlternateContent`, `a14:m` Choice + Fallback, explicit size/colour); its API is in `python3 equation_builder.py`. Pitfalls: pass plain Greek (`ω`), not math-alphanumeric (`𝜔`, renders blank in Mac Cambria Math; rejected); a bare string is math italic, so wrap operators, numbers and word labels (OH, eff, BZ) in `op()` (upright) or `text_run()` (prose); several lines are separate positional arguments (`line1, line2`, not `[line1, line2]`); `patch_slide_in_pptx` refuses an existing `dst`. Use `append_mixed_to_slide_xml` (`prose()` + `[nodes]`) when mixing Arial text and inline equations; no helper replaces an existing equation.
  ```python
  import sys; sys.path.insert(0, "/Users/jack/.claude/skills/research-presenter")  # or active skill dir
  import equation_builder as eb, animation_builder as ab
  line = [eb.subsup("E", "y", eb.group(eb.op("3"), "ω")), eb.op(" ∝ "), eb.integral(eb.sub("Ω", "n", color="E97132"), lower=eb.op("BZ"))]
  def mutate(xml):  # bytes in, bytes out
      xml, sid = eb.append_equation_to_slide_xml(xml, line, x=800000, y=2200000, cx=8000000, cy=1000000, size_pt=24)
      return ab.set_timing(xml, ab.Sequence().click(ab.wipe(sid, "down")))  # replace=True rebuilds an existing sequence
  eb.patch_slide_in_pptx(src, dst, slide_number, mutate)  # 1-based slide number
  ```
- Shapes/arrows/labels: `diagram_builder.py` (API: `python3 diagram_builder.py`) enforces `tokens.py` bounds (line width, role sizes, `stack_vertical()`); use it for native drawings instead of hand-written XML.
- Animation: `animation_builder.py` (API: `python3 animation_builder.py`) writes the whole `p:timing` from logical clicks; check the result with its `summarize()` and the audit. choreography.md lists what it does not cover.
- **EMF:** PowerPoint for Mac (16.115.2) draws Windows-made vector EMF (Origin) only partly, while Quick Look and PowerPoint Online show it fully. Do not paste such EMF: render it with `qlmanage -t -s 4000`, crop the white margin, insert the PNG, keep the original untouched. Check every paper figure for this.
- Replace text by exact match and assert the match count first.
- Picture: `add_picture` (gets the relationship right), then move into a group if needed. Write computed images to the scratchpad, never into Jack's folder.

**Never let a stale copy overwrite the install.** PowerPoint saves its in-memory document when closed or when Jack saves. Do not click into the deck between `begin` and `install`. If the render lacks my change, first check the file on disk. Reopening the original in the foreground for Jack's review is the default; if he asks otherwise use `--no-reopen`. Never open a scratch copy as a substitute.

**Repair prompt ("PowerPoint found a problem with content")** = invalid XML. Never click Repair; cancel, restore backup, find the cause. Known: `a:pPr algn` takes `l`/`ctr`/`r`/`just`, not `"c"` (looks fine everywhere else); `m:jc` takes `left`/`center`; duplicate shape ids on a slide (an equation's Choice/Fallback pair legitimately shares one). Bisect with variants (frame only, no equations, no timing), restoring the backup between runs. Whitespace-only `m:t`, empty `a:t`, `m:acc` are valid. Run the audit before installing where available; investigate failures. Do not install a structurally suspect file. Formatting-only exceptions or false positives may be documented rather than blocking a safe edit.

After an animation target is deleted in PowerPoint (e.g. he replaces the = sign), its click disappears and the effects merge into the previous click: re-read the click structure and rebuild.

## 2. Audit and visual inspection
- `python3 ~/.claude/skills/research-presenter/audit_deck.py DECK.pptx N` (also run automatically by `deck_install.py install` on changed slides). Review its output and fix real defects; document justified exceptions and false positives. Its docstring lists the checks. A clean audit is not proof of a valid or effective presentation.
- Blind spots: curve/axis line widths inside raster images, semantic alignment of callouts/arrows to features, and series judged by image extents rather than visible edges.
- For a new deck or restructure, inspect the whole deck; for a local edit use the affected slides and the script's deck-wide notation check. Report relevant unrelated problems rather than silently changing hand-edited slides. Slide numbers follow presentation order. The script assumes template coordinates; on a nonstandard template interpret its results cautiously.
- **Look without taking the desktop:** save a one-slide copy in the scratchpad and run `qlmanage -t -s 1400 -o <dir> copy.pptx` (macOS Quick Look, no window). Use it as a preliminary layout preview only: it can flatten native equations, misplace symbols, omit or differently render shapes, and show EMF that PowerPoint for Mac may drop. When renders disagree, the target PowerPoint version's actual rendering is authoritative; do not change the deck solely to fix a Quick Look artifact. Use actual PowerPoint editing-view screenshots when available without disruptive inspection, including the normal review handoff; otherwise flag suspicious rendering as unverified. Do not repeatedly take over the user's desktop to inspect slides.
- Inspect new/changed equations and relevant consistency with earlier slides; walk the applicable format.md checklist.
- At presentation size, trace callouts to the exact data points or features they explain. Check both ends and direction of arrows. For edits, compare before and after renders side by side for unintended shifts, cropping or changes in layering. Check stacking order in the file when overlapping objects are ambiguous.
- Never report visual inspection without seeing the render or actual slide. If the environment cannot render or play the deck, do what can safely be verified and state the limitation.

## 3. Rehearsal II — after building

Rehearse a new or restructured talk in order against actual static renders, planned speech and configured animation. Rehearse locally for a changed mechanism or animation. Follow where the visuals draw attention at each beat. If familiar background dominates while the evidence that answers the central question goes by unnoticed, adjust emphasis or pacing. Resolve unclear symbols, premature reveals, weak visual explanations, overload and gaps. For cosmetic edits, inspect only the affected render. An optional audience critic sees only the audience's context and visible states in order. Treat feedback as suggestions. No mandatory subagent, screenshot automation or pass count.

**Playback: non-disruptive by default.** Check animation targets, click grouping, sequence and timing from the file, and label intermediate states as inferred. For accessible or program-generated videos inspect representative frames and the source without occupying the desktop. Do not launch or operate PowerPoint slideshow mode, send presentation-control keys or run repeated foreground screenshot tests unless Jack explicitly requests it; the one-time reopen in editing view neither permits nor verifies playback. Configured timing does not prove it; report animation playback as unverified without real observation. Jack confirms it.

State the actual coverage, never a self-awarded quality score:
- *Structural:* file/outline, shapes and animation metadata only; not visual or playback verification.
- *Static visual:* actual renders or screenshots against the spoken story; says nothing about initial or intermediate animation states.
- *Playback (optional):* real click-state screenshots or recordings, supplied or non-disruptively obtained. Say which slides/clicks were observed; end-of-click stills do not show within-click order or motion, and sampled video frames do not show playback in PowerPoint.

Disclose outstanding checks and significant click sequences for Jack to confirm; missing playback alone does not block a safe, useful draft.

## 4. Report and stop

Briefly report what changed, what Jack will see, click changes, material scientific choices/gaps, deviations, and what was or was not verified. Keep the outline synced (SKILL.md). After a stale copy or failed edit, say what was restored and what is still at risk. A passing audit proves neither the science nor the rehearsal. Stop after major issues; optional polish is Jack's.

## 5. Clean up before delivery
- Goal: of the deck, only the deck itself remains. After validation and before the report, run `... deck_install.py finish DECK.pptx --work DIR`. It deletes `DIR` including the backup. If validation failed or is still unconfirmed, keep `DIR`, say so, and run `finish` once it is settled.
- Also delete what this session created outside `DIR` and the deliverable: scratch copies, exported PNGs and screenshots, unpacked archives, helper scripts, extracted figures, copies in PowerPoint's sandbox (`~/Library/Containers/com.microsoft.Powerpoint/Data/`). Look at each target before `rm`: a file that predates the session is not mine. Check the deck folder for extra copies; never delete live Office lock files.
- Close only auxiliary presentations this session opened. If Jack asked to review a trial copy in PowerPoint, close and delete it as soon as he has answered, before starting other work. By default leave the edited original open and in front on the changed slide (section 1); never close, move or save unrelated windows.
