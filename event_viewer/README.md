# SiW-ECAL Event Viewer (TB2026CERN)

Interactive Plotly Dash app to inspect reconstructed `ecal` events: a 3-D
detector scene (silicon planes + tungsten absorbers) with the per-pad signals
coloured by energy, a 2-D per-layer view, a lateral table of per-event metrics,
plus a distributions tab with dynamic cuts and simple clustering.

## Load the environment

```bash
source init_siwecalsoft.sh                      # from the repo root: key4hep + .venv-viewer
```

The `.venv-viewer` is a `--system-site-packages` venv on top of key4hep (which
already provides uproot, pandas, scikit-learn, ...) with only `dash` + `plotly`
added. It is **not** versioned (147 MB, with absolute CVMFS paths baked in);
create it once per machine:

```bash
source /cvmfs/sw.hsf.org/key4hep/setup.sh -r "$(cat .key4hep-release)"
python -m venv --system-site-packages .venv-viewer
source .venv-viewer/bin/activate
pip install -r requirements.txt      # dash + plotly
```

After that, `source init_siwecalsoft.sh` activates it automatically.

## Run

From the **repo root** (so `siwecal_eventbuilder` / `siwecal_validation` /
`siwecal_common` are importable):

```bash
python -m event_viewer                                   # pick a file from the dropdown
python -m event_viewer --file /path/to/ecal_run.valcache.root   # open one directly
python -m event_viewer --data-dir /some/other/dir        # scan a custom directory
```

Then open the UI from your laptop through an SSH tunnel:

```bash
ssh -L 8050:localhost:8050 you@lxplus.cern.ch
# browse to http://localhost:8050
```

Without `--file` the viewer scans every `data_dir` configured in `settings.yml`
(plus `cache_dir` if set) for `*.valcache.root` and `ecal_*.root` — the latter
also matches the `k4SiWEcalReco` outputs `ecal_<run>.edm4hep.root` /
`ecal_<run>.valtree.root`, read automatically with the right reader. Pick a run
from the dropdown or change file at runtime.

## Tabs

- **Event** — 3-D scene + 2-D layer grid + metrics table. Navigate with the
  *Previous*/*Next* buttons or by typing an index. Only events passing the active
  cuts are reachable. **Hit filters** (see below) fade part of the hits *inside*
  the shown event. The **lin / log** switch sets the energy colour scale of both
  the 3-D scene and the layer grid; on the log scale, hits with E ≤ 0 take the
  bottom colour instead of disappearing.
- **Distributions** — file-level histograms; add **dynamic cuts** by picking
  variables (a `RangeSlider` appears per variable) which also filter the Event
  tab; run **clustering** (K-Means / DBSCAN / GMM / Spectral) on chosen features
  and view the labels on any 2-variable scatter.

### Complementary selections

Every cut carries a `compl.` checkbox, and **Complementary** flips all of them at
once. Ticked cuts are complemented *as a group*, unticked ones keep filtering
normally:

    keep = AND(unticked cuts) AND NOT( AND(ticked cuts) )

So leaving a window on `nhit` unticked and ticking `dl_score` selects *the events
inside the occupancy window that the score rejected* — usually the question you
want to ask of a discriminant, and the reason the checkboxes are per cut rather
than one global invert. Ticking everything gives the complement of the whole
selection.

Note `NOT(A AND B)` is not `NOT A AND NOT B`: ticking two cuts gives the events
failing *either*, not those failing both. Events whose value is NaN for a ticked
variable stay out of the complement — they never failed that cut, they have
nothing to compare.

### Quantile cuts

Every cut also carries a `%` checkbox. With it ticked the slider runs over
0–100 % of that variable's own distribution instead of its value range, so
10–90 means "keep the events between the 10th and the 90th percentile". An
absolute threshold is not comparable across runs — the same `dl_score < 0.52`
keeps 0.5 % of one beam energy and 40 % of another — while a percentile is.

The percentiles are taken over the whole file (after the MIP cut), not over the
events surviving the other cuts, so they do not depend on the order the cuts are
applied; NaN values are left out of the percentile base. The store keeps the
fraction, not the value it resolves to, so moving the MIP cut re-resolves it
instead of leaving a stale number. Discrete variables (the slider that snaps to
its unique values) keep the toggle disabled.

## Hit filters (per-hit, inside one event)

The Event tab carries a third cut widget, above the plots, that cuts **hits**
instead of events. Pick any per-hit variable and a `RangeSlider` appears, with
the same `compl.` and `%` checkboxes as the event cuts.

What it selects on is whatever per-hit branches the open file has: the geometry
(`hit_x`, `hit_y`, `hit_slab`), the signal (`hit_energy`, `hit_hg`, `hit_lg`,
`hit_w_energy`, `hit_X0`) and, in a `*_dlhit.valcache.root`, the one-class
per-hit residuals `dlhit_cost` / `dlhit_r` / `dlhit_de` / `dlhit_dx` … — one
value per hit, in the same order as `hit_energy`.

**The rejected hits are faded, not removed.** They stay on the 3-D scene and on
the layer grid at ~6% opacity, in the colour they always had (both views keep
the colour range of *all* the hits, so moving the slider changes a pad's opacity
and never its colour). That is the whole point: the question these filters
answer is *"is what survives the core of the shower?"*, and it cannot be answered
by a plot with nothing left to compare the core against. Tick **hide instead of
fading** when the ghost itself gets in the way.

The readout next to the checkbox is `core: N / M hits, X% of E`. The energy
fraction is the number to read: 20% of the hits carrying 95% of the energy is a
core; 20% of the hits carrying 20% of the energy is just a thinner event.

Two things it deliberately does *not* do:

- **It never changes which events are reachable.** *Prev*/*Next* still walk the
  events passing the event-level cuts; a hit filter is a way of looking at the
  event in front of you.
- **It never touches the metrics table.** Those keep describing the event as it
  was reconstructed, instead of silently becoming the metrics of a hand-picked
  subset of its hits. (The **MIP cut** slider is the opposite: it really drops
  hits and re-reads the metrics for that threshold. The two compose — a hit is
  drawn solid only if it clears both.)

### Where the percentiles come from

For the event cuts the `%` toggle resolves against the whole file. For the hit
filters it resolves against a **sample of the file** (the first
`hit_sample_events` entries, 2000 by default — a few hundred thousand hits, read
in one columnar uproot pass; an EDM4hep file is read event by event through podio,
so there the sample stops at 300 events), *not* against the current event. A percentile taken
event by event would mean a different energy in every event and the selection
would shift under the *Next* button, which is exactly the comparability the `%`
toggle exists to provide. The same sample sizes the value-mode sliders, so their
range does not jump around either.

## Files without metrics

Opening a plain `ecal_*.root` (no `.valcache.root`) still works: the viewer
computes only the cheap derivable quantities (`nhit`, `sum_energy`,
`n_layers_hit`, `first/last_layer`, `zbary`, `mip_likeness`, `e_over_nhit`) and
the status bar flags the file as "SIN métricas". The event and layer views are
unaffected.

## MIP cut (hit-energy threshold)

The Event tab has a **MIP cut** slider (`hit_energy ≥ 0 / 0.5 / 1.0 MIP`) that
filters hits below the threshold and recomputes the per-event metrics
accordingly.

- **Files with the metrics tree** carry pre-computed branches (`mip05_*`,
  `mip1_*`) written by `k4SiWEcalReco` in `--validation` mode, so changing the
  cut is an instant branch read.
- **Plain `ecal_*.root` files** have no such branches, so the slider falls back
  to an in-memory recompute that loops over every event in Python. This is fine
  for small files but prohibitively slow on large runs.

To avoid the viewer hanging, the MIP cut slider is **disabled** when a file both
(1) lacks pre-computed MIP branches **and** (2) has more than
`max_recompute_events` events (default **10000**). The status bar then notes
*"MIP cut disabled"*. Generate a metrics file with the pre-computed MIP branches
(`python reconstruction/jobs/run_pid_batch.py --validation`) to re-enable the cut on
large files.

The limit is configurable:

```bash
python -m event_viewer --max-recompute-events 50000   # raise (or lower) the cap
```

or set `max_recompute_events` on `ViewerConfig`.

## Architecture (OOP)

```
config.py        ViewerConfig (paths, display constants)
io/              EventFileReader            — uproot, per-event vs per-hit split
model/           DetectorModel, Event, EventDataset
analysis/        CutModel, ClusteringService, compute_cheap_metrics (reuses metrics.py)
viz/             DetectorScene3D, LayerGrid2D, DistributionPlots — Plotly figures
controller.py    ViewerController           — geometry + builders + per-file cache
ui/              build_layout, register_callbacks — Dash
app.py           build_app factory; __main__.py CLI
```

Reuses the existing geometry (`siwecal_eventbuilder.geometry` / `pad_map`) and
physics (`siwecal_validation.metrics`); reads with uproot (no PyROOT needed).

## Troubleshooting

- **Distributions / clustering "stuck" on a previous selection.** A clustering
  run is tied to the cuts it was computed under; changing the cuts invalidates it
  (the histogram, scatter and cluster examples then follow the current selection
  again). Just re-run clustering after changing cuts.
- **The UI occasionally gets into an inconsistent state** after a particular
  clustering ↔ cuts ↔ event-navigation sequence (a Dash client/server state race
  we could not reproduce deterministically). If a panel looks out of sync,
  **refresh the browser tab** (or restart `python -m event_viewer`) — that always
  resolves it. State is rebuilt from the files, so nothing is lost.