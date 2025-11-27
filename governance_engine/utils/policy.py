from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]


DEFAULT_POLICY_VERSION = "1.0"


@dataclass
class SecretPattern:
    name: str
    regex: str

    def compiled(self) -> re.Pattern[str]:
        return re.compile(self.regex, re.IGNORECASE)


@dataclass
class GovernancePolicy:
    """
    Runtime configuration for how a project is scanned.

    Values here are merged with defaults and can be overridden via a YAML file
    at project root (e.g. `.govmesh.yml` or `governance_policy.yml`).
    """

    version: str = DEFAULT_POLICY_VERSION

    # Directories to ignore (added on top of engine defaults)
    ignore_dirs: List[str] = field(default_factory=list)

    # Filenames to ignore (added on top of engine defaults)
    ignore_files: List[str] = field(default_factory=list)

    # If non-empty, only files with these extensions (lowercase, with dot) are included.
    # Example: [".py", ".js", ".ts", ".yaml", ".yml"]
    include_extensions: List[str] = field(default_factory=list)

    # Max file size to consider, in kilobytes. None = no cap.
    max_file_size_kb: Optional[int] = 256

    # Secret patterns (used by secret rules)
    secrets: List[SecretPattern] = field(default_factory=list)

    # Raw underlying config (for debugging / future expansion)
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def default(cls) -> "GovernancePolicy":
        """
        Built-in default policy: tuned for typical Python/JS repos.
        """
        defaults = {
            "version": DEFAULT_POLICY_VERSION,
            "ignore_dirs": [],
            "ignore_files": [],
            "include_extensions": [
                ".py",
                ".pyi",
                ".txt",
                ".md",
                ".rst",
                ".cfg",
                ".ini",
                ".toml",
                ".yaml",
                ".yml",
                ".json",
                ".js",
                ".ts",
            ],
            "max_file_size_kb": 256,
            "secrets": [
                {
                    "name": "generic_api_key",
                    "regex": r"(api[_-]?key\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"])",
                },
                {
                    "name": "aws_access_key",
                    "regex": r"AKIA[0-9A-Z]{16}",
                },
                {
                    "name": "password_assign",
                    "regex": r"password\s*[:=]\s*['\"][^'\" ]+['\"]",
                },
            ],
        }
        return cls.from_dict(defaults)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GovernancePolicy":
        version = str(data.get("version") or DEFAULT_POLICY_VERSION)

        ignore_dirs = list(data.get("ignore_dirs") or [])
        ignore_files = list(data.get("ignore_files") or [])
        include_extensions = [ext.lower() for ext in (data.get("include_extensions") or [])]

        max_kb_raw = data.get("max_file_size_kb", 256)
        max_file_size_kb: Optional[int]
        if max_kb_raw is None:
            max_file_size_kb = None
        else:
            try:
                max_file_size_kb = int(max_kb_raw)
            except (TypeError, ValueError):
                max_file_size_kb = 256

        secrets_raw = data.get("secrets") or []
        secrets: List[SecretPattern] = []
        for item in secrets_raw:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "unnamed")
            regex = str(item.get("regex") or "")
            if not regex:
                continue
            secrets.append(SecretPattern(name=name, regex=regex))

        return cls(
            version=version,
            ignore_dirs=ignore_dirs,
            ignore_files=ignore_files,
            include_extensions=include_extensions,
            max_file_size_kb=max_file_size_kb,
            secrets=secrets,
            raw=data,
        )

    @classmethod
    def from_root(cls, root: Path) -> "GovernancePolicy":
        """
        Load policy from the given project root if present.

        - Searches for: `.govmesh.yml`, `governance_policy.yml`
        - If no file or YAML support is missing, returns the default policy.
        """
        root = root.resolve()

        candidates = [
            root / ".govmesh.yml",
            root / "governance_policy.yml",
        ]

        policy_file: Optional[Path] = None
        for candidate in candidates:
            if candidate.is_file():
                policy_file = candidate
                break

        if policy_file is None or yaml is None:
            # No config / no yaml library → default policy
            return cls.default()

        try:
            text = policy_file.read_text(encoding="utf-8")
        except OSError:
            return cls.default()

        try:
            data = yaml.safe_load(text) or {}
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}

        # Merge file over defaults
        base = cls.default()
        override = cls.from_dict(data)

        # Basic override semantics: list fields fully replaced, scalars overwritten.
        version = override.version or base.version

        ignore_dirs = base.ignore_dirs + override.ignore_dirs
        ignore_files = base.ignore_files + override.ignore_files

        include_extensions = (
            override.include_extensions or base.include_extensions
        )

        max_file_size_kb = (
            override.max_file_size_kb
            if override.max_file_size_kb is not None
            else base.max_file_size_kb
        )

        secrets = base.secrets + override.secrets

        raw = dict(base.raw)
        raw.update(override.raw)

        return cls(
            version=version,
            ignore_dirs=ignore_dirs,
            ignore_files=ignore_files,
            include_extensions=include_extensions,
            max_file_size_kb=max_file_size_kb,
            secrets=secrets,
            raw=raw,
        )
