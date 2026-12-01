---
name: feature-tdd-build
description: Execute one incremental SDD milestone through reviewed tests, cumulative freezing and Green implementation without modifying approved tests.
---

# Feature TDD build

Take a milestone number (for example `/feature-tdd-build 2`). Verify it is the next allowed milestone.
Read the run's `tdd_policy` and subphase. Legacy runs keep the protocol's original procedure.
For incremental runs resume the current subphase without repeating already approved work.

Milestone 1 requires the test approval produced by feature-tdd-start. For N > 1, before production:

1. Run `spado sdd check --baseline`: baselines and milestones 1..N-1 must be Green.
2. Run `spado sdd begin red --milestone N`.
3. Delegate a fresh test author to complete only N's executable check definitions in CHECKS.json
   and declare exact `files` before authoring N's tests/fixtures/harness. Keep future checks pending.
4. Run `spado sdd check`: previous checks stay Green and N's new checks fail for the expected
   assertions, with zero collection/import/infrastructure errors or skips.
5. Submit evidence for asserts review. Manual mode requires explicit Human approval; supervised
   mode requires a separate fresh asserts reviewer. Freeze N cumulatively before implementation.

During Red, previous tests/configuration remain frozen. Add new files instead of modifying existing
frozen tests or fixtures; changing shared contracts requires reopening the earliest affected Red.
Final integration checks already Green on first execution require independent asserts review even
in manual mode and explicit acceptance under the current mode. Record verified-green evidence,
never fictitious Red. Do not weaken assertions or break production to manufacture failures.

After test approval, run `spado sdd begin build --milestone N`. Delegate a DIFFERENT fresh worker
with AGENTS.md, FEATURE.md, ROADMAP.md, approved tests and design references. Implement only N.
For multi-repo work resolve the milestone's repository from `spado sdd context`. Keep the host
session at the coordinator (so shared hooks and skills apply), use the assigned repository as cwd
for implementation commands, and read its AGENTS.md. Backend precedes frontend, followed by E2E.
Backend/frontend milestones may change only that layer and coordinator Markdown documentation.
An E2E milestone may fix integration across both repositories, preserving frozen tests/contracts.
For UI work, read the applicable design-system document and open the relevant approved reference
images linked there with available visual tools. Follow the documented adoption rules, reuse existing
tokens/components, and report any inability to inspect images or verify the rendered result.
During Green never edit tests, fixtures, selectors, assertions or runner configuration to pass checks. A defect in
those contracts is a blocker requiring explicit reopening, not permission to weaken them.
Run `spado sdd check`: baselines and all checks assigned to this and earlier milestones must pass.
Incremental implementation milestones require unit/integration/acceptance; the final integration
milestone requires acceptance/E2E against real services, without replacing them with mocks.
Future milestones remain pending and are not collected or executed. Legacy gates remain unchanged.
Fix actual failures within this scope. Present the diff, requirement-to-test evidence and limitations.
Submit a Report and wait for Human approval before the commit. SPADO creates the commit; do not
run git add/commit yourself. Each incremental commit includes that milestone's approved Red tests
and Green implementation. Multi-repo commits remain journaled per repository. A verification-only E2E milestone may have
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
