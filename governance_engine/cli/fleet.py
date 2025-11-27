from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ProjectSummary:
    name: str
    root: str
    status: str              # ok | warn | fail | unknown
    total_files_scanned: Optional[int]
    total_findings: Optional[int]
    by_category: Dict[str, int]
    timeline_runs: Optional[int]


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text)
    except Exception:
        return None


def _classify_status(report: Optional[Dict[str, Any]]) -> str:
    """
    Extremely simple status classifier:

    - unknown: no report
    - ok: no findings
    - fail: any finding with severity == "error"
    - warn: findings exist but no "error" severity
    """
    if report is None:
        return "unknown"

    findings = report.get("findings") or []
    if not findings:
        return "ok"

    severities = {str(f.get("severity", "")).lower() for f in findings}
    if "error" in severities:
        return "fail"

    return "warn"


@dataclass
class ProjectSummary:
    name: str
    root: str
    status: str              # ok | warn | fail | unknown
    total_files_scanned: Optional[int]
    total_findings: Optional[int]
    by_category: Dict[str, int]
    timeline_runs: Optional[int]


def summarize_project(root: Path) -> ProjectSummary:
    root = root.resolve()
    name = root.name

    reports_dir = root / "docs" / "governance_reports"
    latest_path = reports_dir / "latest.json"
    timeline_path = reports_dir / "timeline.json"

    latest = _load_json(latest_path)
    timeline = _load_json(timeline_path)

    status = _classify_status(latest)

    total_files_scanned: Optional[int] = None
    total_findings: Optional[int] = None
    by_category: Dict[str, int] = {}

    if latest is not None:
        total_files_scanned = latest.get("total_files_scanned")
        total_findings = latest.get("total_findings")
        by_category = latest.get("by_category") or {}

    timeline_runs: Optional[int] = None
    if isinstance(timeline, dict):
        runs = timeline.get("runs")
        if isinstance(runs, list):
            timeline_runs = len(runs)

    return ProjectSummary(
        name=name,
        root=str(root),
        status=status,
        total_files_scanned=total_files_scanned,
        total_findings=total_findings,
        by_category=by_category,
        timeline_runs=timeline_runs,
    )


def _print_table(summaries: List[ProjectSummary]) -> None:
    if not summaries:
        print("No projects provided.")
        return

    # Compute column widths
    name_w = max(len("Project"), max(len(s.name) for s in summaries))
    status_w = max(len("Status"), max(len(s.status) for s in summaries))
    files_w = len("Files")
    findings_w = len("Findings")

    # Header
    header = (
        f"{'Project'.ljust(name_w)}  "
        f"{'Status'.ljust(status_w)}  "
        f"{'Files'.rjust(files_w)}  "
        f"{'Findings'.rjust(findings_w)}  "
        f"Categories"
    )
    print(header)
    print("-" * len(header))

    for s in summaries:
        files_str = "" if s.total_files_scanned is None else str(s.total_files_scanned)
        findings_str = "" if s.total_findings is None else str(s.total_findings)
        cats_str = ", ".join(f"{k}:{v}" for k, v in s.by_category.items()) or "-"

        line = (
            f"{s.name.ljust(name_w)}  "
            f"{s.status.ljust(status_w)}  "
            f"{files_str.rjust(files_w)}  "
            f"{findings_str.rjust(findings_w)}  "
            f"{cats_str}"
        )
        print(line)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Governance fleet summary across multiple projects."
    )
    parser.add_argument(
        "projects",
        nargs="+",
        help="Paths to project roots to summarize.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON instead of a table.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)

    roots = [Path(p).expanduser() for p in args.projects]
    summaries = [summarize_project(r) for r in roots]

    if args.json:
        payload = {
            "projects": [asdict(s) for s in summaries],
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return

    _print_table(summaries)


if __name__ == "__main__":
    main()
