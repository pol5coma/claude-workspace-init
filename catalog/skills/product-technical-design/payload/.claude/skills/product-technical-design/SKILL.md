---
name: product-technical-design
description: Define product stack, architecture and technical constraints from existing implementation or an interview. Optional preparation before SDD feature work.
---

# Product technical design

Produce a durable technical reference that fresh feature sessions can use. Accept a product idea,
brief, or explicit source files/folders. This skill is optional and can run without SDD installed.
It prepares documentation; it does not install dependencies or implement the proposed architecture.

## Establish the current design

Read project instructions and existing architecture documents/ADRs first. If SDD is installed,
read `.workflow/PROTOCOL.md` and `spado sdd status`. Prefer running before a feature starts.
During an active feature, identify affected contracts and the required reopening before changing
approved decisions; do not edit state or silently invalidate approved work.

With explicit paths, inspect those sources. Otherwise discover relevant sources in the current
project, excluding dependencies, vendor and generated output. Inspect manifests and lockfiles,
entrypoints, module boundaries, routes/API schemas, persistence/migrations, tests, deployment and CI
configuration as relevant. Cite concrete paths and the revision inspected. Do not expose secrets.
Report what is implemented, what documentation claims, and where they disagree. A dependency in a
manifest is not proof it is used; a local configuration is not proof of production deployment.

If little or no implementation exists, interview the Human one question per turn about the product,
platforms, integrations, team constraints, hosting, cost limits and quality needs. Do not require a
backlog first. Distinguish unknowns from agreed requirements. Propose stack and architecture options
with trade-offs fitted to those needs; do not prescribe a stack by default. Verify version-sensitive
recommendations against official sources when needed; otherwise mark them as unverified proposals.

## Produce and agree the reference

Use `docs/architecture.md` by default. If an authoritative equivalent already exists, update it
instead and link its path from `AGENTS.md`. Preserve useful content and existing decisions; if
multiple documents conflict, establish the authoritative source with the Human before consolidating.
Keep observed implementation separate from the proposed target and any migration needed.

Cover the relevant parts of:

- Product context, scope, sources/revisions and document status (`draft` or `approved`).
- Stack and versions, with evidence or rationale for each choice.
- Components, responsibilities, data flows, persistence and interface contracts.
- Technical constraints and business constraints that affect technology, with their source.
- Quality requirements and verification approach: performance, security, accessibility, reliability
  and deployment/operations where applicable. Unknown numeric targets remain open questions.
- Alternatives, trade-offs, decisions, risks and unresolved questions.
- Repository boundaries and versioned shared contracts if the product spans repositories.

For a backend and frontend in separate Git repositories, ask for their existing paths and the
coordinator location (one of those repositories or a separate Git repository). No common parent
directory or repository move is needed. The coordinator holds shared documents and SDD state.
After the Human chooses the paths, if SDD is installed register them with
`spado sdd repositories --root COORDINATOR --backend BACKEND_PATH --frontend FRONTEND_PATH`.
Use `spado sdd repositories --root COORDINATOR` to inspect the result. Without SDD, document the
proposed registration for later. Paths live locally in `.workflow/repositories.json`; use stable
IDs `backend`, `frontend`, `coordinator` in versioned plans. All roots need an initial Git commit;
all must be clean before starting a feature. Configuration cannot change during an active feature.
Document the shared API contract, how each layer consumes it, and the integration test harness
that starts both services, checks readiness, runs E2E and cleans up its own processes on failure.

Present the proposal and resolve blocking questions. Record `approved` and the Human's response
only after they approve the concrete version. Add a concise reference under `## Product design
references` in `AGENTS.md`, preserving existing instructions; link any existing visual reference too.
If `CLAUDE.md` already carries its own context index, keep that reference consistent.

Return the paths, agreed decisions, remaining questions and implications for feature planning.
Do not invoke the next skill or start a feature automatically. These are documentation decisions,
not new SDD state-machine phases or calls to `spado sdd approve`. Commit preparation documents with
Human authorization before starting SDD. Changes to registered product sources require roadmap
resubmission and approval. Registration enables sequential backend/frontend/E2E coordination;
it does not authorize moving repositories, pushing, merging or deploying.
