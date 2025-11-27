from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any


@dataclass
class GovernanceFinding:
    """
    Normalised governance/compliance issue.

    id:        Stable identifier (e.g. "missing_governance_policy").
    category:  High-level bucket ("governance", "secrets", "logging", ...).
    severity:  "info" | "warn" | "error".
    file:      Optional relative path within the project.
    detail:    Human-readable explanation.
    """

    id: str
    category: str
    severity: str
    file: Optional[str]
    detail: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
