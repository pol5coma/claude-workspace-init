"""Incremental TDD contracts. Legacy runs keep their original checks and transitions."""

from spado.sdd.store import digest, safe
from spado.sdd.workspace import file_key, repository


def enabled(run):
    return run.tdd_policy == "incremental"


def owner(check):
    return check.milestones[0] if check.kind != "baseline" and check.milestones else 0


def config_dump(cfg):
    value = cfg.model_dump()
    if cfg.schema_version == 1:
        # Preserve hashes generated before schema v2 and Check.files existed.
        value.pop("schema_version")
        value.pop("shared_files")
        for check in value["checks"]:
            check.pop("files")
    return value


def plan(cfg):
    return {
        "schema_version": cfg.schema_version,
        "protected": cfg.protected,
        "repository_protected": cfg.repository_protected,
        "shared_files": cfg.shared_files,
        "checks": [
            c.model_dump()
            if c.kind == "baseline"
            else {k: getattr(c, k) for k in ("id", "kind", "repository", "criteria", "milestones")}
            for c in cfg.checks
        ],
    }


def materialized(check):
    return bool(
        check.argv
        and check.files
        and check.junit
        and check.red_failures
        and set(check.red_reasons) == set(check.red_failures)
        and all(v.strip() for v in check.red_reasons.values())
    )


def pending_definition(check):
    return (
        check.argv is None
        and not check.files
        and check.junit is None
        and not check.red_failures
        and not check.red_reasons
        and check.cwd == "."
        and check.timeout == 300
    )


def declarations(root, cfg, milestone):
    from spado.sdd.engine import is_protected

    result = set()
    pairs = [(c.repository, p) for c in cfg.checks if owner(c) == milestone for p in c.files]
    if milestone == 1:
        pairs += [(name, p) for name, paths in cfg.shared_files.items() for p in paths]
    for name, path in pairs:
        safe(repository(root, name), path)
        if not path or any(char in path for char in "*?[]") or path.startswith(".workflow/"):
            raise ValueError("Declare exact test/harness files, not globs or workflow state")
        key = file_key(root, name, path)
        if not is_protected(root, cfg, key):
            raise ValueError(f"Declared test file is outside protected globs: {key}")
        result.add(key)
    return result


def validate(run, cfg, baseline=False):
    if cfg.schema_version != 2:
        raise ValueError("Incremental runs require CHECKS.json schema_version=2")
    for c in cfg.checks:
        if c.kind == "baseline":
            if not c.argv or c.milestones or c.criteria:
                raise ValueError("Baseline requires argv and no milestone/criterion assignments")
            continue
        if len(c.milestones) != 1:
            raise ValueError("Each incremental check must have exactly one owning milestone")
        n = owner(c)
        if n > run.milestone:
            if not pending_definition(c) and run.retained_checks.get(c.id) != digest(
                c.model_dump()
            ):
                raise ValueError(f"Future check {c.id} must remain pending_milestone")
        elif (not baseline or n < run.milestone or run.phase != "red") and not materialized(c):
            raise ValueError(f"Check {c.id} must be materialized before execution")
        if n < run.milestone and f"build:{n}" not in run.approvals:
            raise ValueError(f"Milestone {n} has no Green approval")
        if (n < run.milestone or (n == run.milestone and run.phase in {"build", "close"})) and (
            f"red:{n}" not in run.approvals or c.id not in run.frozen_checks
        ):
            raise ValueError(f"Check {c.id} lacks approved Red/freeze")


def integrity(root, run, cfg, inventory):
    if run.frozen_plan and digest(plan(cfg)) != run.frozen_plan:
        raise ValueError("Approved coverage plan/baselines changed; reopen roadmap")
    for c in cfg.checks:
        if c.id in run.frozen_checks and digest(c.model_dump()) != run.frozen_checks[c.id]:
            raise ValueError(f"Frozen check changed: {c.id}; reopen its Red milestone")
        if (
            c.kind != "baseline"
            and owner(c) > run.milestone
            and not pending_definition(c)
            and run.retained_checks.get(c.id) != digest(c.model_dump())
        ):
            raise ValueError(f"Future check {c.id} must remain pending_milestone")
    for key, expected in run.frozen.items():
        if inventory.get(key) != expected:
            raise ValueError(f"Protected tests/configuration changed: {key}; reopen Red")
    if not run.frozen_plan:
        return
    allowed = (
        declarations(root, cfg, run.milestone)
        if (
            run.phase == "red"
            and run.status in {"in_progress", "awaiting_review", "paused", "blocked"}
        )
        else set()
    )
    for key, value in inventory.items():
        if key in run.frozen or key in allowed:
            continue
        if run.retained_files.get(key) == value:
            continue
        raise ValueError(f"Undeclared or future protected file: {key}")
    for key, value in run.retained_files.items():
        if key not in allowed and inventory.get(key) != value:
            raise ValueError(f"Retained future test changed: {key}")


def red_scope(root, run, cfg, changed):
    from spado.sdd.engine import is_protected

    allowed = declarations(root, cfg, run.milestone)
    for key in changed:
        if key == f"docs/features/{run.slug}/CHECKS.json":
            continue
        if (
            key.endswith(".md")
            and not is_protected(root, cfg, key)
            and key not in run.frozen
            and key not in run.retained_files
        ):
            continue
        if key not in allowed or key in run.frozen:
            raise ValueError(f"Red may only author current milestone tests/harness: {key}")


def freeze(root, run, cfg, inventory):
    current = declarations(root, cfg, run.milestone)
    for key in current:
        if key not in inventory:
            raise ValueError(f"Declared test/harness file is missing or Git-ignored: {key}")
        if key in run.frozen:
            raise ValueError(f"Current tests must use new files, not earlier frozen files: {key}")
    run.frozen_plan = digest(plan(cfg))
    run.frozen = {
        key: value
        for key, value in inventory.items()
        if key not in run.retained_files or key in current or key in run.frozen
    }
    for c in cfg.checks:
        if c.kind == "baseline" or owner(c) <= run.milestone:
            run.frozen_checks[c.id] = digest(c.model_dump())
            run.retained_checks.pop(c.id, None)
    run.retained_files = {k: v for k, v in run.retained_files.items() if k not in run.frozen}
    run.test_freezes[str(run.milestone)] = {
        "files": dict(run.frozen),
        "checks": dict(run.frozen_checks),
        "plan": run.frozen_plan,
    }


def reopen(run, phase, milestone):
    original_plan = run.frozen_plan
    if phase in {"spec", "roadmap"}:
        milestone = 1
    elif phase == "close" or milestone is None:
        milestone = run.milestone
    if not 1 <= milestone <= run.milestone:
        raise ValueError("Cannot reopen a future or invalid milestone")
    if phase == "build" and f"red:{milestone}" not in run.approvals:
        raise ValueError("Approve this milestone's Red before reopening Build")
    restore = milestone - 1 if phase in {"spec", "roadmap", "red"} else milestone
    saved = run.test_freezes.get(str(restore), {})
    run.retained_files.update(
        {k: v for k, v in run.frozen.items() if k not in saved.get("files", {})}
    )
    run.retained_checks.update(
        {k: v for k, v in run.frozen_checks.items() if k not in saved.get("checks", {})}
    )
    run.frozen = dict(saved.get("files", {}))
    run.frozen_checks = dict(saved.get("checks", {}))
    run.frozen_plan = original_plan if phase == "red" else saved.get("plan")
    for n in list(run.test_freezes):
        if int(n) > restore:
            del run.test_freezes[n]
    for n in list(run.red_first):
        if int(n) > restore:
            del run.red_first[n]
    for key in list(run.approvals):
        remove = key == "close"
        if ":" in key and phase != "close":
            kind, n = key.split(":")
            remove |= int(n) > milestone or (
                int(n) == milestone and (phase != "build" or kind == "build")
            )
        if phase in {"spec", "roadmap"}:
            remove |= key != "spec" or phase == "spec"
        if remove:
            del run.approvals[key]
    for commits in (run.commits, run.repository_commits):
        for key in list(commits):
            if (
                key == "close"
                or key.startswith("close:")
                or (
                    key.startswith("build:")
                    and int(key.split(":")[1]) >= milestone
                    and phase != "close"
                )
            ):
                del commits[key]
    run.phase = phase
    run.milestone = milestone
    run.status = "pending"
    run.report = None
    run.submitted_snapshot = None
    run.phase_snapshot = {}
    run.milestone_snapshot = {}
    run.evidence = {}


def check_states(root, run):
    from spado.sdd.engine import checks

    path = safe(root, f"docs/features/{run.slug}/CHECKS.json")
    if not path.exists():
        return {}
    try:
        cfg = checks(root, run)
    except (ValueError, OSError) as exc:
        return {"error": str(exc)}
    result = {}
    for c in cfg.checks:
        n = owner(c)
        if c.kind == "baseline":
            status = "baseline"
        elif f"build:{n}" in run.approvals:
            status = "verified_green"
        elif f"red:{n}" in run.approvals or (not enabled(run) and "red" in run.approvals):
            status = "frozen"
        elif n > run.milestone:
            status = "pending_milestone"
        else:
            status = "preparation"
        result[c.id] = {"milestone": n, "status": status}
    return result
