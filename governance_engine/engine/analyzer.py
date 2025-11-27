from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List

from ..utils.policy import GovernancePolicy
from ..utils.pathing import iter_files
from .findings import GovernanceFinding
from .loader import ProjectDataset  # kept for now if other code imports it
from ..rules import RULES


def _collect_files(root: Path, policy: GovernancePolicy) -> Iterable[Path]:
    """
    Use the shared pathing.iter_files to walk the project.

    This keeps all ignore/size/extension logic in one place.
    """
    return iter_files(root, policy=policy)


def _run_rules(
    dataset: Dict[str, Any],
    policy: GovernancePolicy,
    files: Iterable[Path],
) -> List[GovernanceFinding]:
    """
    Execute all registered rules against the project.

    Rules are pure functions taking (dataset, policy, files) and returning
    a list of GovernanceFinding instances.
    """
    findings: List[GovernanceFinding] = []

    file_list = list(files)

    for rule in RULES:
        try:
            result = rule(dataset=dataset, policy=policy, files=file_list)
        except Exception as exc:  # pragma: no cover - defensive
            findings.append(
                GovernanceFinding(
                    id="rule_error",
                    category="internal",
                    severity="error",
                    file=None,
                    detail=f"Rule {getattr(rule, '__name__', str(rule))} raised: {exc}",
                )
            )
            continue

        if not result:
            continue
        findings.extend(result)

    return findings


def _summarize_findings(findings: List[GovernanceFinding]) -> Dict[str, int]:
    """
    Aggregate findings per category for high-level reporting.
    """
    by_category: Dict[str, int] = {}
    for f in findings:
        by_category[f.category] = by_category.get(f.category, 0) + 1
    return by_category


def analyze_project(dataset: Dict[str, Any]) -> Dict[str, Any]:
    """
    Main analysis entrypoint used by GovernanceCore.

    NOTE: `dataset` is a dict as returned by loader.load_project(), not an object.
    Expected shape (at minimum):

        {
            "root": Path | str,
            "files": [...],
            "snapshot": ...,
            ...
        }
    """
    # Normalize project root to a Path
    root = Path(dataset["root"]).resolve()

    # Load policy for this project (from .govmesh.yml / governance_policy.yml or defaults)
    policy = GovernancePolicy.from_root(root)

    # Collect candidate files under root according to policy
    files = list(_collect_files(root, policy))

    # Execute rules
    findings = _run_rules(dataset=dataset, policy=policy, files=files)

    # Serialize findings
    findings_payload: List[Dict[str, Any]] = [f.to_dict() for f in findings]

    # Build final report payload
    report: Dict[str, Any] = {
        "project_root": str(root),
        "total_files_scanned": len(files),
        "total_findings": len(findings),
        "by_category": _summarize_findings(findings),
        "findings": findings_payload,
        "policy": {
            "version": policy.version,
            "ignore_dirs": policy.ignore_dirs,
            "ignore_files": policy.ignore_files,
            "include_extensions": policy.include_extensions,
            "max_file_size_kb": policy.max_file_size_kb,
        },
    }

    return report
