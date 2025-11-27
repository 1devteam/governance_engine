from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class TimelineEntry:
    """
    Compact snapshot of a single governance report.

    This is deliberately small and stable so you can:
    - Chart it later (files / findings over time)
    - Diff projects against each other
    - Feed it into other tools without re-parsing big reports
    """
    timestamp: str
    report_file: str
    total_files_scanned: int
    total_findings: int
    by_category: Dict[str, int]


def _parse_timestamp(ts: str, fallback_name: str) -> str:
    """
    Keep timestamps as strings, but try to normalise them so sorting works.

    If parsing fails, we just return the raw string. That way we never blow up
    because of one weird historical file.
    """
    if not ts:
        # e.g. report_2025-11-22T08-34-55.761884+00:00.json
        if fallback_name.startswith("report_") and fallback_name.endswith(".json"):
            return fallback_name[len("report_"):-len(".json")]
        return fallback_name
    return ts


def _load_report(path: Path) -> Optional[TimelineEntry]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        # Don't let one corrupt file kill your whole history.
        return None

    timestamp = _parse_timestamp(
        data.get("timestamp", ""), fallback_name=path.name
    )

    total_files = int(data.get("total_files_scanned", 0) or 0)
    total_findings = int(data.get("total_findings", 0) or 0)
    raw_by_cat: Dict[str, Any] = data.get("by_category") or {}

    # Normalise category counts to ints.
    by_category: Dict[str, int] = {}
    for k, v in raw_by_cat.items():
        try:
            by_category[k] = int(v)
        except Exception:
            # If something is weird, drop it instead of exploding.
            continue

    return TimelineEntry(
        timestamp=timestamp,
        report_file=path.name,
        total_files_scanned=total_files,
        total_findings=total_findings,
        by_category=by_category,
    )


def build_timeline(reports_dir: Path, limit: Optional[int] = None) -> Dict[str, Any]:
    """
    Read all historical governance reports and build an ordered timeline.

    - Only touches report_*.json (ignores latest.json and timeline.json)
    - Sorted oldest -> newest
    - Optional `limit` lets you slice to the N most recent entries
    """
    reports_dir = reports_dir.resolve()
    report_files: List[Path] = sorted(
        reports_dir.glob("report_*.json"),
        key=lambda p: p.name,
    )

    entries: List[TimelineEntry] = []
    for path in report_files:
        entry = _load_report(path)
        if entry is not None:
            entries.append(entry)

    # Sort by timestamp string; we try to keep them ISO-like so this works.
    entries.sort(key=lambda e: e.timestamp)

    if limit is not None and limit > 0:
        entries = entries[-limit:]

    return {
        "entries": [asdict(e) for e in entries],
    }


def update_timeline(project_root: Path, reports_dir: Path, limit: Optional[int] = None) -> Path:
    """
    Rebuild the timeline.json file for a project and return its path.

    Safe to call on every scan – it only walks docs/governance_reports.
    """
    project_root = project_root.resolve()
    reports_dir = reports_dir.resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)

    timeline = build_timeline(reports_dir, limit=limit)
    timeline["root"] = str(project_root)
    timeline["generated_at"] = datetime.utcnow().isoformat() + "Z"

    out_path = reports_dir / "timeline.json"
    out_path.write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    return out_path
