---
name: feature-tdd-build
description: Implement exactly one SDD technical milestone without modifying approved tests, and verify acceptance and E2E behavior.
---

# Feature TDD build

Take a milestone number (for example `/feature-tdd-build 2`). Verify it is the next allowed milestone.
Run `spado sdd begin build --milestone N`, then delegate a fresh worker with AGENTS.md, FEATURE.md,
ROADMAP.md, approved tests and relevant architecture decisions. Implement only this milestone.
For multi-repo work resolve the milestone's repository from `spado sdd context`. Keep the host
session at the coordinator (so shared hooks and skills apply), use the assigned repository as cwd
for implementation commands, and read its AGENTS.md. Backend precedes frontend, followed by E2E.
Backend/frontend milestones may change only that layer and coordinator Markdown documentation.
An E2E milestone may fix integration across both repositories, preserving frozen tests/contracts.
For UI work, read the applicable design-system document and open the relevant approved reference
images linked there with available visual tools. Follow the documented adoption rules, reuse existing
tokens/components, and report any inability to inspect images or verify the rendered result.
Never edit tests, fixtures, selectors, assertions or runner configuration to pass checks. A defect in
those contracts is a blocker requiring explicit reopening, not permission to weaken them.
Run `spado sdd check`: baselines and all checks assigned to this and earlier milestones must pass.
Single-repo milestones require all four check kinds. Multi-repo layer milestones require unit,
integration and acceptance; final integration milestones require acceptance/E2E across both services.
Future milestones may remain red; the final milestone verifies the full feature.
Fix actual failures within this scope. Present the diff, requirement-to-test evidence and limitations.
Submit a Report and wait for Human approval before the commit. SPADO creates the commit; do not
run git add/commit yourself. Multi-repo commits are recorded per repository; the first build also
commits approved tests/documents in both repositories. A verification-only E2E milestone may have
no source commit. If interrupted, use `spado sdd recover` at the coordinator before retrying approval.
In supervised mode the controller owns intermediate approvals/commits.
Do not start another milestone. Questions and blockers return control to the Human.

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
