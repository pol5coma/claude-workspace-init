---
name: product-visual-design
description: Define product visual direction and a reusable design system from existing UI, CSS, themes, components or an interview. Optional preparation before SDD feature work.
---

# Product visual design

Produce a durable visual reference that fresh frontend sessions can use. Accept a product idea,
brief, references or explicit source files/folders. This skill is optional and can run without SDD
installed. Its default deliverable is documentation; UI implementation is a separate assignment.

## Discover the visual language

Read project instructions, brand/design documents and relevant architecture references first.
If SDD is installed, read `.workflow/PROTOCOL.md` and `spado sdd status`. Prefer running before a
feature starts. During an active feature, identify affected contracts and required reopening before
changing approved decisions; do not edit state or silently invalidate approved work.

With explicit paths, inspect those sources. Otherwise discover relevant sources in the current
project, excluding dependencies, vendor and generated output. Inspect CSS/SCSS, tokens, utility
configuration, CSS-in-JS themes, component libraries, templates, Storybook, assets and fonts as
applicable. For native apps inspect platform themes, resource files and UI components instead.
Cite concrete paths, component names, token values and the revision inspected. Do not assume a
particular framework or that the presence of a stylesheet proves it is used.

Look for reference images in `docs/design/reference-img/` relative to the project root when no
explicit reference path is supplied. Accept other user-supplied locations too; no fixed directory
name is required. Discover images in its subfolders and read accompanying notes/captions. Open
relevant images with the host's available image-viewing tools rather than inferring their appearance
from filenames. If images cannot be viewed, report that limitation and leave visual conclusions
unverified. Preserve the source images.

In the design document, maintain a reference-image index with repository-relative paths, the screen
or component each image illustrates, what to adopt (for example layout, typography or color), and
what is merely inspiration or should be excluded. Ask about ambiguous or conflicting references;
an inspirational screenshot is not automatically an exact-match acceptance baseline. Link the
approved relevant images so fresh implementation and review workers can open the originals.

When screenshots or a runnable preview are available, inspect representative screens and states
with available visual tools. Distinguish rendered observations from code-derived inferences; if no
preview is available, say that the appearance has not been visually verified. Record inconsistencies
and legacy patterns rather than declaring every existing style to be the intended system.

For a new product, interview the Human one question per turn about audience, key journeys,
platforms, brand/personality, references, accessibility and visual preferences. Do not require a
backlog first. Propose a coherent direction grounded in these answers. Separate supplied references,
observations and proposed choices. If the product has no UI, confirm applicability instead of
inventing screens. Creating images, installing UI packages or changing styles is not implicit in
this documentation task.

## Produce and agree the reference

Use `docs/design-system.md` by default. If an authoritative equivalent already exists, update it
instead and link its path from `AGENTS.md`. Preserve useful content; resolve conflicting authorities
with the Human. Keep current implementation, approved target and proposed changes distinguishable.

Document the relevant parts of:

- Product/audience, visual direction, sources/revisions and status (`draft` or `approved`).
- Colors and semantic roles; typography; spacing, sizing, radii, borders, elevation and icons.
- Layout, responsive/adaptive behavior, themes and motion where applicable.
- Reusable components with exact source/package references, variants and usage rules.
- Interaction states: loading, empty, error, success, disabled, focus and selection as applicable.
- Accessibility requirements and how to verify them; screenshots alone do not prove accessibility.
- Representative screen/reference links and verification plans for visual regressions and E2E.
- Open questions, inconsistencies, proposed migrations and criteria for adopting new patterns.

For existing systems preserve actual token names and values. For new systems make proposed tokens
and component rules concrete enough to implement consistently, without pretending they already
exist. Reference versioned shared component/token packages when multiple repositories use them.

Present the proposal and resolve blocking questions. Record `approved` and the Human's response
only after approval of the concrete version. Add a concise reference under `## Product design
references` in `AGENTS.md`, preserving existing instructions; link the technical reference if present.
If `CLAUDE.md` already carries its own context index, keep that reference consistent.

Return paths, agreed visual rules, unresolved questions and validation limitations. Do not invoke
the next skill automatically. These are documentation decisions, not new SDD phases or calls to
`spado sdd approve`. Commit preparation documents with Human authorization before starting SDD.
Changes to registered product sources require roadmap resubmission and approval. For registered
multi-repo work inspect the frontend root from `spado sdd context` as well as coordinator references.
Shared references do not guarantee visual consistency without verification.
