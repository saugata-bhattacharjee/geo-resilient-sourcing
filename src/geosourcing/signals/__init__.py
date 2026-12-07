"""Risk signals: the plug-in point for live data such as the n8n Risk Control Tower.

A `SignalProvider` returns `RiskSignal` rows. `apply_signals` turns the active
ones into higher disruption probabilities. To connect a new source, write a
provider class with a `fetch()` method; nothing in the engine changes.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import numpy as np

from geosourcing.contracts import RiskSignal
from geosourcing.model import ModelInputs


class SignalProvider(Protocol):
    name: str

    def fetch(self) -> list[RiskSignal]: ...


class FileDropProvider:
    """Reads every *.json file in a folder. Each file holds a list of signals.

    An n8n workflow can write such a file with its "Write Binary File" or
    "Convert to File" node, in the format of data/signals/example_signals.json.
    """

    name = "file_drop"

    def __init__(self, folder: str | Path):
        self.folder = Path(folder)

    def fetch(self) -> list[RiskSignal]:
        signals: list[RiskSignal] = []
        for path in sorted(self.folder.glob("*.json")):
            rows = json.loads(path.read_text(encoding="utf-8"))
            signals.extend(RiskSignal.model_validate(r) for r in rows)
        return signals


def apply_signals(
    m: ModelInputs,
    signals: list[RiskSignal],
    at: datetime | None = None,
    weight: float = 0.5,
) -> ModelInputs:
    """Raise each country's cutoff probability for its active signals.

    For every active signal: p_new = 1 - (1 - p) * (1 - severity * confidence * weight)
    The rule only ever increases p, and several signals combine like
    independent extra chances of a cutoff. `weight` (0 to 1) says how much a
    signal is trusted compared with the base assumption.
    """
    at = at or datetime.now(UTC)
    p = m.p.copy()
    for s in signals:
        if s.country not in m.codes or not s.is_active(at):
            continue
        i = m.codes.index(s.country)
        p[i] = 1 - (1 - p[i]) * (1 - s.severity * s.confidence * weight)
    return m.with_values(p=np.clip(p, 0, 1))
