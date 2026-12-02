# Native PowerPoint equation builder — implementation plan

> Draft handoff only. Remove this file before marking the PR Ready; retain the implementation contract and acceptance evidence in the PR description. This is not an additional runtime Skill reference.

## Objective

Reduce the reasoning and XML construction burden on agents making research slides by extracting reusable, tested native OMML construction functions. Preserve the existing scientific, visual, permission and safe-write standards. The agent decides mathematical meaning, notation, layout and emphasis; code performs deterministic construction.

## Scope

- Inspect the existing `research-presenter` references, audit checks and proven local equation-generation examples before choosing the API. Reuse known-good PowerPoint XML structures rather than inventing a second representation.
- Add a small importable Python module (suggested: `research-presenter/equation_builder.py`) with composable constructors for runs, grouped expressions, subscript, superscript, combined scripts, fractions, integrals, sums, delimiters, hats, bars and vector/bold/italic notation. Support explicit size and color, consistent propagation into nested structures, and intentional term-level color overrides where the scientific meaning calls for them. Function names and implementation details are delegated to the implementer.
- Support the verified PowerPoint native, editable equation container (including the required namespaces, paragraph structure, and Choice/Fallback packaging). Integrate into a generated equation or label without corrupting unrelated shapes, relationships, or animation targets. Keep file mutation and installation separate; use the existing safe-write workflow for edits. Do not overwrite hand-edited equations.
- Provide a concise usage example and API contract; prefer existing dependencies or the standard library. Handle unsupported structures explicitly rather than silently flattening mathematical meaning into baseline Unicode or images.
- Review `format.md` and `build-workflow.md`: replace manual XML recipes and duplicate implementation instructions now reliably handled by the builder with short tool calls or API references. Keep scientific notation consistency, visual intent, user-authority constraints, and failure recovery. Add only a minimal entry in `SKILL.md` if necessary.
- No full LaTeX parser, symbolic algebra engine, general slide-generation framework, animation builder, automatic equation migration, new agent workflow, or unrelated audit/font/template changes.

## Acceptance

- Offline regression tests verify OMML structure, namespace validity, nested expressions (including scripts in fractions and integrals), explicit styles, vector/Greek handling, fallback packaging, and unique shape identity as applicable. Include representative research notation such as E_y^{3ω}, Ω_{n,c}, partial derivatives, an integral, a sum, and a fraction.
- Validate a temporary template copy in actual PowerPoint on the target Mac: native equations display correctly without a repair prompt; scripts, symbols, brackets, operator limits, sizes and colors are correct; equations are genuinely editable, not image or plain-text substitutes. Save/reopen and verify they persist. Confirm unrelated shapes and existing animation targets are preserved for an applicable edit. Do not modify a formal research deck or the source template. Use the safe-write procedure where appropriate.
- Run the existing deck audit and regression tests; distinguish genuine issues from known template/audit limitations. Do not weaken checks merely to pass tests.
- Record before/after Markdown size (at least `format.md` and `build-workflow.md`), which manual operations were eliminated, the API usage, tests actually run and any remaining limitations. Aim for less loaded technical instruction, not a forced percentage reduction or deleted scientific knowledge.
- Keep Draft until implementation, documentation simplification and verification evidence are complete. If actual PowerPoint validation is unavailable, disclose that gap and do not claim the real-environment test passed.

## Boundary

This follows merged PR #16. Animation construction is a separate later PR; it may consume the equation builder but must not be implemented here.
