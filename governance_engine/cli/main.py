from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ..engine.core import GovernanceCore
from ..engine.timeline import build_timeline, update_timeline


def _print_scan_summary(report_path: Path) -> Dict[str, Any]:
    """
    Print a short summary of the latest scan and return the parsed report dict.
    """
    try:
        data: Dict[str, Any] = json.loads(report_path.read_text(encoding="utf-8"))
    except Exception:
        # Report exists but we don't trust its contents enough to summarise.
        print(f"📄 Report Written: {report_path}")
        return {}

    total_files = data.get("total_files_scanned", "N/A")
    total_findings = data.get("total_findings", "N/A")
    by_category = data.get("by_category") or {}

    print(f"📄 Report Written: {report_path}")
    print(f"🗂 Total Files Scanned: {total_files}")
    print(f"⚠️  Total Findings: {total_findings}")

    if by_category:
        cats = ", ".join(f"{k}: {v}" for k, v in by_category.items())
        print(f"📚 By Category: {cats}")

    return data


def _print_timeline(project_root: Path, reports_dir: Path, limit: int) -> None:
    """
    Display historical governance runs for a single project.
    """
    timeline = build_timeline(reports_dir, limit=limit)
    entries: List[Dict[str, Any]] = timeline.get("entries") or []

    print("📊 Governance Timeline")
    print(f"📂 Project: {project_root}")
    print(f"📁 Reports dir: {reports_dir}")
    print()

    if not entries:
        print("ℹ️  No historical governance reports found yet.")
        print("    Run a scan first with: gov --project /path/to/project")
        return

    for entry in entries:
        ts = entry.get("timestamp", "?")
        total_files = entry.get("total_files_scanned", 0)
        total_findings = entry.get("total_findings", 0)
        by_category = entry.get("by_category") or {}

        cats = ", ".join(f"{k}: {v}" for k, v in by_category.items()) or "none"
        print(f"• {ts}")
        print(f"    files={total_files}, findings={total_findings}, categories={cats}")
    print()


def _compute_delta(
    prev: Dict[str, Any],
    latest: Dict[str, Any],
) -> Tuple[int, int, Dict[str, Tuple[int, int]]]:
    """
    Compute drift between two timeline entries.

    Returns:
        (prev_total, latest_total, category_deltas)

    where category_deltas is:
        {category: (prev_count, latest_count)}
    """
    prev_total = int(prev.get("total_findings", 0) or 0)
    latest_total = int(latest.get("total_findings", 0) or 0)

    prev_cat_raw = prev.get("by_category") or {}
    latest_cat_raw = latest.get("by_category") or {}

    all_keys = set(prev_cat_raw.keys()) | set(latest_cat_raw.keys())
    cat_deltas: Dict[str, Tuple[int, int]] = {}

    for k in sorted(all_keys):
        p = int(prev_cat_raw.get(k, 0) or 0)
        l = int(latest_cat_raw.get(k, 0) or 0)
        cat_deltas[k] = (p, l)

    return prev_total, latest_total, cat_deltas


def _print_delta_summary(reports_dir: Path) -> None:
    """
    Print a short "drift since last run" summary based on reports on disk.
    """
    reports_dir = reports_dir.resolve()
    timeline = build_timeline(reports_dir, limit=None)
    entries: List[Dict[str, Any]] = timeline.get("entries") or []

    if len(entries) < 2:
        print("📈 Drift vs previous run: first recorded run (no prior history).")
        return

    prev = entries[-2]
    latest = entries[-1]

    prev_total, latest_total, cat_deltas = _compute_delta(prev, latest)

    # If nothing changed at all, keep it explicit.
    if prev_total == latest_total and all(p == l for p, l in cat_deltas.values()):
        print("📈 Drift vs previous run: no change.")
        return

    diff_total = latest_total - prev_total
    sign = "+" if diff_total > 0 else ""
    print(
        f"📈 Drift vs previous run: total findings {prev_total} → {latest_total} ({sign}{diff_total})"
    )

    lines: List[str] = []
    for cat, (p, l) in cat_deltas.items():
        if p == l:
            continue
        d = l - p
        s = "+" if d > 0 else ""
        lines.append(f"{cat}: {p}→{l} ({s}{d})")

    if lines:
        print("   By category:")
        for line in lines:
            print(f"   • {line}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="gov",
        description="Governance Engine — project governance and secrets scanner.",
    )
    parser.add_argument(
        "--project",
        required=True,
        help="Path to the project root to scan (e.g. ~/projects/omnipath).",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--timeline",
        action="store_true",
        help="Show historical governance timeline instead of running a new scan.",
    )
    mode.add_argument(
        "--scan-only",
        action="store_true",
        help="Run a new scan but skip updating timeline.json.",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="When using --timeline, number of most recent reports to show (default: 10).",
    )

    args = parser.parse_args()

    project_root = Path(args.project).expanduser().resolve()
    reports_dir = project_root / "docs" / "governance_reports"

    if args.timeline:
        _print_timeline(project_root, reports_dir, limit=args.limit)
        return

    # Normal scan path.
    print("🔍 Governance Scan Started")
    print(f"📂 Project: {project_root}")
    print()

    core = GovernanceCore(project_root)
    report_path = core.run()

    _print_scan_summary(report_path)

    if not args.scan_only:
        try:
            timeline_path = update_timeline(project_root, reports_dir)
            print(f"🧭 Timeline updated: {timeline_path}")
            # After timeline is updated, show drift vs previous run.
            _print_delta_summary(reports_dir)
        except Exception as exc:
            # Timeline is a convenience; it should never block a scan.
            print(f"⚠️  Timeline update failed: {exc}")

    print("👍 All done.")


if __name__ == "__main__":
    main()
