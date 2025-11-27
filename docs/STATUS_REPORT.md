# Governance Engine · Status Report

This document captures the current state of the `governance_engine` project.

_Last updated: v1.0.0 baseline_

---

## 1. What Works Today

- `gov --project <path>`:
  - Scans projects and writes:
    - `docs/governance_reports/report_<timestamp>.json`
    - `docs/governance_reports/latest.json`
    - `docs/governance_reports/timeline.json`
  - Stable across:
    - `governance_engine`
    - `omnipath`
    - `syntara_os`
    - `mcp_node`

- Rules:
  - `rule_missing_governance_policy`
    - Warns if `GOVERNANCE.md` is missing at project root.
  - `rule_basic_secret_scan`
    - Regex-based secret detection using `GovernancePolicy.secrets`.
    - Skips `.govmesh.yml` and `governance_policy.yml` to avoid self-matching.

- Policy-as-code:
  - `.govmesh.yml` present in all four projects.
  - Engine loads policy via `GovernancePolicy.from_root`.

- Governance:
  - `GOVERNANCE.md` present in `governance_engine` and copied into other projects.
  - Engine self-scans (`gov --project .`) with zero findings in the clean baseline.

- Fleet view:
  - `python -m governance_engine.cli.fleet ...` summarizes:
    - status (`ok` / `warn` / `fail` / `unknown`)
    - files scanned
    - findings
    - categories
  - Global script `~/utils/govmesh_fleet.sh`:
    - prints table
    - writes `~/utils/reports/govmesh_fleet.json`

---

## 2. Current Posture (v1.0.0 Baseline)

At the time of the v1.0.0 tag:

- All four projects scan as `ok` via fleet view.
- No `internal` category findings (no rule errors).
- No `secrets` findings after excluding pattern config files.
- `GOVERNANCE.md` + `.govmesh.yml` in each project ensure:
  - explicit governance charter
  - explicit policy definitions

This is considered the stable baseline from which further features will be built.

---

## 3. Known Limitations

- Distribution:
  - Not yet published on PyPI.
  - Assumes a pre-existing virtualenv and local install (`pip install -e .`).

- UX:
  - No `gov init` to scaffold policy + governance files.
  - No non-technical HTML/PDF summary command.

- Compliance mapping:
  - No explicit mapping from rules to SOC2/PCI-DSS/etc.
  - No hosted story; designed for local/CI use.

---

## 4. Next Steps (Short Term)

- Implement `gov init` to:
  - Create starter `GOVERNANCE.md`.
  - Create starter `.govmesh.yml`.
  - Optionally suggest a CI workflow snippet.

- Enhance timeline format and document it for consumption by external tools.

- Add a `gov summary --project .` mode that prints a one-page, manager-friendly
  summary based on `latest.json` and `timeline.json`.

These steps move the project from "internal tool with strong core" toward
being usable by teams without direct involvement from the original author.
