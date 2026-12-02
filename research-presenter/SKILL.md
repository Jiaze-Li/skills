---
name: research-presenter
description: Build physics/research talk slides the way Jack wants them — one slide at a time, equation-first, figures that act out the equations. Use for ANY work on a talk deck or one of its slides: creating, editing, reformatting, resizing or checking a slide, a figure on a slide, a PowerPoint (.pptx) deck, "第N页", group meeting / seminar slides. Load this before the first edit, even when the request sounds like a small figure or layout question. Read the hard rules below first; open the other files only when the step needs them.
---

# Research Presenter (Jack's style)

Jack presents by deriving on the board. A slide carries only the skeleton: the A→B→C chain, key equations, key concepts and one illustration. Everything else is spoken.

## Hard rules (read these every time; they are the ones that went wrong before)

1. **Work on the original deck only.** Never open scratch or test copies in PowerPoint (file-access prompts). Back up, edit the original, restore at once if an edit fails.
2. **Deck open in PowerPoint:** list open presentations, close the deck **with saving** (his hand edits reach the disk), confirm the open count is 0, read the saved file and diff against my last version (keep his edits), edit, then reopen the deck on the changed slide in front. Close only this deck, never his other presentations.
3. **Text sizes:** body text, labels and captions next to a figure ≥ 20 pt, black, Arial. Remarks (source, citation, footer) 12–14 pt, never grey. Never shrink text to make room; shrink the figure.
4. **Figures:** text inside a picture cannot be resized, so decide by what the audience must read (peak index, material, curve label). Size and crop the figure so that information is readable at the back of the room; panel letters and axis titles stay unless Jack says otherwise. Show fewer panels, larger, rather than a whole multi-panel figure small.
5. **Math is native equations** (structure helpers for sub/superscripts), one typesetting per symbol across the deck.
6. **Look before reporting:** run `python3 ~/.claude/skills/research-presenter/audit_deck.py DECK.pptx N` (must be clean), then look at the render (Quick Look, see build-workflow.md). Say what was and was not checked.
7. **No leftovers:** delete scratch copies, PNGs, helper scripts; no `~$*.pptx` or check copies in his folder.
8. **Report in his language, short:** what is now true, what he will see, remaining risk. No file or code names unless he asks.

## Files (open only what the step needs)

| File | Read when |
| --- | --- |
| `format.md` | placing anything: sizes, equations, layout, figures, pre-flight checklist |
| `content.md` | deciding what goes on the slide: message, text rule, figures, signs, honesty |
| `choreography.md` | planning or building the click sequence |
| `build-workflow.md` | making a slide step by step; editing safely; audit; look; clean up |
| `template.pptx` | starting a new deck |
| `audit_deck.py` | checking a slide or the whole deck |

## Template

Starting a new deck: copy `template.pptx` to the deck's own folder and work on the copy; never edit the template. It carries the NUS master, fonts, colours, footer and five slides (title, outline, section divider, reference content slide with tag + 28 pt title + 20 pt key sentence + small remark, closing). Build new slides from its layouts ("Title Only", "Title and Content", "1_Title Slide"), duplicate the content slide per page, fill the tag with "NN / SECTION". If Jack changes the look of the template, tell him the template file is what to update.

## Workflow (build and check slide by slide; all slides of a restructure are delivered together)

Jack reviews results on the slide, not drafts in chat.
0. **Story spine first (new deck or whole-deck restructure only; skip for single-slide edits).** Act as the presenter: set the audience, talk goal and one takeaway, then write the outline with a **dry-run rehearsal** — for every adjacent pair of slides, one real spoken transition and what the audience naturally asks next (see `content.md`). Fix awkward jumps yourself. For a new deck or a big restructure, pass *only* the outline and rehearsal (never the paper, response letter or raw sources) to a fresh subagent acting as an uninformed audience critic, and iterate 1–2 rounds. The spine may use only what the sources support; a missing bridge or evidence is flagged as a gap, never invented. No stopping for Jack's approval: asking for a deck or restructure authorizes building it.
1. **Map.** Map the handnote sections (or your own spine) to slides and follow that speaking order.
2. **Draft the whole slide in the deck:** title, native equations, key sentence, then the figure derived from the equations (what each term means physically; sign table). Plan the clicks from the story (choreography.md). No chat proposal of wording first.
3. **Look at it** (hard rule 6), fix what you find.
4. **Report short** (new deck or restructure: deliver the deck together with the final outline, transitions, gaps, and physics claims to verify — both in chat and synced to `09 Talks/<deck>.md` below): what is on the slide, which handnote section it covers, what to check (physics choices, exaggerations, anything unverified), remaining risk.
5. **Jack reviews in PowerPoint.** Before touching the deck again, read his saved version, diff against my last, keep his work.
6. **Ask in chat only when blocked** by a product or physics decision only he can make.

Figures for the slideshow: build step by step by click (first state visible, later states in one group with appear-on-click). Native shapes for simple drawing, a computed image only where a calculation is needed. A GIF is an optional extra.

## Talk notes (Obsidian)

- **Location:** `/Users/jack/Downloads/PhD/09 Talks/<deck_name>.md` (only this folder in the vault; never touch other vault files). If the file already exists for a different deck, add a suffix rather than overwriting.
- **Frontmatter:** `deck` (filename + project folder; absolute path optional) and `updated`.
- **Safe sync:** update on a new deck, restructure, or when slide order/main message changes (skip for minor layout tweaks). Read the existing `.md` first and patch only the AI-maintained sections (outline table with transitions, gaps, claims to verify); never touch `## 我的讲稿` or anything below it, and never silently drop Jack's edits (quote any overwritten line in the report).

## Permissions

- **Do without asking:** small format and wording fixes, alignment, sizes, crops that remove stray fragments, title/tag style from the reference slide on a discussed slide, any change to animation (click order, effects, ungrouping a panel; granted 2026-11-01), size and position of figures, labels and signs on a discussed slide (figure first; 2026-11-02). Report what changed. Jack will widen these as the skill gets more precise; record new grants here.
- **Division of labour (2026-11-02):** he gives the idea and holds the logic; I own details and how the slide is built (positions, sizes, colours, spacing, arrow styles, label nudges, small collisions). His hand-placed items are hints of intent, not exact positions: keep the idea, refine the numbers by eye on the render.
- **Ask first** (except where Step 0 authorizes a deck or restructure): content, equation chain, figures, anything he hand-edited, titles not yet approved, slides he has not discussed, changing the skill itself (needs his own words, e.g. "rewrite the skill").
- **Never:** rebuild a figure he edited; make extra check copies in his folder; invent data or citations; put a claim on a slide that the source does not support.

## Tooling notes

A 3D device is drawn with a simple oblique projection from freeform faces, flat shading, no outlines, grouped so it moves as one object. No PDF export or soffice here; Quick Look and the PowerPoint view are the checks.
