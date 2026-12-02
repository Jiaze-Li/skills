# Build workflow: implement, validate and deliver

## 0. Build from the design (L2/L3)

Use the chosen slide message, representation and speaking sequence, not a fixed layout recipe. For local edits work within the discussed scope. Reuse the approved frame (tag, title, footer and page number) from the current deck or template. Apply format.md; use native editable equations and shapes where suitable. Place central visual information at a useful readable size, then arrange text, labels and other elements. For relevant animation use the click intent in representation.md and implementation guidance in choreography.md.

## 1. Install safely (L1)
Use `deck_install.py` for every write to an existing deck; `DIR` is in the scratchpad.

1. `python3 ~/.claude/skills/research-presenter/deck_install.py begin DECK.pptx --work DIR` saves and closes this deck if it is open (never another one) and backs up the saved state.
2. Compare that backup with my last version. Preserve any user changes; if there is no previous baseline, the saved deck is authoritative. Build the edited file in `DIR` from this backup.
3. Validate and audit the edited file (section 2), then `... deck_install.py install DECK.pptx NEW.pptx --work DIR --slide N`. It refuses if the deck was reopened or changed since `begin`: Jack may be editing, so tell him and start again from `begin`. N is the changed slide (the first one if several, unless he asked for another).

If a OneDrive deck is refused because its account is not registered, show Jack the reported URL and the local folder, and add the pair to the account file named in the message only after he confirms it; never guess it.

Exit code 2 means the file is installed but reopening or navigation is unconfirmed: check and say so. Each `begin` allows one `install`; to roll back, run `begin` again and install the earlier backup. Keep backups until validation succeeds; never delete the only recovery copy. If the script cannot run, keep the same guarantees by hand or do not write the deck.

**Doing the edit**
- python-pptx does not see shapes inside `mc:AlternateContent` (native equations); use lxml or raw XML and write the zip back with every other part unchanged. A deck opened and saved by python-pptx keeps them.
- New shapes go last in the shape tree (earlier ones hide under later filled boxes).
- For an editable 3D device illustration, use a simple oblique projection of the device and substrate as freeform faces, flat shading, no outlines, and group the faces so the object moves as one. Use this technique when a 3D representation is appropriate; it is not a required representation.
- Native equations: use `equation_builder.py` to generate `mc:AlternateContent` (`a14:m` Choice + Fallback) with explicit size/colour propagation. Pass plain Greek letters (e.g. `ω`, not `𝜔` which renders blank in Mac Cambria Math), and match how earlier slides typeset the same quantity.
  ```python
  import equation_builder as eb
  expr = [
      eb.subsup("E", "y", eb.group(eb.op("3"), "ω")),
      eb.op(" ∝ "),
      eb.integral(eb.group(eb.frac(eb.op("∂"), eb.group(eb.op("∂"), eb.sub("k", "x"))),
                  eb.sub("f", eb.op("0")), eb.op(" "), eb.sub("Ω", eb.group("n", eb.op(","), "c"), color="E97132")), lower="BZ"),
  ]  # also: sup, summation, delim, hat, bar, vec_arrow, vec("j"), text_run("...")
  new_xml, sid = eb.append_equation_to_slide_xml(slide_xml, expr, x=800000, y=2200000, cx=8000000, cy=1000000, size_pt=24, color="000000")
  # or eb.patch_slide_in_pptx(src, dst, slide_number, mutator)
  ```
- Replace text by exact match and assert the match count first.
- Picture: `add_picture` (gets the relationship right), then move into a group if needed. Write computed images to the scratchpad, never into Jack's folder.
- EMF figures: render with Quick Look (`qlmanage -t -s 4000`), crop, insert the PNG (format.md).
- Animated figures: mp4 (H.264, yuv420p) via `add_movie` with a poster frame, not GIF; text inside the video ≥ 14 pt at slide size. Details in choreography.md.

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

For a new deck or significant restructure, rehearse the presentation with the planned spoken explanation using actual static visual output in slide order and the animation configuration. On a materially changed mechanism or animated slide, do the same locally. For each meaningful beat, evaluate whether the observed or inferred information supports the spoken idea; look for unexplained symbols, premature reveals, unclear evidence, excess text that a better representation could replace, visual overload and major story gaps. Improve important issues and stop at a usable, editable foundation. For cosmetic edits, inspect the affected render instead of rehearsing the whole talk.

**Default: non-disruptive verification.** Check static rendering and, for animated slides, animation targets, click grouping, sequence and timing configuration from the file. Infer intermediate states only as needed for rehearsal and label them as inferred. For program-generated or accessible embedded videos, inspect representative frames and the model/source when practical, without occupying the desktop. Do not launch or operate live PowerPoint slideshow mode, send presentation-control keys or conduct repeated foreground screenshot tests unless Jack explicitly requests that test. Actual slideshow behavior is left for his final confirmation by default. The ordinary one-time reopen/navigation in editing view for review remains unchanged; it is not permission to take over the screen for playback.

Record the actual coverage, not a self-awarded quality score:

- Structural only: read the file/outline, shapes and animation metadata; this is not visual or playback verification.
- Static visual: inspect actual rendered slides/screenshots with the spoken story; static renders do not establish the initial or intermediate animation state.
- Playback/real states (optional, not a default requirement): inspect supplied or non-disruptively obtained real click-state screenshots/recordings when available; actively operate live PowerPoint playback only on explicit request. State which slides/clicks were actually observed and distinguish them from inferred states. End-of-click screenshots cannot establish within-click order or continuous motion; sampled video frames do not establish actual playback in PowerPoint.

A fresh audience critic is optional for important talks; if used, give it the spoken context and visible state in order, without future answers or source material that the audience would not have. Treat findings as suggestions, not a proof of audience comprehension. No mandatory subagent, screenshot automation, exhaustive review loop or fixed pass count.

If rendering or playback is unavailable or intentionally deferred, disclose the actual coverage and outstanding checks; never imply that structural inspection is equivalent to seeing the presentation, or that configured timing proves playback behavior. Do not block an otherwise safe and useful draft solely because live playback was not tested. Report animation playback as unverified unless supported by real observations; identify significant click sequences for Jack to confirm.

## 4. Report and stop

Briefly report what changed, what Jack will see, meaningful click changes, material scientific choices/gaps, deviations, and what was or was not verified. Keep the common outline synced as described in SKILL.md. If a stale copy or failed edit occurred, say what was restored and what is still at risk. Do not claim the deck is scientifically proven or fully rehearsed merely because the audit passes. Stop after addressing major issues; optional polish belongs to Jack.

## 5. Clean up before delivery
- List and delete what this session created outside the deliverable: scratch copies, exported PNGs and screenshots, unpacked archives, helper scripts, extracted figures, copies in PowerPoint's sandbox (`~/Library/Containers/com.microsoft.Powerpoint/Data/`). Look at each target before `rm`; a same-named file that predates the session is not mine. Check the deck folder for extra copies or live Office lock files; do not delete live lock files or files not created by this session.
- Close only auxiliary presentations opened by this session, if any. By default leave the successfully edited original open and in front on the changed slide as specified in the safe-install procedure; do not close it during cleanup. Never close, move or save unrelated user windows.
- While work continues keep only the minimum needed (build script, source figures) and say so; delete those at the end.
