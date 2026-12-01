import json
import subprocess
import sys

import pytest
from typer.testing import CliRunner

from spado.cli import app
from spado.runtime.config import dump
from spado.sdd import engine, runner
from spado.sdd.hooks import inspect_event
from spado.sdd.models import Milestone, Report, Review, Settings, State
from spado.sdd.store import git, read, snapshot, transaction
from spado.sdd.workspace import diff, register


def put(root, name, body):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


@pytest.fixture
def workspace(tmp_path):
    roots = {
        "coordinator": tmp_path / "planning",
        "backend": tmp_path / "services elsewhere" / "api",
        "frontend": tmp_path / "another location" / "web",
    }
    for path in roots.values():
        path.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        git(path, "config", "user.email", "test@example.com")
        git(path, "config", "user.name", "Test")
        put(path, "README.md", "Product")
        put(path, "AGENTS.md", "Project instructions")
    root = roots["coordinator"]
    put(root, ".workflow/state.json", dump(State().model_dump()))
    put(root, ".workflow/config.json", dump(Settings(hosts=["codex"]).model_dump()))
    put(root, ".workflow/.gitignore", "state.json\n*.lock\nresults/\nrepositories.json\n")
    put(root, ".workflow/PROTOCOL.md", "Protocol")
    for path in roots.values():
        git(path, "add", ".")
        git(path, "commit", "-qm", "initial")
    register(root, roots["backend"], roots["frontend"])
    return roots


def report(root, roles=(), **kwargs):
    return Report(
        author="author",
        summary="Implemented agreed behavior",
        **kwargs,
        reviews=[
            Review(
                role=role,
                worker=role,
                snapshot=snapshot(root),
                decision="approve",
                evidence=["inspected artifacts and actual checks"],
            )
            for role in roles
        ],
    )


def milestones():
    return [
        Milestone(id=i, title=stage, repository=repo, stage=stage, criteria=["AC-1"])
        for i, (stage, repo) in enumerate(
            [("backend", "backend"), ("frontend", "frontend"), ("e2e", "frontend")], 1
        )
    ]


def to_roadmap(roots, mode="manual"):
    root = roots["coordinator"]
    engine.start(root, "accounts", mode)
    # Existing multi-repo executions retain the legacy all-tests-first contract.
    with transaction(root) as state:
        state.active.tdd_policy = "legacy"
    engine.begin(root, "spec")
    put(root, "docs/features/accounts/FEATURE.md", "# Accounts\nAC-1: complete user journey")
    put(root, "FEATURE-MAP.md", "accounts")
    engine.submit(root, report(root, ["architecture"], criteria=["AC-1"]))
    engine.approve(root, "Spec approved")
    engine.begin(root, "roadmap")
    put(root, "docs/features/accounts/ROADMAP.md", "1. Backend\n2. Frontend\n3. E2E")


def to_build(roots, mode="manual"):
    root = roots["coordinator"]
    to_roadmap(roots, mode)
    engine.submit(root, report(root, ["plan"], milestones=milestones()))
    engine.approve(root, "Plan approved")
    checks = []
    for name in ("backend", "frontend"):
        checks.append(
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
        )
    for m in milestones():
        kinds = ["acceptance", "e2e"] if m.stage == "e2e" else ["unit", "integration", "acceptance"]
        for kind in kinds:
            ident = f"m{m.id}-{kind}"
            checks.append(
                {
                    "id": ident,
                    "kind": kind,
                    "repository": m.repository,
                    "milestones": [m.id],
                    "criteria": ["AC-1"],
                    "argv": [
                        sys.executable,
                        "tests/check.py",
                        m.stage,
                        kind,
                        "{results}/" + ident + ".xml",
                        "{backend}",
                        "{frontend}",
                    ],
                    "junit": f".workflow/results/{ident}.xml",
                    "red_failures": [f"{m.stage}.{kind}"],
                    "red_reasons": {f"{m.stage}.{kind}": "behavior missing"},
                }
            )
    put(
        root,
        "docs/features/accounts/CHECKS.json",
        json.dumps(
            {
                "protected": ["tests/*"],
                "repository_protected": {"backend": ["tests/**"], "frontend": ["tests/**"]},
                "checks": checks,
            }
        ),
    )
    assert engine.check(root, baseline=True)["passed"]
    engine.begin(root, "red")
    # Executable checks read independent repositories and produce real JUnit evidence.
    script = """import sys
from pathlib import Path
import xml.etree.ElementTree as E
stage, kind, output, backend, frontend = sys.argv[1:]
roots = {'backend': backend, 'frontend': frontend}
selected = list(roots.values()) if stage == 'e2e' else [roots[stage]]
ok = all((Path(p) / 'behavior.txt').exists() and
         (Path(p) / 'behavior.txt').read_text() == 'correct' for p in selected)
suite = E.Element('testsuite')
case = E.SubElement(suite, 'testcase', classname=stage, name=kind)
if not ok:
    E.SubElement(case, 'failure', message='behavior missing')
Path(output).write_bytes(E.tostring(suite))
sys.exit(0 if ok else 1)
"""
    for name in ("backend", "frontend"):
        put(roots[name], "tests/check.py", script)
    assert engine.check(root)["passed"]
    engine.submit(root, report(root, ["asserts"] if mode == "supervised" else []))
    engine.approve(root, "Assertions approved")


def build(roots, number):
    root = roots["coordinator"]
    engine.begin(root, "build", number)
    if number < 3:
        put(roots["backend" if number == 1 else "frontend"], "behavior.txt", "correct")
    evidence = engine.check(root)
    assert evidence["passed"]
    engine.submit(root, report(root))
    engine.approve(root, "Milestone approved")
    return evidence


def test_manual_full_lifecycle_across_unrelated_paths(workspace):
    root = workspace["coordinator"]
    to_build(workspace)
    first = build(workspace, 1)
    assert not any(c["kind"] == "e2e" for c in first["results"])
    assert not (workspace["frontend"] / "behavior.txt").exists()
    assert set(read(root).active.repository_commits["build:1"]) == set(workspace)
    build(workspace, 2)
    before_e2e = {k: git(v, "rev-parse", "HEAD") for k, v in workspace.items()}
    final = build(workspace, 3)
    assert any(c["kind"] == "e2e" for c in final["results"])
    assert before_e2e == {k: git(v, "rev-parse", "HEAD") for k, v in workspace.items()}
    engine.begin(root, "close")
    put(root, "FEATURE-MAP.md", "accounts -> backend:behavior.txt, frontend:behavior.txt")
    assert engine.check(root)["passed"]
    engine.submit(root, report(root, ["code", "security"]))
    engine.approve(root, "Feature accepted")
    assert read(root).active.status == "complete"
    assert all(not git(p, "status", "--porcelain") for p in workspace.values())
    assert "Repository backend" in diff(root, read(root).active)
    assert "Repository frontend" in diff(root, read(root).active)


def test_registration_cli_local_paths_and_live_changes(workspace):
    root = workspace["coordinator"]
    result = CliRunner().invoke(app, ["sdd", "repositories", "--root", str(root)])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["backend"] == str(workspace["backend"])
    assert not git(root, "ls-files", ".workflow/repositories.json")
    engine.start(root, "accounts")
    with pytest.raises(ValueError, match="before starting"):
        register(root, workspace["backend"], workspace["frontend"])
    value = json.loads((root / ".workflow/repositories.json").read_text())
    value["frontend"] = str(workspace["backend"])
    put(root, ".workflow/repositories.json", json.dumps(value))
    with pytest.raises(ValueError, match="bindings changed"):
        snapshot(root)


def test_reject_invalid_roots_and_dirty_participant(workspace):
    root = workspace["coordinator"]
    with pytest.raises(ValueError, match="different"):
        register(root, workspace["backend"], workspace["backend"])
    subfolder = workspace["backend"] / "src"
    subfolder.mkdir()
    with pytest.raises(ValueError, match="repository root"):
        register(root, subfolder, workspace["frontend"])
    put(workspace["frontend"], "dirty.txt", "user changes")
    with pytest.raises(ValueError, match="frontend"):
        engine.start(root, "accounts")


def test_backend_can_be_coordinator(workspace):
    root = workspace["coordinator"]
    register(root, root, workspace["frontend"])
    workspace["backend"] = root
    to_build(workspace)
    build(workspace, 1)
    assert set(read(root).active.bases) == {"coordinator", "frontend"}
    assert set(read(root).active.repository_commits["build:1"]) == {"coordinator", "frontend"}


def test_layer_order_and_final_coverage_are_enforced(workspace):
    root = workspace["coordinator"]
    to_roadmap(workspace)
    plan = milestones()
    plan[0].stage, plan[1].stage = "frontend", "backend"
    with pytest.raises(ValueError, match="backend -> frontend -> e2e"):
        engine.submit(root, report(root, ["plan"], milestones=plan))
    plan = milestones()
    plan[0].repository = "unknown"
    with pytest.raises(ValueError, match="Unknown repository"):
        engine.submit(root, report(root, ["plan"], milestones=plan))


def test_external_protected_files_and_wrong_layer_blocked(workspace):
    root = workspace["coordinator"]
    to_build(workspace)
    engine.begin(root, "build", 1)
    with pytest.raises(ValueError, match="protected"):
        inspect_event(
            root,
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Write",
                "tool_input": {"file_path": str(workspace["backend"] / "tests/new.py")},
            },
        )
    with pytest.raises(ValueError, match="only implement backend"):
        inspect_event(
            root,
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Write",
                "tool_input": {"file_path": str(workspace["frontend"] / "ui.py")},
            },
        )
    put(workspace["backend"], "tests/new.py", "weaken contract")
    with pytest.raises(ValueError, match="Protected tests"):
        engine.check(root)


def test_partial_commit_recovery_has_no_duplicates(workspace, monkeypatch):
    root = workspace["coordinator"]
    to_build(workspace)
    engine.begin(root, "build", 1)
    put(workspace["backend"], "behavior.txt", "correct")
    assert engine.check(root)["passed"]
    engine.submit(root, report(root))
    actual = engine.git

    def interrupted(path, *args):
        result = actual(path, *args)
        if path == workspace["backend"] and args[0] == "commit":
            raise OSError("crash after backend commit")
        return result

    monkeypatch.setattr(engine, "git", interrupted)
    with pytest.raises(OSError, match="crash"):
        engine.approve(root, "Approved")
    assert read(root).active.pending_commit["repository"] == "backend"
    assert "coordinator" in read(root).active.repository_commits["build:1"]
    monkeypatch.setattr(engine, "git", actual)
    assert engine.recover(root)["committed"]
    engine.approve(root, "Approved after recovery")
    for path in workspace.values():
        assert git(path, "rev-list", "--count", "HEAD") == "2"


def test_supervised_multirepo_stops_at_final_acceptance(workspace, monkeypatch):
    root = workspace["coordinator"]
    to_build(workspace, "supervised")
    assignments = []

    def launch(root, host, role, instruction, settings, deadline, readonly=False):
        run = read(root).active
        if readonly:
            return report(root, [role]).reviews[0]
        if run.phase == "build":
            milestone = run.milestones[run.milestone - 1]
            assignments.append(milestone.stage)
            if milestone.stage != "e2e":
                put(workspace[milestone.repository], "behavior.txt", "correct")
        return report(root)

    monkeypatch.setattr(runner, "launch", launch)
    result = runner.run_feature(root, "codex")
    assert result["status"] == "awaiting_review"
    assert assignments == ["backend", "frontend", "e2e"]
    assert read(root).active.phase == "close"
    assert "close" not in read(root).active.approvals


def test_host_commands_keep_coordinator_and_registered_access(workspace):
    root = workspace["coordinator"]
    schema = root / ".workflow/schema.json"
    schema.write_text("{}")
    for host in ("claude", "codex"):
        command = runner.worker_command(
            host,
            root,
            "task",
            schema,
            root / "output",
            False,
            [workspace["backend"], workspace["frontend"]],
        )
        assert command.count("--add-dir") == 2
        assert str(workspace["backend"]) in command
        assert "bypassPermissions" not in command


def test_external_change_invalidates_review_snapshot(workspace):
    root = workspace["coordinator"]
    to_roadmap(workspace)
    pending = report(root, ["plan"], milestones=milestones())
    put(workspace["frontend"], "notes.md", "New evidence")
    with pytest.raises(ValueError, match="Missing current independent reviews"):
        engine.submit(root, pending)


def test_no_external_commits_during_work(workspace):
    root = workspace["coordinator"]
    engine.start(root, "accounts")
    git(workspace["backend"], "commit", "--allow-empty", "-qm", "external commit")
    with pytest.raises(ValueError, match="HEAD changed"):
        engine.begin(root, "spec")
