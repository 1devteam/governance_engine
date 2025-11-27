#!/usr/bin/env python3
"""
Governance Engine Core

Thin orchestration layer:

- Accepts a project root
- Calls the analyzer with a minimal dataset: {"root": "<path>"}
- Writes:
    - docs/governance_reports/report_<timestamp>.json
    - docs/governance_reports/latest.json
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Union

from .analyzer import analyze_project


class GovernanceCore:
    def __init__(self, project_root: Union[str, Path]):
        self.project_root = Path(project_root).resolve()

    def run(self) -> Path:
        """
        Build a minimal dataset for the analyzer and write out reports.
        """
        dataset = {"root": str(self.project_root)}

        results = analyze_project(dataset)

        reports_dir = self.project_root / "docs" / "governance_reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        # Use analyzer's timestamp if present; otherwise generate one.
        ts = results.get("timestamp") or datetime.now(timezone.utc).isoformat()
        filename = f"report_{ts}.json"

        outfile = reports_dir / filename
        payload = json.dumps(results, indent=2)

        # Versioned report
        outfile.write_text(payload, encoding="utf-8")

        # Latest pointer
        latest = reports_dir / "latest.json"
        latest.write_text(payload, encoding="utf-8")

        return outfile
