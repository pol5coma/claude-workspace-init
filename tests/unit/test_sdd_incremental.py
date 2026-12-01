import json
import sys

import pytest
from typer.testing import CliRunner

from spado.cli import app
from spado.sdd import engine, incremental, runner
from spado.sdd.hooks import inspect_event
from spado.sdd.models import Checks, Milestone, Report, Review, Run
from spado.sdd.store import git, read, snapshot, transaction
from tests.unit.test_sdd import put
from tests.unit.test_sdd import repo as repo
from tests.unit.test_sdd_multirepo import workspace as workspace

TEST = """import sys
from pathlib import Path
import xml.etree.ElementTree as E
output, name, *paths = sys.argv[1:]
ok = all(Path(p).is_file() and Path(p).read_text() == 'correct' for p in paths)
suite = E.Element('testsuite')
case = E.SubElement(suite, 'testcase', classname='behavior', name=name)
if not ok:
    E.SubElement(case, 'failure', message='behavior missing')
Path(output).write_bytes(E.tostring(suite))
sys.exit(0 if ok else 1)
"""


def proposal(root, roles=(), **kwargs):
    run = read(root).active
    return Report(
        author=f"{run.phase}-{run.milestone}",
        summary="Verified scoped behavior",
        reviews=[
            Review(
                role=role,
                worker=f"review-{role}-{run.milestone}",
                snapshot=snapshot(root),
                decision="approve",
                evidence=["inspected source and execution evidence"],
            )
            for role in roles
        ],
        **kwargs,
    )


def prepare(roots, mode="manual"):
    root = roots["coordinator"]
    multi = "backend" in roots
    engine.start(root, "increment", mode)
    assert read(root).active.tdd_policy == "incremental"
    engine.begin(root, "spec")
    put(root, "docs/features/increment/FEATURE.md", "AC-1: working product journey")
    put(root, "FEATURE-MAP.md", "Increment")
    engine.submit(root, proposal(root, ["architecture"], criteria=["AC-1"]))
    engine.approve(root, "Approve spec")
    engine.begin(root, "roadmap")
    steps = (
        [("backend", "backend"), ("frontend", "frontend"), ("e2e", "frontend")]
        if multi
        else [("fullstack", "coordinator"), ("fullstack", "coordinator"), ("e2e", "coordinator")]
    )
    milestones = [
        Milestone(id=n, title=f"Step {n}", stage=stage, repository=name, criteria=["AC-1"])
        for n, (stage, name) in enumerate(steps, 1)
    ]
    put(root, "docs/features/increment/ROADMAP.md", "1. API\n2. UI\n3. E2E")
    engine.submit(root, proposal(root, ["plan"], milestones=milestones))
    engine.approve(root, "Approve roadmap")
    baselines = ["backend", "frontend"] if multi else ["coordinator"]
    checks = [
        {
            "id": f"baseline-{name}",
            "kind": "baseline",
            "repository": name,
            "argv": [
                sys.executable,
                "-c",
                "from pathlib import Path; assert Path('README.md').is_file()",
            ],
        }
        for name in baselines
    ]
    for m in milestones:
        for kind in (
            ["acceptance", "e2e"] if m.stage == "e2e" else ["unit", "integration", "acceptance"]
        ):
            checks.append(
                {
                    "id": f"m{m.id}-{kind}",
                    "kind": kind,
                    "repository": m.repository,
                    "milestones": [m.id],
                    "criteria": ["AC-1"],
                }
            )
    put(
        root,
        "docs/features/increment/CHECKS.json",
        json.dumps(
            {
                "schema_version": 2,
                "protected": ["tests/**"],
                "repository_protected": {
                    name: ["tests/**"] for name in baselines if name != "coordinator"
                },
                "checks": checks,
            }
        ),
    )


def materialize(roots):
    root = roots["coordinator"]
    run = read(root).active
    n = run.milestone
    cfg_path = root / "docs/features/increment/CHECKS.json"
    cfg = json.loads(cfg_path.read_text())
    for c in cfg["checks"]:
        if c.get("milestones") != [n]:
            continue
        testfile = f"tests/m{n}.py"
        values = [n] if n < 3 else [1, 2]
        paths = ["{" + run.milestones[i - 1].repository + "}/" + f"behavior{i}.txt" for i in values]
        c.update(
            files=[testfile],
            argv=[sys.executable, testfile, "{results}/" + c["id"] + ".xml", c["id"], *paths],
            junit=f".workflow/results/{c['id']}.xml",
            red_failures=[f"behavior.{c['id']}"],
            red_reasons={f"behavior.{c['id']}": "behavior missing"},
        )
    cfg_path.write_text(json.dumps(cfg))
    put(roots[run.milestones[n - 1].repository], f"tests/m{n}.py", TEST)


def red(roots):
    root = roots["coordinator"]
    n = read(root).active.milestone
    assert engine.check(root, baseline=True)["passed"]
    engine.begin(root, "red", n)
    materialize(roots)
    evidence = engine.check(root)
    assert evidence["passed"], evidence
    roles = engine.expected_reviews(read(root).active)
    engine.submit(root, proposal(root, roles))
    engine.approve(root, "Approve assertions and any explicit verified-green checks")
    return evidence


def green(roots):
    root = roots["coordinator"]
    run = read(root).active
    n = run.milestone
    engine.begin(root, "build", n)
    if n < 3:
        put(roots[run.milestones[n - 1].repository], f"behavior{n}.txt", "correct")
    evidence = engine.check(root)
    assert evidence["passed"], evidence
    engine.submit(root, proposal(root))
    engine.approve(root, "Approve milestone")
    return evidence


def test_manual_incremental_cycle_and_red_files_in_each_commit(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    states = incremental.check_states(repo, read(repo).active)
    assert states["m2-unit"]["status"] == "pending_milestone"
    for n in [1, 2, 3]:
        assert read(repo).active.phase == "red"
        assert not (repo / f"tests/m{n}.py").exists()
        evidence = red(roots)
        if n < 3:
            assert not any(r["id"].startswith(f"m{n + 1}-") for r in evidence["results"])
        else:
            assert {r["outcome"] for r in evidence["results"] if r["id"].startswith("m3-")} == {
                "verified_green"
            }
            assert read(repo).active.approvals["red:3"]["verified_green_checks"]
        green(roots)
        assert f"tests/m{n}.py" in git(repo, "show", "--pretty=", "--name-only", "HEAD")
    engine.begin(repo, "close")
    put(repo, "AGENTS.md", "guidance")
    assert engine.check(repo)["passed"]
    engine.submit(repo, proposal(repo, ["code", "security"]))
    engine.approve(repo, "Accept feature")
    assert read(repo).active.status == "complete"


def test_incremental_independent_repositories(workspace):
    root = workspace["coordinator"]
    prepare(workspace)
    red(workspace)
    assert not (workspace["frontend"] / "tests").exists()
    green(workspace)
    first = read(root).active.frozen.copy()
    red(workspace)
    assert all(read(root).active.frozen[k] == v for k, v in first.items())
    green(workspace)
    assert "frontend" in read(root).active.repository_commits["build:2"]
    red(workspace)
    green(workspace)
    assert read(root).active.phase == "close"


def test_frozen_tests_and_selectors_cannot_be_changed_during_next_red(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    green(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 2)
    with pytest.raises(ValueError, match="Red may only"):
        inspect_event(
            repo,
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Write",
                "tool_input": {"file_path": str(repo / "tests/m1.py")},
            },
        )
    materialize(roots)
    assert engine.check(repo)["passed"]
    put(repo, "tests/m1.py", "weaken earlier test")
    with pytest.raises(ValueError, match="Protected tests"):
        engine.check(repo)


@pytest.mark.parametrize("future_name", ["tests/m2.py", "tests/m2.md"])
def test_future_execution_details_and_files_are_rejected(repo, future_name):
    roots = {"coordinator": repo}
    prepare(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 1)
    materialize(roots)
    put(repo, future_name, "import unavailable_future_module")
    with pytest.raises(ValueError, match="Red may only"):
        engine.check(repo)


@pytest.mark.parametrize(
    "body",
    [
        "import unavailable_module",
        "raise SystemExit(2)",
        "import sys; from pathlib import Path; Path(sys.argv[1]).write_text('<testsuite><testcase><skipped/></testcase></testsuite>'); sys.exit(1)",
        'import sys; from pathlib import Path; Path(sys.argv[1]).write_text(\'<testsuite errors="1"><testcase classname="behavior" name="m1-unit"><failure message="behavior missing"/></testcase></testsuite>\'); sys.exit(1)',
    ],
)
def test_invalid_red_is_not_accepted(repo, body):
    roots = {"coordinator": repo}
    prepare(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 1)
    materialize(roots)
    put(repo, "tests/m1.py", body)
    assert not engine.check(repo)["passed"]
    with pytest.raises(ValueError, match="Run checks"):
        engine.submit(repo, proposal(repo))


def test_production_changes_in_red_and_skipped_approvals_blocked(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    with pytest.raises(ValueError, match="next permitted"):
        engine.begin(repo, "build", 1)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 1)
    materialize(roots)
    put(repo, "implementation.py", "production before tests")
    with pytest.raises(ValueError, match="Red may only"):
        engine.check(repo)


def test_coverage_plan_and_frozen_commands_cannot_drift(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    path = repo / "docs/features/increment/CHECKS.json"
    value = json.loads(path.read_text())
    value["checks"][-1]["criteria"] = ["other"]
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="coverage plan"):
        engine.begin(repo, "build", 1)


def test_initially_green_e2e_needs_independent_manual_review(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    for _ in [1, 2]:
        red(roots)
        green(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 3)
    materialize(roots)
    assert engine.check(repo)["passed"]
    with pytest.raises(ValueError, match="independent reviews"):
        engine.submit(repo, proposal(repo))
    engine.submit(repo, proposal(repo, ["asserts"]))
    engine.approve(repo, "Approve verified-green integration checks")
    assert read(repo).active.approvals["red:3"]["verified_green_checks"] == [
        "m3-acceptance",
        "m3-e2e",
    ]


def test_reopen_preserves_earlier_freeze_and_committed_history(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    for _ in [1, 2, 3]:
        red(roots)
        green(roots)
    old = read(repo).active
    head = git(repo, "rev-parse", "HEAD")
    engine.reopen(repo, "red", "correct milestone 2 assertions", 2)
    run = read(repo).active
    assert run.milestone == 2
    assert run.frozen == old.test_freezes["1"]["files"]
    assert "red:1" in run.approvals and "build:1" in run.approvals
    assert "red:2" not in run.approvals and "build:3" not in run.approvals
    assert git(repo, "rev-parse", "HEAD") == head
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 2)
    # Reopened current test is editable; the later E2E test is retained but not mutable yet.
    inspect_event(
        repo,
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {"file_path": str(repo / "tests/m2.py")},
        },
    )
    with pytest.raises(ValueError, match="Red may only"):
        inspect_event(
            repo,
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Write",
                "tool_input": {"file_path": str(repo / "tests/m3.py")},
            },
        )


def test_supervisor_uses_separate_test_and_production_assignments(repo, monkeypatch):
    roots = {"coordinator": repo}
    prepare(roots, "supervised")
    assigned = []

    def launch(root, host, role, instruction, settings, deadline, readonly=False):
        run = read(root).active
        if readonly:
            return proposal(root, [role]).reviews[0]
        assigned.append((role, run.phase, run.milestone))
        if role == "test-plan":
            return proposal(root)
        if run.phase == "red":
            materialize(roots)
        elif run.phase == "build" and run.milestone < 3:
            put(root, f"behavior{run.milestone}.txt", "correct")
        elif run.phase == "close":
            put(root, "AGENTS.md", "guidance")
        return proposal(root)

    monkeypatch.setattr(runner, "launch", launch)
    result = runner.run_feature(repo, "codex")
    assert result["status"] == "awaiting_review", result
    assert [(phase, n) for role, phase, n in assigned if role == "author"] == [
        ("red", 1),
        ("build", 1),
        ("red", 2),
        ("build", 2),
        ("red", 3),
        ("build", 3),
        ("close", 3),
    ]
    assert "close" not in read(repo).active.approvals


def test_status_displays_pending_checks_and_legacy_models_still_load(repo):
    prepare({"coordinator": repo})
    result = CliRunner().invoke(app, ["sdd", "status", "--root", str(repo)])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["check_states"]["m3-e2e"]["status"] == "pending_milestone"
    assert Run.model_validate({"id": "old", "slug": "old", "base": "sha"}).tdd_policy == "legacy"
    cfg = Checks.model_validate(
        {"protected": ["tests/*"], "checks": [{"id": "base", "kind": "baseline", "argv": ["true"]}]}
    )
    legacy = incremental.config_dump(cfg)
    assert "schema_version" not in legacy and "files" not in legacy["checks"][0]


def test_reopen_close_keeps_all_milestone_approvals(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    for _ in [1, 2, 3]:
        red(roots)
        green(roots)
    before = read(repo).active.approvals
    engine.reopen(repo, "close", "repeat final review")
    assert read(repo).active.approvals == before
    engine.begin(repo, "close")
    assert engine.check(repo)["passed"]


def test_reopening_first_red_does_not_unlock_coverage_plan(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    plan = read(repo).active.frozen_plan
    engine.reopen(repo, "red", "correct assertions", 1)
    assert read(repo).active.frozen_plan == plan
    cfg_path = repo / "docs/features/increment/CHECKS.json"
    cfg = json.loads(cfg_path.read_text())
    cfg["checks"][-1]["criteria"] = ["changed"]
    cfg_path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="coverage plan"):
        engine.check(repo, baseline=True)


def test_same_author_cannot_implement_and_tests_remain_frozen_in_green(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    engine.begin(repo, "build", 1)
    put(repo, "behavior1.txt", "correct")
    assert engine.check(repo)["passed"]
    data = proposal(repo)
    data.author = "red-1"
    with pytest.raises(ValueError, match="different fresh workers"):
        engine.submit(repo, data)
    put(repo, "tests/late.py", "unexpected Green test")
    with pytest.raises(ValueError, match="Undeclared"):
        engine.check(repo)


def test_current_definition_cannot_change_previous_check(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    green(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 2)
    materialize(roots)
    path = repo / "docs/features/increment/CHECKS.json"
    cfg = json.loads(path.read_text())
    cfg["checks"][1]["argv"] = ["true"]
    path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="Frozen check"):
        engine.check(repo)


def test_previous_regression_blocks_next_baseline(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    green(roots)
    # Simulate an infrastructure/runtime failure without changing the protected test files.
    original = engine.execute_check
    from unittest.mock import patch

    def fail_previous(root, run, check, red=False):
        if check.id == "m1-unit":
            return {"id": check.id, "passed": False}
        return original(root, run, check, red)

    with patch.object(engine, "execute_check", fail_previous):
        assert not engine.check(repo, baseline=True)["passed"]
    with pytest.raises(ValueError, match="Baseline is stale or failed"):
        engine.begin(repo, "red", 2)


def test_pending_red_does_not_authorize_early_test_files(repo):
    prepare({"coordinator": repo})
    put(repo, "tests/early.py", "before baseline")
    with pytest.raises(ValueError, match="Begin Red"):
        engine.check(repo, baseline=True)


def test_second_milestone_commit_recovery_preserves_its_tests(repo, monkeypatch):
    roots = {"coordinator": repo}
    prepare(roots)
    red(roots)
    green(roots)
    red(roots)
    engine.begin(repo, "build", 2)
    put(repo, "behavior2.txt", "correct")
    assert engine.check(repo)["passed"]
    engine.submit(repo, proposal(repo))
    actual = engine.git

    def interrupted(root, *args):
        result = actual(root, *args)
        if args[0] == "commit":
            raise OSError("interrupted after commit")
        return result

    monkeypatch.setattr(engine, "git", interrupted)
    with pytest.raises(OSError):
        engine.approve(repo, "approve milestone 2")
    head = git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(engine, "git", actual)
    assert engine.recover(repo)["committed"]
    engine.approve(repo, "approve after recovery")
    assert git(repo, "rev-parse", "HEAD") == head
    assert "tests/m2.py" in git(repo, "show", "--pretty=", "--name-only", "HEAD")


def test_reopen_cannot_skip_spec_and_checks_need_one_owner(repo):
    engine.start(repo, "increment")
    with pytest.raises(ValueError, match="roadmap"):
        engine.reopen(repo, "red", "skip design", 1)


def test_final_green_exception_only_on_first_execution(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    for _ in [1, 2]:
        red(roots)
        green(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 3)
    materialize(roots)
    original = (repo / "tests/m3.py").read_text()
    put(repo, "tests/m3.py", "raise SystemExit(2)")
    assert not engine.check(repo)["passed"]
    put(repo, "tests/m3.py", original)
    assert not engine.check(repo)["passed"]


def test_close_cannot_omit_freeze_or_materialization(repo):
    roots = {"coordinator": repo}
    prepare(roots)
    for _ in [1, 2, 3]:
        red(roots)
        green(roots)
    # Corrupt a completion claim to ensure the closing gate checks its prerequisites itself.
    with transaction(repo) as state:
        state.active.approvals.pop("red:3")
    engine.begin(repo, "close")
    with pytest.raises(ValueError, match="approved Red/freeze"):
        engine.check(repo)


def test_unmaterialized_current_check_and_misassigned_owner_blocked(repo):
    prepare({"coordinator": repo})
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 1)
    with pytest.raises(ValueError, match="materialized"):
        engine.check(repo)
    path = repo / "docs/features/increment/CHECKS.json"
    cfg = json.loads(path.read_text())
    cfg["checks"][1]["milestones"] = [1, 2]
    path.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="one owning milestone"):
        engine.check(repo)


def test_multirepo_red_protects_prior_layer_and_only_current_tests(workspace):
    root = workspace["coordinator"]
    prepare(workspace)
    red(workspace)
    green(workspace)
    assert engine.check(root, baseline=True)["passed"]
    engine.begin(root, "red", 2)
    materialize(workspace)
    with pytest.raises(ValueError, match="Red may only"):
        inspect_event(
            root,
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Write",
                "tool_input": {"file_path": str(workspace["backend"] / "tests/m1.py")},
            },
        )
    put(workspace["backend"], "tests/new_future.py", "unexpected test")
    with pytest.raises(ValueError, match="Undeclared"):
        engine.check(root)


def test_actual_pytest_can_generate_ignored_cache_without_breaking_freeze(repo):
    put(repo, ".gitignore", "__pycache__/\n.pytest_cache/\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-qm", "Ignore test caches")
    roots = {"coordinator": repo}
    prepare(roots)
    assert engine.check(repo, baseline=True)["passed"]
    engine.begin(repo, "red", 1)
    materialize(roots)
    put(
        repo,
        "tests/m1.py",
        "from pathlib import Path\ndef test_behavior():\n    assert Path('behavior1.txt').is_file(), 'behavior missing'\n",
    )
    path = repo / "docs/features/increment/CHECKS.json"
    cfg = json.loads(path.read_text())
    for check in cfg["checks"]:
        if check.get("milestones") == [1]:
            check["argv"] = [
                sys.executable,
                "-m",
                "pytest",
                "tests/m1.py",
                "--junitxml={results}/" + check["id"] + ".xml",
            ]
            check["red_failures"] = ["tests.m1.test_behavior"]
            check["red_reasons"] = {"tests.m1.test_behavior": "behavior missing"}
    path.write_text(json.dumps(cfg))
    assert engine.check(repo)["passed"]
    engine.submit(repo, proposal(repo))
    engine.approve(repo, "Approve pytest assertions")
    green(roots)
    assert (repo / "tests/__pycache__").exists()
    assert all("__pycache__" not in key for key in read(repo).active.frozen)
