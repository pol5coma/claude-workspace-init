---
name: feature-tdd-start
description: Establish a green baseline, write all SDD feature tests and present verified Red evidence for assertion approval.
---

# Feature TDD start

Require approved spec and roadmap. First prepare `docs/features/SLUG/CHECKS.json` using the protocol
schema; this preparation may occur while Red is pending. Declare baseline commands, protected test
and fixture globs and runner configuration. In single-repo mode require unit/integration/acceptance/E2E
for every milestone. In multi-repo mode require unit/integration/acceptance for backend/frontend
milestones and acceptance/E2E for final integration milestones covering every feature criterion.
All new checks need JUnit reports and exact
expected failing test IDs. Store JUnit reports under `.workflow/results/`.
For registered repositories, set each check's `repository`, relative `cwd`, and
`repository_protected` globs for backend and frontend; include a baseline for each. Write tests in
their assigned repositories and keep CHECKS.json in the coordinator. Use argv placeholders
`{backend}`, `{frontend}`, `{coordinator}`, `{results}` for local paths, including absolute JUnit
destinations under `{results}`. The E2E command must own both services' start/readiness/cleanup
through the project's test harness; test against real integration rather than mocks at final E2E.
Missing services or runners are blockers. Prepare that harness in Red and freeze it with the tests.
Run `spado sdd check --baseline` before writing tests. Stop on failure; do not repair unrelated baseline
failures or claim an empty command is a test suite. Then `spado sdd begin red` and delegate a fresh
worker to write all feature tests from the approved contract, including compatibility regressions.
Do not implement production behavior. Run `spado sdd check`; every new check must fail for the specified
assertion reason, with no collection, infrastructure errors or skipped tests. Explain the failure causes.
In supervised mode obtain a fresh independent `asserts` review. In manual mode present asserts,
commands, coverage, fixtures and Red evidence to the Human. Approval freezes tests and configuration.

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
