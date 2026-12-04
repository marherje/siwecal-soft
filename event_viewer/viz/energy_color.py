"""
Energy -> colour mapping shared by the 3-D scene and the 2-D layer grid.

Plotly has no logarithmic colour axis, so the log scale is done by hand: the
traces are coloured by ``log10(E)`` and the colour bar gets one tick per power
of ten inside the range, labelled ``10^n`` (in MIP). Intermediate values (2, 5,
20...) are left out on purpose: next to powers of ten they read as exponents.

A log scale cannot show ``E <= 0`` (pedestal artefacts, see ``scene3d``). Those
hits are pinned to the bottom of the scale -- the smallest positive energy of
the event -- rather than dropped, so switching scales never changes *which* pads
are drawn, only their colour.
"""

from __future__ import annotations

import numpy as np

COLORBAR_TITLE = "E [MIP]"


class EnergyColor:
    """Colour range and value transform for one event's energies.

    ``color_clip`` only matters on the linear scale (lower end at 0 instead of
    the most negative hit); on the log scale the lower end is always the
    smallest positive energy.
    """

    def __init__(self, energy, color_clip: bool = True, log: bool = False):
        energy = np.asarray(energy, dtype=float)
        energy = energy[np.isfinite(energy)]
        self.log = bool(log)
        if self.log:
            positive = energy[energy > 0]
            hi = float(positive.max()) if positive.size else 1.0
            lo = float(positive.min()) if positive.size else hi / 10.0
            if hi <= lo:
                lo = hi / 10.0
            self._floor = lo
            self.cmin, self.cmax = float(np.log10(lo)), float(np.log10(hi))
        else:
            if color_clip:
                self.cmin = 0.0
                self.cmax = float(energy.max()) if energy.size else 1.0
            else:
                self.cmin = float(energy.min()) if energy.size else 0.0
                self.cmax = float(energy.max()) if energy.size else 1.0
            if self.cmax <= self.cmin:
                self.cmax = self.cmin + 1.0

    def transform(self, values):
        """The value the trace is coloured by (``NaN`` stays ``NaN``)."""
        values = np.asarray(values, dtype=float)
        if not self.log:
            return values
        # ``np.maximum`` propagates NaN, so empty 2-D cells stay unpainted.
        return np.log10(np.maximum(values, self._floor))

    def colorbar(self, **extra) -> dict:
        bar = dict(title=COLORBAR_TITLE, **extra)
        if self.log:
            vals, text = _log_ticks(self.cmin, self.cmax)
            bar.update(tickmode="array", tickvals=vals, ticktext=text)
        return bar


def _log_ticks(lo_exp: float, hi_exp: float):
    """``(tickvals, ticktext)``: one tick per power of ten in the range.

    When the range holds fewer than two decades, its ends are added too
    (labelled with their plain value), so the bar always has a scale.
    """
    eps = 1e-9
    exps = range(int(np.ceil(lo_exp - eps)), int(np.floor(hi_exp + eps)) + 1)
    vals = [float(e) for e in exps]
    text = [f"10<sup>{e}</sup>" for e in exps]
    if len(vals) < 2:
        ends = [(lo_exp, f"{10 ** lo_exp:.2g}"), (hi_exp, f"{10 ** hi_exp:.2g}")]
        ticks = sorted(set(zip(vals, text)) | set(ends))
        vals, text = [v for v, _ in ticks], [t for _, t in ticks]
    return vals, text
