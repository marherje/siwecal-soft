"""
Reader over a ``SiWEcalPID`` EDM4hep file, exposing the same API as
:class:`~event_viewer.io.valcache_reader.EventFileReader` so the rest of the
viewer is unchanged.

Per-event metrics are read straight from each ``Cluster``'s ``shapeParameters``
(no recomputation); per-hit arrays come from the ``CalorimeterHit`` collection
plus the parallel ``UserDataCollection``s (chip/chan/sca/hg/lg). All of this is
delegated to :class:`siwecal_common.edm4hep_pid.PidFileReader`; this class only
shapes it into the per-event ``pandas`` table the viewer expects.
"""

from __future__ import annotations

from typing import List, Optional

import pandas as pd

from .._edm4hep_pid import PidFileReader

# Identifier-like columns: never offered as cut/cluster variables.
IDENTIFIER_COLUMNS = ("run", "event", "spill", "bcid", "nhit_chan")
# MIP hit-energy threshold levels -> shapeParameter name prefix.
_THRESHOLD_PREFIXES = {0.5: "mip05", 1.0: "mip1"}
# Stored as a boolean column (the rest of the scalars are floats).
_BOOL_COLUMNS = ("is_shower",)
# Events read frame-by-frame when sampling per-hit values (see ``hit_sample``).
_EDM4HEP_SAMPLE_EVENTS = 300


class Edm4hepEventReader:
    """Lazy reader over one EDM4hep PID file (viewer-facing API)."""

    def __init__(self, path: str, tree_name: str = "events", n_layers: int = 15):
        self.path = path
        self.tree_name = tree_name
        self.n_layers = n_layers
        self._pid = PidFileReader(path, n_layers=n_layers)
        # Force the lazy scalar build so ``shape_names`` reflects the file's ACTUAL
        # layout: physics-mode files carry no ``mip05_/mip1_`` blocks, which
        # PidFileReader only detects once the scalars are read.
        _ = self._pid.n_events

        # Base per-event scalars = shape parameters that are neither per-layer
        # blocks nor MIP-cut variants. Note the MIP-cut prefixes are ``mip05_``/
        # ``mip1_`` -- do NOT exclude the base scalar ``mip_likeness``.
        _mip_cut = tuple(f"{p}_" for p in _THRESHOLD_PREFIXES.values())
        self._base_scalars = [
            n for n in self._pid.shape_names
            if "_per_layer_" not in n and not n.startswith(_mip_cut)]
        self.has_metrics = True
        self.has_mip_thresholds = any(n.startswith("mip05_")
                                      for n in self._pid.shape_names)
        self._tables: dict = {}

    # ------------------------------------------------------------- metadata --
    @property
    def n_events(self) -> int:
        return self._pid.n_events

    @property
    def perhit_branches(self) -> List[str]:
        # What this file actually carries, not the full schema: the optional
        # fields (hit_w_energy/hit_X0) are absent from pre-existing PID files.
        return list(self._pid.perhit_fields())

    @property
    def scalar_branches(self) -> List[str]:
        return list(self._base_scalars) + list(IDENTIFIER_COLUMNS)

    # ---------------------------------------------------------- event table --
    def event_table(self, threshold: float = 0.0) -> pd.DataFrame:
        """One row per event with scalar metrics for the given hit_energy threshold.

        ``threshold = 0`` returns the base variables; ``0.5``/``1.0`` return the
        pre-computed ``mip05_*``/``mip1_*`` variants renamed to the base names so
        the rest of the viewer is unaware of the threshold.
        """
        key = round(float(threshold), 4)
        if key in self._tables:
            return self._tables[key]

        if key <= 0.0 or not self.has_mip_thresholds or key not in _THRESHOLD_PREFIXES:
            cols = self._pid.scalar_columns(self._base_scalars)
            df = self._frame(cols)
        else:
            prefix = _THRESHOLD_PREFIXES[key]
            mip_names = [f"{prefix}_{n}" for n in self._base_scalars]
            cols = self._pid.scalar_columns(mip_names)
            renamed = {n: cols[f"{prefix}_{n}"] for n in self._base_scalars}
            renamed.update(self._pid.identifiers())
            df = self._frame(renamed)

        self._tables[key] = df
        return df

    @staticmethod
    def _frame(cols: dict) -> pd.DataFrame:
        df = pd.DataFrame(cols)
        for name in _BOOL_COLUMNS:
            if name in df.columns:
                df[name] = df[name].astype(bool)
        return df

    def feature_columns(self) -> List[str]:
        """Numeric scalar columns usable as cut / clustering variables."""
        df = self.event_table(0.0)
        return [name for name in df.columns
                if name not in IDENTIFIER_COLUMNS
                and (pd.api.types.is_numeric_dtype(df[name])
                     or pd.api.types.is_bool_dtype(df[name]))]

    # ------------------------------------------------------------ per event --
    def read_hits(self, index: int) -> dict:
        return self._pid.read_hits(index)

    def all_hits(self) -> dict:
        return self._pid.all_hits()

    def hit_feature_columns(self) -> List[str]:
        """Per-hit fields usable as *hit filter* variables (what this file has)."""
        return list(self._pid.perhit_fields())

    def hit_sample(self, names: List[str], max_events: int = 2000):
        """Flat per-hit arrays over the head of the file, for slider domains.

        Read event by event through podio rather than columnar, so the sample is
        capped well below the caller's ``max_events``: a few hundred events is
        already tens of thousands of hits, plenty to size a slider and take a
        percentile, and reading thousands of frames here would stall the file
        load. (The legacy ``ecal`` reader has no such limit -- there the same
        sample is one vectorised uproot read.)
        """
        import numpy as np
        wanted = [n for n in names if n in self._pid.perhit_fields()]
        if not wanted:
            return {}
        stop = min(int(max_events), self.n_events, _EDM4HEP_SAMPLE_EVENTS)
        chunks = {name: [] for name in wanted}
        for index in range(stop):
            hits = self.read_hits(index)
            for name in wanted:
                chunks[name].append(np.asarray(hits.get(name, []), dtype=float))
        return {name: (np.concatenate(parts) if parts else np.empty(0))
                for name, parts in chunks.items()}

    # --------------------------------------------------------------- tracks --
    def n_tracks(self, index: int) -> Optional[int]:
        """ACTSTracks count for one event, or ``None`` if this file has none
        (real test-beam runs get it from reconstruction/jobs/run_tracking_batch.py,
        merged straight into the SAME file -- no companion file to look up,
        see docs/sim/gaudi_pipeline.md in siwecal_k4sim)."""
        counts = self._pid.track_counts()
        if counts is None or index >= len(counts):
            return None
        return int(counts[index])

    def read_tracks(self, index: int) -> list:
        """Per-track state points for one event (see PidFileReader.read_tracks),
        ``[]`` if this file/event has none."""
        return self._pid.read_tracks(index)

    def close(self) -> None:
        self._pid.close()

    def track_z_table(self) -> Optional[List[float]]:
        """See ``PidFileReader.track_z_table`` -- the frame ``read_tracks``'s
        points are actually in, so a caller with the hits' own z table (e.g.
        ``EventDataset``, which has the detector geometry) can tell whether
        and how to remap them."""
        return self._pid.track_z_table()
