from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from .policy import GovernancePolicy


# ---- Default ignore patterns -------------------------------------------------

DEFAULT_IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".tox",
    "dist",
    "build",
    "coverage",
    "htmlcov",
    ".coverage",
    ".venv",
    "venv",
    "env",
    ".env",
    "node_modules",
    "snapshots",  # snapshot metadata dirs (e.g. docs/snapshots)
}

DEFAULT_IGNORE_FILES = {
    ".DS_Store",
    "Thumbs.db",
}


@dataclass(frozen=True)
class PathFilter:
    """
    Immutable view over all ignore/exclude rules.

    This is derived from a GovernancePolicy (if provided) plus defaults.
    """

    ignore_dirs: frozenset[str]
    ignore_files: frozenset[str]
    include_extensions: Optional[frozenset[str]]
    max_file_size_bytes: Optional[int]

    @classmethod
    def from_policy(cls, policy: Optional[GovernancePolicy]) -> "PathFilter":
        if policy is None:
            # Defaults only
            ignore_dirs = DEFAULT_IGNORE_DIRS
            ignore_files = DEFAULT_IGNORE_FILES
            include_ext: Optional[set[str]] = None
            max_bytes: Optional[int] = None
        else:
            ignore_dirs = set(DEFAULT_IGNORE_DIRS)
            ignore_dirs.update(policy.ignore_dirs)

            ignore_files = set(DEFAULT_IGNORE_FILES)
            ignore_files.update(policy.ignore_files)

            include_ext = (
                set(policy.include_extensions) if policy.include_extensions else None
            )

            max_bytes = (
                policy.max_file_size_kb * 1024
                if policy.max_file_size_kb is not None
                else None
            )

        return cls(
            ignore_dirs=frozenset(ignore_dirs),
            ignore_files=frozenset(ignore_files),
            include_extensions=frozenset(include_ext) if include_ext else None,
            max_file_size_bytes=max_bytes,
        )

    def is_dir_ignored(self, path: Path) -> bool:
        # Check each path component against ignore_dirs
        for part in path.parts:
            if part in self.ignore_dirs:
                return True
        return False

    def is_file_ignored(self, path: Path) -> bool:
        name = path.name
        if name in self.ignore_files:
            return True

        if self.include_extensions is not None:
            # Only include specific extensions when configured
            suffix = path.suffix.lower()
            if suffix and suffix not in self.include_extensions:
                return True

        return False

    def is_too_large(self, path: Path) -> bool:
        if self.max_file_size_bytes is None:
            return False
        try:
            size = path.stat().st_size
        except (FileNotFoundError, OSError):
            return True  # treat as not-readable
        return size > self.max_file_size_bytes


# ---- Public helpers ----------------------------------------------------------


def is_excluded(
    path: Path,
    root: Optional[Path] = None,
    policy: Optional[GovernancePolicy] = None,
) -> bool:
    """
    Return True if this path should be excluded from analysis.

    - Uses root to compute relative dirs (for dir-level ignores).
    - Uses policy + defaults for directories, files, extensions, size.
    - Safe to call with just `path`; other args are optional.
    """
    pf = PathFilter.from_policy(policy)

    # Normalize root for relative decisions
    if root is None:
        root = Path.cwd()

    try:
        rel = path.relative_to(root)
    except ValueError:
        # Path outside root: still apply basic file/dir rules
        rel = path

    # Directory checks
    if rel.is_dir():
        return pf.is_dir_ignored(rel)

    # File-level checks
    if pf.is_dir_ignored(rel.parent):
        return True

    if pf.is_file_ignored(rel):
        return True

    if pf.is_too_large(path):
        return True

    return False


def iter_files(
    root: Path,
    policy: Optional[GovernancePolicy] = None,
) -> Iterable[Path]:
    """
    Walk the tree under root, yielding files that are not excluded.

    This is the canonical way for loader / analyzers to traverse a project.
    """
    pf = PathFilter.from_policy(policy)

    for dirpath, dirnames, filenames in os.walk(root):
        dir_path = Path(dirpath)

        # Prune ignored dirs in-place for os.walk
        dirnames[:] = [
            d for d in dirnames if not pf.is_dir_ignored(dir_path / d)
        ]

        for fname in filenames:
            fpath = dir_path / fname
            if pf.is_file_ignored(fpath.relative_to(root)):
                continue
            if pf.is_too_large(fpath):
                continue
            yield fpath


def safe_read(
    path: Path,
    max_bytes: Optional[int] = None,
    encoding: str = "utf-8",
) -> Optional[str]:
    """
    Best-effort safe file read.

    - Respects the given max_bytes cap if provided.
    - If max_bytes is None, no additional cap is enforced (policy may still cap).
    - Returns None on any IO/decoding error.
    """
    try:
        if max_bytes is not None:
            with open(path, "rb") as f:
                buf = f.read(max_bytes)
            # Try to decode what we got
            return buf.decode(encoding, errors="replace")

        # No explicit cap: stream decode
        with open(path, "rb") as f:
            data = f.read()
        return data.decode(encoding, errors="replace")
    except (FileNotFoundError, IsADirectoryError, PermissionError, OSError, UnicodeError):
        return None
