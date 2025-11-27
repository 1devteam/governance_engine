from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List

from ..utils.policy import GovernancePolicy, SecretPattern
from ..utils.pathing import safe_read
from ..engine.findings import GovernanceFinding

# Config files that define patterns and policy.
# These should NOT be scanned for secrets themselves.
CONFIG_SECRET_FILES = {".govmesh.yml", "governance_policy.yml"}


def _root_from_dataset(dataset: Dict[str, Any]) -> Path:
    """
    Normalizes the project root from the dataset dict.
    """
    root = dataset.get("root")
    if isinstance(root, Path):
        return root.resolve()
    return Path(str(root)).resolve()


def rule_missing_governance_policy(
    dataset: Dict[str, Any],
    policy: GovernancePolicy,
    files: Iterable[Path],
) -> List[GovernanceFinding]:
    """
    Warn if the project has no GOVERNANCE file at its root.

    We keep this deliberately simple and opinionated:
    - Look for GOVERNANCE.md (case variants allowed).
    - If not found, emit a single 'governance' category warning.
    """
    root = _root_from_dataset(dataset)

    candidates = [
        root / "GOVERNANCE.md",
        root / "Governance.md",
        root / "governance.md",
    ]

    for path in candidates:
        if path.is_file():
            return []

    return [
        GovernanceFinding(
            id="missing_governance_policy",
            category="governance",
            severity="warn",
            file=None,
            detail=(
                "No GOVERNANCE.md file found at project root. "
                "Add one to declare how this project is operated and changed."
            ),
        )
    ]


def _scan_file_for_secrets(
    path: Path,
    patterns: List[SecretPattern],
) -> List[GovernanceFinding]:
    """
    Scan a single file for configured secret patterns.

    - Uses safe_read to avoid binary / huge files.
    - Emits at most one finding per pattern per file.
    """
    findings: List[GovernanceFinding] = []

    if not patterns:
        return findings

    text = safe_read(path)
    if text is None:
        return findings

    for pattern in patterns:
        regex = pattern.compiled()
        match = regex.search(text)
        if not match:
            continue

        findings.append(
            GovernanceFinding(
                id=f"secret_{pattern.name}",
                category="secrets",
                severity="error",
                file=str(path),
                detail=f"Secret pattern '{pattern.name}' matched in file.",
            )
        )

    return findings


def rule_basic_secret_scan(
    dataset: Dict[str, Any],
    policy: GovernancePolicy,
    files: Iterable[Path],
) -> List[GovernanceFinding]:
    """
    Basic secret detection based on GovernancePolicy.secrets.

    This is intentionally conservative:
    - Only runs against the pre-filtered 'files' iterable from analyzer.
    - Uses regex patterns defined in policy.secrets.
    """
    if not policy.secrets:
        return []

    findings: List[GovernanceFinding] = []

    for path in files:
        # Skip policy/config files that define the patterns themselves.
        if path.name in CONFIG_SECRET_FILES:
            continue
        findings.extend(_scan_file_for_secrets(path, policy.secrets))

    return findings


# Exported rule registry for the engine
RULES: List = [
    rule_missing_governance_policy,
    rule_basic_secret_scan,
]
