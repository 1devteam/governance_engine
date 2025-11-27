from __future__ import annotations

from .default_rules import RULES as DEFAULT_RULES

# Public rule registry used by the analyzer
RULES = list(DEFAULT_RULES)

__all__ = ["RULES"]
