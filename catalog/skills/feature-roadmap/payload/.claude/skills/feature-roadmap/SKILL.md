---
name: feature-roadmap
description: Plan the technical milestones of one approved SDD feature and commission an independent senior audit.
---

# Feature roadmap

Require an approved spec. Begin `roadmap`, then delegate a new author to read FEATURE.md,
architecture findings and the affected code. Write `docs/features/SLUG/ROADMAP.md` with consecutive
milestone IDs starting at 1, dependencies, expected changes and observable acceptance criteria.
Carry forward the spec's product design reference paths/revisions and identify the existing
components, tokens and architecture patterns each relevant milestone should reuse.
Read `spado sdd context` for registered repositories and tdd_policy. For incremental runs reserve
one final `stage: e2e` milestone covering all feature criteria, after the implementation milestones,
including in a single repository (`repository: coordinator`). Single-repo implementation milestones
use `stage: fullstack` with unit/integration/acceptance checks. Plan all criterion/check assignments
now, but executable tests and internal details are authored just-in-time during each milestone's Red.
In multi-repo mode explicitly set each
milestone's `repository` and `stage`: all `backend` milestones targeting `backend` first, then
`frontend` milestones targeting `frontend`, then `e2e` milestones targeting the integration harness
repository. Specify the API contract before either implementation. Each layer has unit, integration
and acceptance checks; final E2E milestones cover every feature criterion against both real services.
The same criterion may span backend, frontend and E2E milestones. Record dependencies, relevant
paths and the commands/harness needed to start, await readiness and stop services. Do not assume
E2E must already pass during backend/frontend work. Legacy single-repo runs retain fullstack
milestones with all four check kinds; do not reinterpret already approved plans.
Return the milestone list with criterion IDs matching the spec exactly. Do not implement code.
Commission a different fresh senior reviewer (role `plan`) to assess coverage, ordering, feasibility,
regressions and testability. Revisit architecture only for new decisions. Resolve blockers without
changing the approved spec; if scope changes, request reopening spec.
Combine the author's Report with the independent Review and submit. Present the roadmap and audit,
then wait for Human approval. The product roadmap is not this feature's technical ROADMAP.md.

## SDD execution contract

This is an explicit entrypoint. Read `.workflow/PROTOCOL.md` and `spado sdd status` before acting.
Keep the Human conversation in the main thread. Use a new worker without inherited conversation
history for each execution assignment; send approved artifacts and the bounded task. If the host
cannot exclude history, stop and explain how to use a new conversation. Do not silently reuse context.
The main thread registers transitions; workers do not approve, advance, commit or delegate.
Return control after this phase. Never invoke the next skill automatically in manual mode.
Record Human approvals only after an explicit response to the concrete version presented.
If the Human explicitly delegates supervised execution, use `spado sdd start SLUG --mode supervised`
(or the already selected supervised run) and `spado sdd run --host claude|codex`; the controller
stops before final feature acceptance. Do not change an existing run's mode implicitly.
Do not push, merge or deploy as part of SDD.
