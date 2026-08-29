"""
Output schema for the macro/government-policy agent.

Deliberately a soft, qualitative signal (not a number) - policy impact
on a sector is genuinely hard to quantify, and forcing it into a fake
precise score would create false confidence. This gets combined with
the fundamental score later using the weights in sectors.yaml.
"""

from pydantic import BaseModel, Field
from typing import Literal
from datetime import date


class MacroSignal(BaseModel):
    sector: str
    signal: Literal["strong_tailwind", "mild_tailwind", "neutral", "mild_headwind", "strong_headwind"]
    reasoning: str                      # short explanation, grounded in retrieved sources
    supporting_sources: list[str]       # doc titles/filenames the signal was grounded in - for auditability
    as_of_date: date

    def to_numeric(self) -> float:
        """Convert to a 0-1 scale for use in the composite scoring formula."""
        mapping = {
            "strong_tailwind": 1.0,
            "mild_tailwind": 0.75,
            "neutral": 0.5,
            "mild_headwind": 0.25,
            "strong_headwind": 0.0,
        }
        return mapping[self.signal]
