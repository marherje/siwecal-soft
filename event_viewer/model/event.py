"""
A single reconstructed event: its per-hit arrays plus its per-event metrics.

This is a plain data container produced by :class:`EventDataset`; the visualisers
consume it directly. ``z`` is filled from the hit's slab via the detector model,
so the event already carries physical 3-D positions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

import numpy as np


@dataclass
class Event:
    """Per-hit arrays (all aligned, length = number of hit channels) + metrics."""

    index: int                       # tree entry index
    x: np.ndarray                    # hit x [mm]
    y: np.ndarray                    # hit y [mm]
    z: np.ndarray                    # hit z [mm] (from slab)
    slab: np.ndarray                 # hit layer index
    chip: np.ndarray
    chan: np.ndarray
    energy: np.ndarray               # hit energy [MIP]
    hg: np.ndarray                   # high-gain ADC
    lg: np.ndarray                   # low-gain ADC
    metrics: Dict[str, float] = field(default_factory=dict)
    # Every per-hit branch of the file, keyed by branch name and aligned with the
    # arrays above -- ``hit_energy``/``hit_x`` again, but also whatever else the
    # file carries (``hit_w_energy``, ``hit_X0``, the one-class residuals
    # ``dlhit_*`` of a ``*_dlhit.valcache.root``). The named fields stay because
    # the visualisers need geometry and energy by name; this is what the per-hit
    # *filters* select variables from. Empty for a pseudo-event (an accumulation).
    hits: Dict[str, np.ndarray] = field(default_factory=dict)
    # Reconstructed ACTSTracks, [{"points": [(x,y,z), ...], "chi2", "ndf"}, ...].
    # Empty when the reader has no tracks for this event (or at all).
    tracks: List[dict] = field(default_factory=list)

    @property
    def n_hits(self) -> int:
        return int(self.x.size)

    def hit_frame(self, columns=None):
        """One row per hit, one column per per-hit branch, as a DataFrame.

        Only branches actually aligned with the hits are kept: a file whose
        per-hit blocks have different multiplicities (a ``dlhit_*`` block written
        for a different hit collection, say) would otherwise pair a cut with the
        wrong hits, which is worse than not offering the variable at all.
        """
        import pandas as pd

        n = self.n_hits
        names = list(self.hits) if columns is None else \
            [c for c in columns if c in self.hits]
        data = {name: np.asarray(self.hits[name], dtype=float)
                for name in names
                if np.asarray(self.hits[name]).size == n}
        return pd.DataFrame(data, index=np.arange(n))
