from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

from ..utils.pathing import safe_read, is_excluded


SNAPSHOT_DIR = ("docs", "snapshots")


@dataclass
class ProjectFile:
    rel_path: str
    abs_path: Path
    preview: str


@dataclass
class ProjectDataset:
    root: Path
    snapshot_path: Path
    snapshot: Dict[str, Any]
    files: List[ProjectFile]


def _find_snapshot_file(project_root: Path) -> Path:
    """
    Prefer docs/snapshots/latest.json; otherwise newest snapshot_*.json.
    """
    snap_dir = project_root.joinpath(*SNAPSHOT_DIR)
    if not snap_dir.exists():
        raise FileNotFoundError(f"No snapshot directory at {snap_dir}")

    latest = snap_dir / "latest.json"
    if latest.exists():
        return latest

    candidates = sorted(
        (p for p in snap_dir.glob("snapshot_*.json") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
    )
    if not candidates:
        raise FileNotFoundError(f"No snapshot_*.json files found under {snap_dir}")
    return candidates[-1]


def _load_snapshot(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Snapshot {path} did not contain a JSON object.")
    return data


def _build_file_list(root: Path, snapshot: Dict[str, Any]) -> List[ProjectFile]:
    """
    Convert snapshot["files_static"] into a list of ProjectFile objects.

    We trust the snapshot engine for filtering (venv, node_modules, etc.),
    but we still re-check for safety and skip missing / out-of-root paths.
    """
    raw_files = snapshot.get("files_static") or snapshot.get("files") or []
    files: List[ProjectFile] = []

    for entry in raw_files:
        rel: str | None
        if isinstance(entry, dict):
            rel = entry.get("file")
        else:
            rel = str(entry)

        if not rel:
            continue

        abs_path = (root / rel).resolve()

        # Only consider files inside the project root
        try:
            abs_path.relative_to(root)
        except ValueError:
            # Not under root, ignore
            continue

        if is_excluded(abs_path):
            continue
        if not abs_path.exists() or not abs_path.is_file():
            continue

        preview = safe_read(abs_path, limit=4000)
        files.append(ProjectFile(rel_path=rel, abs_path=abs_path, preview=preview))

    return files


def load_project(project_root: Path) -> ProjectDataset:
    """
    Load the latest snapshot for a project into a structured dataset
    for the analyzer.

    Returned object:
      - root: Path to project root
      - snapshot_path: Path to snapshot JSON used
      - snapshot: raw snapshot dict
      - files: list[ProjectFile]
    """
    project_root = project_root.resolve()
    snap_path = _find_snapshot_file(project_root)
    snapshot = _load_snapshot(snap_path)
    files = _build_file_list(project_root, snapshot)

    return ProjectDataset(
        root=project_root,
        snapshot_path=snap_path,
        snapshot=snapshot,
        files=files,
    )
