"""Local repository bindings and stable names for a coordinated SDD workspace."""

from __future__ import annotations

import json
from pathlib import Path

from spado.install.filesystem import FileSystem
from spado.runtime.config import dump
from spado.sdd.store import event, git, read, safe, transaction


def bindings(root):
    path = safe(root, ".workflow/repositories.json")
    value = json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(value, dict) or (value and set(value) != {"backend", "frontend"}):
        raise ValueError("Repository bindings require backend and frontend")
    if any(not isinstance(p, str) or not Path(p).is_absolute() for p in value.values()):
        raise ValueError("Repository paths must be absolute")
    return value


def validate(root, value):
    paths = {"coordinator": root.resolve(), **{k: Path(v).resolve() for k, v in value.items()}}
    if value and paths["backend"] == paths["frontend"]:
        raise ValueError("Backend and frontend must be different repositories")
    for name, path in paths.items():
        if not path.is_dir() or Path(git(path, "rev-parse", "--show-toplevel")).resolve() != path:
            raise ValueError(f"{name} must be a Git repository root: {path}")
        git(path, "rev-parse", "HEAD")
    unique = set(paths.values())
    if any(a != b and a in b.parents for a in unique for b in unique):
        raise ValueError("Nested repositories are not supported; choose independent roots")
    return paths


def repositories(root):
    value = bindings(root)
    state = read(root)
    if state.active and state.active.status != "complete" and state.active.repositories != value:
        raise ValueError("Repository bindings changed during an active feature")
    paths = {"coordinator": root.resolve(), **{k: Path(v) for k, v in value.items()}}
    for name, path in paths.items():
        if not path.is_dir() or path.resolve() != path:
            raise ValueError(f"Repository moved or unavailable: {name}")
    return paths


def unique_repositories(root):
    result = {}
    for name, path in repositories(root).items():
        if path not in result.values():
            result[name] = path
    return result


def repository(root, name):
    roots = repositories(root)
    if name not in roots:
        raise ValueError(f"Unknown repository: {name}")
    return roots[name]


def file_key(root, name, relative):
    return relative if repository(root, name) == root.resolve() else f"@{name}/{relative}"


def resolve_file(root, key):
    if key.startswith("@"):
        name, relative = key[1:].split("/", 1)
        return safe(repository(root, name), relative)
    return safe(root, key)


def register(root, backend, frontend):
    value = {"backend": str(backend.resolve()), "frontend": str(frontend.resolve())}
    validate(root, value)
    with transaction(root) as state:
        if state.active and state.active.status != "complete":
            raise ValueError("Configure repositories before starting a feature")
        # Absolute paths are machine-local, never added to product documentation.
        ignore = safe(root, ".workflow/.gitignore")
        body = ignore.read_text() if ignore.exists() else ""
        if "repositories.json" not in body.splitlines():
            FileSystem(root).atomic_write_bytes(
                ".workflow/.gitignore", (body.rstrip() + "\nrepositories.json\n").encode()
            )
        FileSystem(root).atomic_write_bytes(".workflow/repositories.json", dump(value).encode())
        event(state, "repositories_registered", repositories=list(value))
    return {
        "repositories": value,
        "coordinator": str(root),
        "next": "Commit preparation files in all repositories before starting.",
    }


def required_kinds(run, milestone):
    if run.tdd_policy == "incremental":
        return (
            {"acceptance", "e2e"}
            if milestone.stage == "e2e"
            else {"unit", "integration", "acceptance"}
        )
    if not run.repositories or milestone.stage == "fullstack":
        return {"unit", "integration", "acceptance", "e2e"}
    if milestone.stage == "e2e":
        return {"acceptance", "e2e"}
    return {"unit", "integration", "acceptance"}


def validate_milestones(root, run, milestones):
    for m in milestones:
        repository(root, m.repository)
    if run.tdd_policy == "incremental":
        if (
            len(milestones) < 2
            or milestones[-1].stage != "e2e"
            or any(m.stage == "e2e" for m in milestones[:-1])
        ):
            raise ValueError(
                "Incremental roadmaps require implementation followed by one final E2E milestone"
            )
        if set(milestones[-1].criteria) != set(run.criteria):
            raise ValueError("Final E2E milestone must cover all feature criteria")
    if not run.repositories:
        allowed = {"fullstack", "e2e"} if run.tdd_policy == "incremental" else {"fullstack"}
        if any(m.stage not in allowed for m in milestones):
            raise ValueError("Layered milestones require registered backend/frontend repositories")
        return
    stages = [m.stage for m in milestones]
    order = {"backend": 0, "frontend": 1, "e2e": 2}
    if set(stages) != set(order) or stages != sorted(stages, key=lambda s: order.get(s, -1)):
        raise ValueError("Multi-repo milestones must follow backend -> frontend -> e2e")
    for m in milestones:
        if m.stage in {"backend", "frontend"} and m.repository != m.stage:
            raise ValueError(
                "Backend/frontend milestones must target their corresponding repository"
            )
    if {c for m in milestones if m.stage == "e2e" for c in m.criteria} != set(run.criteria):
        raise ValueError("Final E2E milestones must cover all feature criteria")


def diff(root, run):
    parts = []
    for name, path in unique_repositories(root).items():
        base = run.bases.get(name, run.base)
        parts.append(
            f"Repository {name}: {path}\n"
            + git(path, "diff", "--no-ext-diff", base, "--")
            + "\nUntracked paths (read separately):\n"
            + git(path, "ls-files", "--others", "--exclude-standard")
        )
    return "\n\n".join(parts)
