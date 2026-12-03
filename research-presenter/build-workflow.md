# Build workflow: implement, validate and deliver

## 0. Build from the design (L2/L3)

Use the chosen slide message, representation and speaking sequence, not a fixed layout recipe. For local edits work within the discussed scope. Reuse the approved frame (tag, title, footer and page number) from the current deck or template. Apply format.md; use native editable equations and shapes where suitable. Place central visual information at a useful readable size, then arrange text, labels and other elements. For relevant animation use the click intent in representation.md and implementation guidance in choreography.md.

## 1. Install safely (L1)
Use `deck_install.py` for every write to an existing deck; `DIR` is a new directory in the scratchpad, one per deck; keep every intermediate file (builds, one-slide copies, renders) inside it.

1. `python3 ~/.claude/skills/research-presenter/deck_install.py begin DECK.pptx --work DIR` saves and closes this deck if it is open (never another one) and backs up the saved state.
2. If `begin` lists parts changed since the last install, inspect those and preserve the user's changes; the saved deck is authoritative. Build the edited file in `DIR` from this backup.
3. Validate and audit the edited file (section 2), then `... deck_install.py install DECK.pptx NEW.pptx --work DIR --slide N`. It refuses if the deck was reopened or changed since `begin`: Jack may be editing, so tell him and start again from `begin`. N is the changed slide (the first one if several, unless he asked for another).

If a OneDrive deck is refused because its account is not registered, show Jack the reported URL and the local folder, and add the pair to the account file named in the message only after he confirms it; never guess it.

Exit code 2 means the file is installed but reopening or navigation is unconfirmed: check and say so. Each `begin` allows one `install`; to roll back, run `begin` again and install the earlier backup. The script keeps one backup (the state before the latest install); do not make further copies of the deck. Delete it only through `finish` (section 5). If the script cannot run, keep the same guarantees by hand or do not write the deck.

**Doing the edit**
- python-pptx does not see shapes inside `mc:AlternateContent` (native equations); use lxml or raw XML and write the zip back with every other part unchanged. A deck opened and saved by python-pptx keeps them.
- New shapes go last in the shape tree (earlier ones hide under later filled boxes).
- Native equations: use `equation_builder.py` to generate `mc:AlternateContent` (`a14:m` Choice + Fallback) with explicit size/colour. Pass plain Greek letters (`ω`); math-alphanumeric Greek (`𝜔`) can render blank in Mac Cambria Math and the builder rejects it. A bare string is math italic: wrap operators, numbers and word labels (OH, eff, BZ) in `op()` (upright math) or `text_run()` (normal prose text `m:nor`).
  - Nodes: `r(t, sty="i")` (`"i"`/`"p"`/`"b"`/`"bi"`), `op(t)`, `vec(t, italic=True)` (`italic=False` for bold upright), `text_run(t)`, `group(*items)`, `sub(base, sub)`, `sup(base, sup)`, `subsup(base, sub, sup)`, `frac(num, den, kind="bar")`, `integral(body, lower=, upper=, lim_loc="subSup")`, `summation(body, lower=, upper=, lim_loc="undOvr")`, `delim(*items, beg="(", end=")", sep=None, grow=True)`, `hat(base)`, `bar(base, pos="top")`, `vec_arrow(base)`; each takes `size_pt=` and 6-hex `color=` (with or without `#`).
  - `append_equation_to_slide_xml(xml, *lines, x=, y=, cx=, cy=, para_align="ctr", omath_align="center", size_pt=24.0, color="000000", font="Cambria Math", name="Equation", shape_id=None, fallback_text=None)` takes each line as a separate positional argument (`line1, line2` or `*lines`, **not** `[line1, line2]`); `para_align` accepts `l`/`ctr`/`r`/`just` and `omath_align` accepts `left`/`center`/`right`/`centerGroup`. `patch_slide_in_pptx(src, dst, slide_number, mutate)` uses 1-based `slide_number` and requires `dst` not to exist.
  - There is no helper for replacing an existing equation or placing one inside a text paragraph.
  ```python
  import sys; sys.path.insert(0, "/Users/jack/.claude/skills/research-presenter")  # or active skill dir
  import equation_builder as eb
  line1 = [eb.subsup("E", "y", eb.group(eb.op("3"), "ω")), eb.op(" ∝ "),
           eb.integral(eb.sub("Ω", eb.group("n", eb.op(","), "c"), color="E97132"), lower=eb.op("BZ"))]
  def mutate(xml):  # must return bytes; the append call returns (bytes, shape_id)
      return eb.append_equation_to_slide_xml(xml, line1, x=800000, y=2200000, cx=8000000, cy=1000000,
                                             size_pt=24, color="000000")[0]  # pass *lines for multi-line
  eb.patch_slide_in_pptx(src, dst, slide_number, mutate)  # dst must not exist
  ```
- Replace text by exact match and assert the match count first.
- Picture: `add_picture` (gets the relationship right), then move into a group if needed. Write computed images to the scratchpad, never into Jack's folder.

**Never let a stale copy overwrite the install.** PowerPoint saves its in-memory document when closed or when Jack saves. Do not click into the deck between `begin` and `install`. If the render lacks my change, first check the file on disk. Reopening the original in the foreground for Jack's review is the default; if he asks otherwise use `--no-reopen`. Never open a scratch copy as a substitute.

**Repair prompt ("PowerPoint found a problem with content")** = invalid XML. Never click Repair; cancel, restore backup, find the cause. Known: `a:pPr algn` takes `l`/`ctr`/`r`/`just`, not `"c"` (looks fine everywhere else); `m:jc` takes `left`/`center`; duplicate shape ids on a slide (an equation's Choice/Fallback pair legitimately shares one). Bisect with variants (frame only, no equations, no timing), restoring the backup between runs. Whitespace-only `m:t`, empty `a:t`, `m:acc` are valid. Run the audit before installing where available; investigate failures. Do not install a structurally suspect file. Formatting-only exceptions or false positives may be documented rather than blocking a safe edit.

After an animation target is deleted in PowerPoint (e.g. he replaces the = sign), its click disappears and the effects merge into the previous click: re-read the click structure and rebuild.

## 2. Audit and visual inspection (L2)
- `python3 ~/.claude/skills/research-presenter/audit_deck.py DECK.pptx N` Review its output and fix real integrity defects or material visual issues on the affected slide; document justified exceptions and false positives. A clean audit is not proof of a valid or effective presentation. It checks: tag/title size and a title-length heuristic; text under 12 pt outside the footer (problem); 12–19 pt (note: fine for a remark, wrong for body); fonts other than Arial / Cambria Math; shapes touching the slide edge; duplicate ids; clicks; missing animation targets; deck-wide notation (same symbol typeset the same, no spelled-out "tau"/"hbar"; bold/italic differences are notes). It does not demand animation on every shape and does not flag a box wider than its panel.
- Blind spots: sizes inherited from the theme are reported as "without explicit size"; text inside pictures is not checked; equation text outside the margin is judged by its box; group children are checked only for size and font.
- For a new deck or restructure, inspect the whole deck; for a local edit use the affected slides and the script's deck-wide notation check. Report relevant unrelated problems rather than silently changing hand-edited slides. Slide numbers follow presentation order. The script assumes template coordinates; on a nonstandard template interpret its results cautiously.
- **Look without taking the desktop:** save a one-slide copy in the scratchpad and run `qlmanage -t -s 1400 -o <dir> copy.pptx` (macOS Quick Look, no window). Use it as a preliminary layout preview only: it can flatten native equations, misplace symbols, omit or differently render shapes, and show EMF that PowerPoint for Mac may drop. When renders disagree, the target PowerPoint version's actual rendering is authoritative; do not change the deck solely to fix a Quick Look artifact. Use actual PowerPoint editing-view screenshots when available without disruptive inspection, including the normal review handoff; otherwise flag suspicious rendering as unverified. Do not repeatedly take over the user's desktop to inspect slides.
- Inspect new/changed equations and relevant consistency with earlier slides; walk the applicable format.md checklist.
- Never report visual inspection without seeing the render or actual slide. If the environment cannot render or play the deck, do what can safely be verified and state the limitation.

## 3. Rehearsal II — after building (L2)

For a new deck or significant restructure, rehearse the talk with the planned spoken explanation against actual static renders in slide order and the animation configuration; do the same locally for a materially changed mechanism or animated slide. At each meaningful beat ask whether what is visible supports what is said: unexplained symbols, premature reveals, unclear evidence, text a better representation could replace, overload, story gaps. Improve important issues. For cosmetic edits, inspect the affected render only. A fresh audience critic is optional for important talks: give it the spoken context and visible state in order, nothing the audience would not have, and treat findings as suggestions. No mandatory subagent, screenshot automation or pass count.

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
