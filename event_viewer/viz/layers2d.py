"""
2-D per-layer view: a 4x4 grid of the 15 detector layers.

Each subplot shows that layer's pads as a faint grey grid (all channels of the
mapping), outlined sensor by sensor, with the event's hit pads drawn on top,
coloured by energy. The outlines mark the silicon sensors: the cross between
them is dead -- the inactive rim of each sensor, where no pad exists and no hit
can appear. Mirrors the existing ``debug_pad_reflection_4x4.py`` diagnostic, but
interactive.

Pads are drawn as ``Heatmap`` cells, not as scatter markers. A marker is sized in
pixels, so it matches the pad at exactly one zoom level and one window
size: in this 4x4 grid a pad is about 4 px across while the hit markers were 9,
which made neighbouring hits overlap and spill over the guard ring they are
supposed to stop at. Cells are sized in data coordinates and stay honest at any
zoom. See :meth:`DetectorModel.pad_cell_grid` for the spacer cell that keeps the
dead region from being absorbed into its neighbours.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .energy_color import EnergyColor

N_COLS = 4

# Flat colourscale for the inactive pad grid: one grey, whatever the z value.
PAD_GREY = [[0.0, "rgba(200,200,200,0.45)"], [1.0, "rgba(200,200,200,0.45)"]]


def _cell_matrix(grid, xs, ys, values):
    """Place ``values`` on the layer's cell grid; empty cells stay ``NaN``.

    ``NaN`` is what keeps a cell unpainted, so the guard-ring spacer and every
    pad without a hit render as background rather than as a zero-energy cell.
    """
    x_edges, y_edges, x_index, y_index = grid
    z = np.full((y_edges.size - 1, x_edges.size - 1), np.nan)
    for x, y, value in zip(xs, ys, values):
        col = x_index.get(round(float(x), 3))
        row = y_index.get(round(float(y), 3))
        if col is not None and row is not None:
            z[row, col] = value
    return z


def _wafer_outline(rects):
    """Closed rectangle outlines for every wafer, as one NaN-separated trace."""
    xs, ys = [], []
    for x0, x1, y0, y1 in rects:
        xs += [x0, x1, x1, x0, x0, np.nan]
        ys += [y0, y0, y1, y1, y0, np.nan]
    return go.Scattergl(
        x=xs, y=ys, mode="lines",
        line=dict(color="rgba(140,140,140,0.55)", width=1),
        hoverinfo="skip", showlegend=False)


class LayerGrid2D:
    """Builds the 4x4 grid of per-layer pad maps for one event."""

    def __init__(self, detector, colorscale: str = "Viridis"):
        self.detector = detector
        self.colorscale = colorscale
        self.n_layers = detector.geometry.n_slab_positions
        self.n_rows = int(np.ceil(self.n_layers / N_COLS))

    def build(self, event, color_clip: bool = True, dim_mask=None,
              dim_opacity: float = 0.12, log_color: bool = False) -> go.Figure:
        """The 4x4 grid for one event.

        ``dim_mask`` (``True`` = fade) mirrors the 3-D scene's hit filters: the
        rejected hits go into a second, near-transparent ``Heatmap`` per layer
        instead of being dropped, so the lateral spread they occupied is still
        visible around whatever core survives. Both heatmaps share the colour
        range of *all* the hits, so a pad's colour does not change when the
        filter moves -- only its opacity. ``dim_opacity = 0`` hides them.
        Slightly less transparent than the 3-D ghost: a flat cell seen head-on
        disappears sooner than a pad in perspective.

        ``log_color`` colours by ``log10(E)`` (see :mod:`.energy_color`); the
        hover keeps showing the energy itself.
        """
        fig = make_subplots(
            rows=self.n_rows, cols=N_COLS,
            subplot_titles=[f"layer {s}" for s in range(self.n_layers)],
            horizontal_spacing=0.03, vertical_spacing=0.06,
        )

        energy = event.energy if event is not None else np.empty(0)
        color = EnergyColor(energy, color_clip, log_color)

        # Per-layer hit lookup, split into the kept hits and the faded ones.
        hit_by_layer, dim_by_layer = {}, {}
        if event is not None and event.n_hits:
            dim = np.zeros(event.n_hits, dtype=bool)
            if dim_mask is not None:
                candidate = np.asarray(dim_mask, dtype=bool)
                if candidate.size == event.n_hits:
                    dim = candidate
            for s in np.unique(event.slab):
                mask = event.slab == s
                keep = mask & ~dim
                if keep.any():
                    hit_by_layer[int(s)] = (event.x[keep], event.y[keep],
                                            event.energy[keep])
                faded = mask & dim
                if faded.any() and dim_opacity > 0:
                    dim_by_layer[int(s)] = (event.x[faded], event.y[faded],
                                            event.energy[faded])

        # One colour bar for the whole grid, on the first layer with kept hits
        # (not always layer 0: a shower can start deeper).
        scale_slab = min(hit_by_layer) if hit_by_layer else None
        wafers = self.detector.wafer_rects
        for slab in range(self.n_layers):
            row, col = divmod(slab, N_COLS)
            row += 1
            col += 1
            pads = self.detector.pads_for_slab(slab)
            grid = self.detector.pad_cell_grid(slab)
            x_edges, y_edges = grid[0], grid[1]

            if pads.size:
                fig.add_trace(go.Heatmap(
                    x=x_edges, y=y_edges,
                    z=_cell_matrix(grid, pads[:, 0], pads[:, 1],
                                   np.zeros(len(pads))),
                    colorscale=PAD_GREY, zmin=0.0, zmax=1.0, showscale=False,
                    hoverinfo="skip"), row=row, col=col)
            if slab in dim_by_layer:
                dx, dy, de = dim_by_layer[slab]
                cells = _cell_matrix(grid, dx, dy, de)
                fig.add_trace(go.Heatmap(
                    x=x_edges, y=y_edges, z=color.transform(cells),
                    customdata=cells,
                    colorscale=self.colorscale, zmin=color.cmin, zmax=color.cmax,
                    showscale=False, opacity=float(dim_opacity),
                    hoverongaps=False,
                    hovertemplate="E = %{customdata:.2f} MIP (filtered out)"
                                  "<extra></extra>"),
                    row=row, col=col)
            if slab in hit_by_layer:
                hx, hy, he = hit_by_layer[slab]
                cells = _cell_matrix(grid, hx, hy, he)
                fig.add_trace(go.Heatmap(
                    x=x_edges, y=y_edges, z=color.transform(cells),
                    customdata=cells,
                    colorscale=self.colorscale, zmin=color.cmin, zmax=color.cmax,
                    showscale=(slab == scale_slab),
                    colorbar=color.colorbar(x=1.02),
                    hoverongaps=False,
                    hovertemplate="E = %{customdata:.2f} MIP<extra></extra>"),
                    row=row, col=col)
            # Drawn last so the outlines stay on top of the filled cells.
            if wafers:
                fig.add_trace(_wafer_outline(wafers), row=row, col=col)
            fig.update_xaxes(scaleanchor="y", scaleratio=1, row=row, col=col,
                             showticklabels=False)
            fig.update_yaxes(showticklabels=False, row=row, col=col)

        fig.update_layout(margin=dict(l=0, r=40, t=20, b=0),
                          uirevision="layers2d")
        return fig
