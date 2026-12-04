"""Event viewer: per-hit filters and the log energy colour scale.

A percentile hit cut must resolve against the file-level reference sample, not against the event it filters (or the
selection would shift under the Next button); a hit branch not aligned with the event's hits must not be offered as a
filter variable; the log colour scale must keep the hits with E <= 0 instead of dropping them.
"""
import numpy as np
import pandas as pd

from event_viewer.analysis.cuts import Cut, CutModel
from event_viewer.model.event import Event
from event_viewer.viz.energy_color import EnergyColor


def _event(energy, **extra_hits):
    n = len(energy)
    z = np.zeros(n)
    energy = np.asarray(energy, dtype=float)
    return Event(index=0, x=z, y=z, z=z, slab=z.astype(int), chip=z.astype(int), chan=z.astype(int),
                 energy=energy, hg=z, lg=z, hits={"hit_energy": energy, **extra_hits})


def test_quantile_cut_resolves_against_reference():
    event_hits = pd.DataFrame({"hit_energy": [1.0, 2.0, 3.0, 4.0]})
    reference = pd.DataFrame({"hit_energy": np.arange(1, 101, dtype=float)})
    cut = Cut("hit_energy", 0.0, 0.03, mode="quantile")      # lowest 3 % of the file: below ~4
    assert cut.mask(event_hits, reference).tolist() == [True, True, True, False]
    # Without a reference the same cut resolves within the event itself.
    assert cut.mask(event_hits).tolist() == [True, False, False, False]


def test_cut_model_forwards_reference():
    event_hits = pd.DataFrame({"hit_energy": [1.0, 50.0, 99.0]})
    reference = pd.DataFrame({"hit_energy": np.arange(1, 101, dtype=float)})
    model = CutModel([Cut("hit_energy", 0.4, 1.0, mode="quantile")])
    assert model.passing_indices(event_hits, reference).tolist() == [1, 2]


def test_hit_frame_drops_misaligned_branches():
    event = _event([1.0, 2.0, 3.0], dlhit_cost=np.array([0.1, 0.2, 0.3]), dlhit_other=np.array([1.0, 2.0]))
    frame = event.hit_frame()
    assert list(frame.columns) == ["hit_energy", "dlhit_cost"]
    assert len(frame) == 3
    assert list(event.hit_frame(["dlhit_cost", "absent"]).columns) == ["dlhit_cost"]


def test_log_colour_keeps_non_positive_hits():
    energy = np.array([-0.2, 0.0, 0.5, 5.0, 50.0])
    colour = EnergyColor(energy, log=True)
    assert colour.cmin == np.log10(0.5) and colour.cmax == np.log10(50.0)
    values = colour.transform(energy)
    assert np.all(np.isfinite(values))
    assert values[0] == values[1] == colour.cmin
    assert np.isnan(colour.transform([np.nan])[0])
    ticks = colour.colorbar()["tickvals"]
    assert ticks == [0.0, 1.0]


def test_linear_colour_clip():
    energy = np.array([-1.0, 2.0, 8.0])
    assert (EnergyColor(energy).cmin, EnergyColor(energy).cmax) == (0.0, 8.0)
    assert EnergyColor(energy, color_clip=False).cmin == -1.0
    assert np.array_equal(EnergyColor(energy).transform(energy), energy)
