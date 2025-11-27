# Governance Engine · Architecture

This document explains the structure and flow of the `governance_engine`
package so it can be integrated, extended, or audited without guesswork.

---

## 1. High-Level Flow

1. **Caller** invokes `gov --project <path>`.
2. **CLI** (`governance_engine.cli.main`) parses the project path and instantiates
   `GovernanceCore`.
3. **Core** (`governance_engine.engine.core`):
   - Loads a dataset for the target project via `loader.load_project`.
   - Calls `analyzer.analyze_project(dataset)`.
   - Writes the resulting report to:
     - `docs/governance_reports/report_<timestamp>.json`
     - `docs/governance_reports/latest.json`
     - and updates `docs/governance_reports/timeline.json`.

4. **Analyzer** (`governance_engine.engine.analyzer`):
   - Builds a `GovernancePolicy` for the project (from `.govmesh.yml` or defaults).
   - Walks the filesystem using `utils.pathing.iter_files`.
   - Runs registered rules from `governance_engine.rules.RULES`.
   - Aggregates findings and returns a serializable report dict.

5. **Rules** (`governance_engine.rules.default_rules`):
   - `rule_missing_governance_policy` — checks for `GOVERNANCE.md`.
   - `rule_basic_secret_scan` — regex-based secret detection driven by policy.

---

## 2. Package Layout

- `governance_engine/`
  - `__init__.py` — public package exports.
  - `cli/`
    - `main.py` — `gov` entrypoint (`gov --project ...`).
    - `fleet.py` — fleet summary entrypoint
      (`python -m governance_engine.cli.fleet ...`).
  - `engine/`
    - `core.py` — `GovernanceCore`, main orchestration.
    - `analyzer.py` — policy + rules + aggregation.
    - `findings.py` — `GovernanceFinding` dataclass.
    - `loader.py` — project dataset loader and snapshot integration.
  - `rules/`
    - `default_rules.py` — built-in ruleset and `RULES` registry.
    - `__init__.py` — exposes `RULES`.
  - `utils/`
    - `policy.py` — `GovernancePolicy`, YAML policy loading and merging.
    - `pathing.py` — file walking, ignore logic, size limits, `safe_read`.

- `docs/`
  - `ARCHITECTURE.md` (this document)
  - `REFRACTOR_ROADMAP.md` — stability-first milestones.
  - `USAGE.md` — quick integration guide.

- Project-level:
  - `GOVERNANCE.md` — governance charter.
  - `.govmesh.yml` — project policy-as-code.
  - `pyproject.toml` — package metadata and `gov` console script.
  - `tests/` — test scaffolding.

---

## 3. Dataset & Policy Model

### Dataset

`loader.load_project` returns a dict-shaped dataset, at minimum:

```python
{
    "root": Path,        # project root
    "files": [...],      # raw file list / metadata
    "snapshot": {...},   # optional snapshot_engine payload
    # other fields may be added over time
}

