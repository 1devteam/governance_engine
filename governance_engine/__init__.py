"""
governance_engine
------------------
Snapshot-aware governance / compliance scanner.

Public API:
- GovernanceCore  (governance_engine.engine.core)
- RULES           (governance_engine.rules.default_rules)
"""

from .engine.core import GovernanceCore  # noqa: F401
