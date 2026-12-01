---
name: feature-tdd-start
description: Plan complete feature test coverage, establish a green baseline, and prepare only milestone 1 tests for assertion review and freezing.
---

# Feature TDD start

Require approved spec and roadmap. Read the run's `tdd_policy` from `spado sdd context`.
Existing `legacy` runs retain the all-tests-first procedure in the protocol's legacy section.
The following procedure is for `incremental` runs and milestone 1 only.

Prepare `docs/features/SLUG/CHECKS.json` with `schema_version: 2`: complete criterion-to-milestone
coverage, stable check IDs, kinds, repositories and one owning milestone per check. Declare baseline
commands, `protected` / `repository_protected` globs and exact `shared_files` needed for the initial
harness. All future checks remain `pending_milestone` in the engine's derived state. Leave their
argv, files, JUnit and failure IDs unspecified; do not guess future modules or internal interfaces.
Implementation milestones require unit/integration/acceptance; the final integration milestone
requires acceptance/E2E covering every criterion, in single-repo and multi-repo work alike.

For registered repositories include a baseline for backend and frontend. Keep CHECKS.json at the
coordinator; use each check's `repository` and relative `cwd`. Use argv placeholders `{backend}`,
`{frontend}`, `{coordinator}`, `{results}` instead of local absolute paths. JUnit reports always live
under coordinator `.workflow/results/` and checks must select only their own materialized tests.

Run `spado sdd check --baseline` before writing tests. Stop on failure; do not repair unrelated
baseline failures or claim an empty command is a test suite. Run `spado sdd begin red --milestone 1`.
Delegate a fresh worker to complete ONLY milestone 1 executable definitions and declare exact `files`
before writing its tests, initial harness and applicable compatibility regressions. Tests/fixtures
must be inside protected globs. Do not implement production behavior, author future tests depending
on absent modules, or create future contract stubs merely to satisfy collection.

Run `spado sdd check`: baselines remain Green and milestone 1 checks fail for declared assertion
reasons, with zero collection/import/infrastructure errors or skips. Present assertions, commands,
coverage, fixtures and actual evidence. Supervised mode requires a separate fresh `asserts` reviewer;
manual mode requires the Human's explicit approval. Submit and approve via the main conversation.
Approval freezes milestone 1 files/definitions and the complete coverage plan. Return control with
milestone 1 ready for feature-tdd-build. Final E2E tests and their real-service harness are authored
only in the final integration milestone, when the implemented layers exist.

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
