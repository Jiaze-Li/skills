---
name: research-presenter
description: Design, build, edit and check physics/research talk slides in Jack's style. Use for a new talk, a PowerPoint (.pptx) deck, a slide ("第N页"), figures, equations, animation, layout or review. Read this entry first; load the relevant references only as needed.
---

# Research Presenter

## Goal

Deliver a scientifically credible, coherent, visually effective, editable research presentation that Jack can readily take over and refine. Aim for a strong 80% foundation, not a numerical quality score or a perfect final performance. Jack often derives on the board: slides carry the essential reasoning, evidence and visual intuition; spoken explanation supplies the rest.

The agent owns research, representation, implementation and ordinary design decisions. Jack owns scientific intent, approved claims and final priorities. Preserve his work. Do not confuse a preference with a scientific requirement.

## Rule classes

- **L1 — Hard constraints:** do not fabricate or misrepresent claims, data, sources or checks; do not silently change approved physics or lose user work. Stop the unsafe operation or withhold unsupported claims. Disclose uncertainty and material verification gaps.
- **L2 — Required process:** accomplish the purpose of relevant design and validation steps below. Scale effort to the task; no approval gates, mandatory agent loops or quotas. If a capability is missing, use the best available evidence and disclose the limitation.
- **L3 — Default standards:** follow the current deck/template, editable equations and visual standards in format.md. Reasoned exceptions are allowed; report material deviations, not every cosmetic choice. Scientific correctness remains L1.
- **L4 — Design preferences:** favor intuitive visual communication, meaningful evidence, physical reasoning and concise text. Choose the representation and aesthetic details independently; do not maximize image or animation counts.

## Workflow (L2)

For a new deck or major restructure, use these steps, revisiting earlier decisions if discoveries warrant it. For a local edit, use only the affected steps; simple formatting changes need no research or rehearsal of the whole talk.

1. **Research and content:** understand the audience, goal, handnotes and relevant evidence; establish the scientific story and slide-level messages (content.md).
2. **Rehearsal I:** simulate the spoken transitions and audience questions before building; fix missing bridges. A fresh audience critic is optional for a difficult or important talk.
3. **Representation:** actively explore how to convey each significant idea; search relevant scientific resources when they may improve understanding or evidence, consider original computation/drawing, select the strongest approach, and record the essential design intent (representation.md). No prescribed medium or fixed search quota.
4. **Build:** use the template/current deck and relevant technical references. Build and check slide by slide; deliver the whole requested restructure together. Do not require Jack to approve intermediate design drafts.
5. **Rehearsal II:** combine the intended spoken explanation with actual static renders and, for animated slides, inspect the animation structure and intended click states. Detect major gaps between story and presentation; improve them. Prefer non-disruptive checks; do not enter or operate live PowerPoint slideshow mode for validation unless Jack explicitly requests it. Record observed versus inferred states and any playback left for Jack (build-workflow.md).
6. **Deliver:** check scientific claims, basic usability, editable content and file integrity. Stop when the deck is a usable foundation; leave optional polishing and unresolved scientific choices to Jack. Report remaining risks and unverified items briefly, in his language.

Maintain one evolving slide-by-slide design outline for new decks/major restructures, not separate research, design and review reports. It captures the story, significant representation choices and sources, transitions and meaningful click order, and material verification gaps. For small edits, a short working note is sufficient.

## References (L2: load by task)

Before creating or changing any actual slide, including a small figure or layout edit, read `format.md`. Before writing a deck file, also read `build-workflow.md` and follow its safe-edit procedure. For content or representation decisions read the corresponding reference; for creating or changing animation read both `representation.md` and `choreography.md`. Do not treat reading this entry alone as sufficient for those operations. Read other references only when relevant; no need to load them for unrelated tasks.

| File | Purpose |
| --- | --- |
| `content.md` | Scientific reasoning, evidence, story and Rehearsal I |
| `representation.md` | Exploration, resource search, visual design and click intent |
| `format.md` | Default visual/typographic standards |
| `build-workflow.md` | Safe editing, implementation, audit, Rehearsal II and delivery |
| `choreography.md` | Default animation style and technical implementation reference |
| `template.pptx` | Starting a new deck |
| `audit_deck.py` | Read-only objective checks, with known limitations |
| `deck_install.py` | Safe close, backup, install and reopen for deck writes |
| `equation_builder.py` | Composable native PowerPoint (OMML) equation constructors and packaging (uses `lxml`) |

## Template (L3)

Copy template.pptx into the project folder; never edit the template. It carries the NUS master, fonts, colours, footer and five reference slides (title, outline, section divider, content, closing). Reuse its layouts ("Title Only", "Title and Content", "1_Title Slide") or duplicate the content slide and update the "NN / SECTION" tag. For existing decks use their signed-off reference slide. If Jack changes the common style, tell him the template is the place to update.

## Permissions and preservation (L1)

- An existing deck is the authoritative artifact. Read its saved current state, preserve Jack's edits and retain a recoverable backup before editing. Do not open scratch/test copies in PowerPoint. Do not close unrelated presentations. Follow build-workflow.md for the safe sequence.
- Do without asking: meaning-preserving wording and formatting, layout, crops that remove stray fragments, placement, sizing, styling and meaning-preserving labels, animation/click design and ordinary representation choices within the discussed scope. Jack's hand placement conveys intent, not necessarily exact coordinates; preserve that intent and his substantive contributions.
- **Ask first** unless Jack has explicitly authorized the particular change: changing approved scientific content, equation chains, conclusions or the substance of an approved title; deleting or substantively replacing any user-authored or hand-edited content (including text, equations, figures and data); rebuilding a figure Jack personally edited; modifying slides outside the requested scope. Finding a better scientific argument or figure is a reason to propose the change, not authorization to overwrite his work. Meaning-preserving placement/style refinements on the discussed slide remain delegated. So is showing fewer panels of a figure larger when the complete figure moves to a backup slide (adding that slide included); dropping it from the deck, or rebuilding a figure Jack personally edited, still needs asking. Panel selection and relocation are delegated only when they preserve the approved scientific claim, evidential balance and material qualifications.
- A new deck or major restructure authorizes independent content and representation design within that request, not silent reversal of explicitly confirmed physics or destruction of user work. Flag unresolved scientific choices. Otherwise proceed without an intermediate approval gate.
- Never change the skill itself without Jack's authorization. Do not create check copies or session debris in his project directory. Clean up only files created by this session, never someone else's files or live Office lock files.

## Talk notes (Obsidian)

For a new deck, restructure, or changed slide order/main message, sync the single design outline to `/Users/jack/Downloads/PhD/09 Talks/<deck_name>.md`; do not access other vault files for this operation. If that name belongs to another deck, use a suffix. Frontmatter: deck (filename + project folder; absolute path optional), updated. Read existing notes first and patch only AI-maintained sections (outline, transitions, representation/source notes, gaps, claims to verify); never touch `## 我的讲稿` or anything below it, or silently drop Jack's edits (report any overwritten user line). Skip sync for minor layout changes. If the vault is inaccessible, deliver the outline with the deck or in chat and disclose that it was not synced.

## Maintenance

Add a rule only when a recurring or consequential failure exposes a generalizable gap. Prefer reusable tools for deterministic operations, principles and examples for design judgment. Do not codify every one-off mistake or turn this skill into a workflow engine.
