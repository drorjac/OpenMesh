"""Helpers for 02_openmesh_explorer.ipynb: choose links (band, frequency, area, length, data coverage), see them on
the map with every reference sensor, zoom in, find the events of three winters, and open one storm.

The choosing itself is pipeline.Selection / pipeline.select(); this module draws and tabulates.
"""
import json

import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D

import openmesh as om_
import pipeline as P
from common import DATA, FIG

COSMOS = (40.8094, -73.9601)                 # the COSMOS testbed (lat, lon), Sec 4
HALO = [pe.withStroke(linewidth=2.2, foreground="white")]
ASP = 1 / np.cos(np.deg2rad(40.73))          # lon / lat aspect at NYC
ERA_SPLIT = pd.Timestamp("2025-04-21")       # 1-min data before, the network's polling interval after


def _save(fig, name):
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=150, bbox_inches="tight")


# ------------------------------------------------------------------------------------------------- the map

def boroughs(ax, fc="#efeeea", ec="#b9b8b2"):
    g = json.load(open(DATA / "nyc_boroughs.geojson"))
    for f in g["features"]:
        for p in f["geometry"]["coordinates"]:
            x, y = zip(*p[0])
            ax.fill(x, y, facecolor=fc, edgecolor=ec, linewidth=0.5, zorder=0)


def draw_paths(ax, meta, lw=1.0, alpha=1.0, gray=False, zorder=2):
    """Each path once (its highest-frequency sublink in `meta`), coloured by band; sub-6 thinner and below."""
    m = meta.sort_values("frequency", ascending=False).drop_duplicates("cml_id")
    for b in ["sub6", "K", "V-low", "V-high"]:
        for r in m[m.band == b].itertuples():
            ax.plot([r.site_0_lon, r.site_1_lon], [r.site_0_lat, r.site_1_lat], solid_capstyle="round",
                    color="0.72" if gray else P.COLOR[b], lw=(0.6 if b == "sub6" else 1.6) * lw,
                    alpha=alpha * (0.8 if b == "sub6" else 1), zorder=zorder + (0 if b == "sub6" else 1))


def path_density(meta, box, cell_km=1.0, n=60):
    """Paths crossing each cell of a box, per km² (each path counted once per cell): (lon edges, lat edges, D)."""
    lat0, lat1, lon0, lon1 = box
    dy = cell_km / 111.0
    dx = cell_km / (111.0 * np.cos(np.deg2rad((lat0 + lat1) / 2)))
    xe, ye = np.arange(lon0, lon1 + dx, dx), np.arange(lat0, lat1 + dy, dy)
    C = np.zeros((len(ye) - 1, len(xe) - 1))
    t = np.linspace(0, 1, n)
    for r in meta.drop_duplicates("cml_id").itertuples():
        x = r.site_0_lon + t * (r.site_1_lon - r.site_0_lon)
        y = r.site_0_lat + t * (r.site_1_lat - r.site_0_lat)
        i, j = np.digitize(y, ye) - 1, np.digitize(x, xe) - 1
        ok = (i >= 0) & (i < C.shape[0]) & (j >= 0) & (j < C.shape[1])
        for a, b in set(zip(i[ok], j[ok])):
            C[a, b] += 1
    return xe, ye, np.ma.masked_equal(C, 0) / cell_km ** 2


def network_map(chosen=None, sel=None, pws=None, radar=True, name="explorer_map"):
    """The whole network as the paper's Fig 3a: every path coloured by band (the chosen ones on top, the rest
    gray when a selection is given), the ASOS gauges, the PWS of the PWS record, the radar grid, COSMOS, and the
    path density of the selected area as an inset."""
    allm = P.sublinks()
    lat0, lat1, lon0, lon1 = 40.57, 40.90, -74.10, -73.70
    fig, ax = plt.subplots(figsize=(9, 9 * (lat1 - lat0) / ((lon1 - lon0) / ASP)))
    boroughs(ax)
    if chosen is None:
        draw_paths(ax, allm)
    else:
        draw_paths(ax, allm, lw=0.7, gray=True, zorder=1)
        draw_paths(ax, chosen, lw=1.3, zorder=3)
    st = om_.om.io.asos_stations()
    ax.scatter(st.lon, st.lat, marker="^", s=70, c="k", zorder=6)
    for i, r in st.iterrows():
        if lon0 < r.lon < lon1 and lat0 < r.lat < lat1:
            ax.text(r.lon + 0.006, r.lat, i, fontsize=9, va="center", zorder=7, path_effects=HALO)
    if pws is not None:
        ax.scatter(pws.lon, pws.lat, s=16, c="#6A3D9A", alpha=0.8, lw=0, zorder=5)
    ax.scatter(COSMOS[1], COSMOS[0], marker="*", s=220, c="#FFD23F", edgecolors="k", linewidths=0.7, zorder=7)
    ax.text(COSMOS[1] - 0.008, COSMOS[0] + 0.004, "COSMOS", fontsize=9, ha="right", zorder=7, path_effects=HALO)
    if radar:                                            # the MRMS cells (0.01 deg, about 1 km), faint
        r0 = P.radar_day("rain", "2024-03-23")
        for x in r0.lon.values[::2]:
            ax.axvline(x, color="k", lw=0.25, alpha=0.12, zorder=0.5)
        for y in r0.lat.values[::2]:
            ax.axhline(y, color="k", lw=0.25, alpha=0.12, zorder=0.5)
    box = sel.box() if sel is not None and sel.area != "NYC" else P.AREAS["Brooklyn"]
    ax.add_patch(plt.Rectangle((box[2], box[0]), box[3] - box[2], box[1] - box[0], fill=False, ec="k", lw=1.2,
                               ls="--", zorder=8))
    # inset: path density of the box
    ia = ax.inset_axes([0.60, 0.56, 0.39, 0.43])
    boroughs(ia)
    dens_meta = chosen if chosen is not None else allm
    xe, ye, D = path_density(dens_meta, box)
    im = ia.pcolormesh(xe, ye, D, cmap="viridis", vmin=0, vmax=max(10, float(np.nanpercentile(D.compressed(), 95)))
                       if D.count() else 10, zorder=1)
    for r in dens_meta.drop_duplicates("cml_id").itertuples():
        ia.plot([r.site_0_lon, r.site_1_lon], [r.site_0_lat, r.site_1_lat], color="k", lw=0.5, zorder=2)
    ia.set(xlim=(box[2], box[3]), ylim=(box[0], box[1]), aspect=ASP, xticks=[], yticks=[])
    for s in ia.spines.values():
        s.set(ls="--", lw=1.2)
    cax = ia.inset_axes([0.52, 0.06, 0.44, 0.04])
    fig.colorbar(im, cax=cax, orientation="horizontal", extend="max")
    cax.set_title("paths / km²", fontsize=8, pad=2)
    cax.tick_params(labelsize=7)
    # legend and scale
    h = [Line2D([], [], color=P.COLOR[b], lw=2, label=P.LABEL[b]) for b in P.BANDS]
    h += [Line2D([], [], ls="", marker="^", color="k", ms=7, label="ASOS gauge"),
          Line2D([], [], ls="", marker="o", color="#6A3D9A", ms=5, label="PWS (PWS record)"),
          Line2D([], [], ls="", marker="*", color="#FFD23F", mec="k", ms=11, label="COSMOS testbed"),
          Line2D([], [], color="k", lw=0.5, alpha=0.3, label="radar grid (MRMS; every 2nd cell)")]
    if chosen is not None:
        h.insert(4, Line2D([], [], color="0.72", lw=2, label="not chosen"))
    ax.legend(handles=h, loc="lower left", bbox_to_anchor=(0.0, 0.06), fontsize=8, framealpha=0.95)
    km = 5 / (111.0 * np.cos(np.deg2rad(40.73)))
    ax.plot([lon1 - 0.01 - km, lon1 - 0.01], [lat0 + 0.01] * 2, color="k", lw=3, solid_capstyle="butt")
    ax.text(lon1 - 0.01 - km / 2, lat0 + 0.015, "5 km", ha="center", fontsize=9)
    ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1), aspect=ASP, xticks=[], yticks=[])
    n = (chosen if chosen is not None else allm)
    ax.set_title(f"{n.cml_id.nunique()} paths, {len(n)} sublinks" + (" chosen" if chosen is not None else ""),
                 fontsize=11, loc="left")
    _save(fig, name)
    return fig


def zoom_map(chosen, sel, pws=None, name="explorer_zoom"):
    """The selected area: path density (left) and the chosen paths with the sensors on street-level tiles when
    contextily is installed, else on the borough outlines (right)."""
    box = sel.box()
    lat0, lat1, lon0, lon1 = box
    fig, axes = plt.subplots(1, 2, figsize=(14, 7 * (lat1 - lat0) / ((lon1 - lon0) / ASP)))
    xe, ye, D = path_density(chosen, box, cell_km=0.5)
    ax = axes[0]
    boroughs(ax)
    im = ax.pcolormesh(xe, ye, D, cmap="viridis", zorder=1)
    draw_paths(ax, chosen, lw=0.8, zorder=2)
    fig.colorbar(im, ax=ax, label="paths per km² (0.5 km cells)", shrink=0.7)
    ax.set_title("Path density", loc="left")
    ax = axes[1]
    try:
        import contextily as cx
        ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1))
        cx.add_basemap(ax, crs="EPSG:4326", source=cx.providers.Esri.WorldGrayCanvas, attribution_size=6)
    except Exception:
        boroughs(ax)
    draw_paths(ax, chosen, lw=1.5, zorder=3)
    st = om_.om.io.asos_stations()
    ax.scatter(st.lon, st.lat, marker="^", s=90, c="k", zorder=6)
    if pws is not None:
        ax.scatter(pws.lon, pws.lat, s=40, c="#6A3D9A", edgecolor="w", zorder=5)
    ax.set_title("The chosen paths, the gauges and the PWS", loc="left")
    for a in axes:
        a.set(xlim=(lon0, lon1), ylim=(lat0, lat1), aspect=ASP)
        a.tick_params(labelsize=8)
    fig.tight_layout()
    _save(fig, name)
    return fig


def features(chosen, name="explorer_features"):
    """Path length and carrier frequency of the chosen sublinks, by band, and a summary table."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 3.6))
    for b in P.BANDS:
        q = chosen[chosen.band == b]
        if len(q):
            axes[0].hist(q.length_km, bins=np.arange(0, 6.01, 0.2), alpha=0.65, color=P.COLOR[b], label=f"{P.LABEL[b]} ({len(q)})")
            axes[1].hist(q.freq_ghz, bins=np.arange(0, 72, 0.5), color=P.COLOR[b])
    axes[0].set(xlabel="path length (km)", ylabel="sublinks")
    axes[0].legend(fontsize=8)
    axes[1].set(xlabel="carrier frequency (GHz)", ylabel="sublinks", yscale="log")
    fig.tight_layout()
    _save(fig, name)
    t = chosen.groupby("band").agg(paths=("cml_id", "nunique"), sublinks=("key", "size"),
                                   freq_GHz=("freq_ghz", lambda f: f"{f.min():.2f}-{f.max():.2f}"),
                                   median_km=("length_km", "median"), longest_km=("length_km", "max"))
    return t.reindex([b for b in P.BANDS if b in t.index]).round(2)


def controls(sel, on_change):
    """ipywidgets to change the selection in JupyterLab (bands, frequency, area, length); on_change(sel) is called
    after every change. In a headless run the widgets are only printed: the cell's defaults are what runs."""
    import ipywidgets as W
    bands = W.SelectMultiple(options=list(P.BANDS), value=tuple(sel.bands), description="bands", rows=4)
    freq = W.FloatRangeSlider(value=sel.freq_ghz, min=0, max=72, step=0.5, description="GHz")
    area = W.Dropdown(options=list(P.AREAS) + ["Staten Island"], value=sel.area if isinstance(sel.area, str) else "NYC",
                      description="area")
    length = W.FloatRangeSlider(value=sel.length_km, min=0, max=20, step=0.1, description="km")
    out = W.Output()

    def update(_=None):
        sel.bands, sel.freq_ghz, sel.area, sel.length_km = bands.value, freq.value, area.value, length.value
        with out:
            out.clear_output(wait=True)
            on_change(sel)
    for w in (bands, freq, area, length):
        w.observe(update, names="value")
    return W.VBox([W.HBox([bands, W.VBox([freq, length, area])]), out])


# ------------------------------------------------------------------------------------------------- events

def events():
    """Every precipitation event of the three winters from the METAR class (the paper's catalogue): start / end
    (UTC), hours, kind (rain, mixed, warm snow, cold snow), mean temperature and wet-bulb, gauge total (mm, the
    median of the ASOS gauges with data in the event, liquid equivalent; NYC and LGA have no 1-min precipitation
    in 2026), the data era (1-min or polled) and the radar day if there is one."""
    ev = om_.paper_events().copy()
    g = om_.asos_frame(ev.start.min(), ev.end.max(), list(P.GAUGES), "rainfall_amount")
    tot = [g.loc[r.start:r.end].sum(min_count=60) for r in ev.itertuples()]   # stations with >= 1 h of minutes
    ev["gauge_mm"] = [float(t.median()) if t.notna().any() else np.nan for t in tot]
    ev["gauges"] = [", ".join(t.dropna().index) for t in tot]
    ev["era"] = np.where(ev.start < ERA_SPLIT, "1-min", "polled")
    rd = {pd.Timestamp(d): k for k, d in P.radar_days()}
    ev["radar_day"] = [next((f"{k} {d:%Y-%m-%d}" for d, k in rd.items()
                             if r.start < d + pd.Timedelta("1D") and r.end > d), "") for r in ev.itertuples()]
    ev["start_et"] = (pd.DatetimeIndex(ev.start).tz_localize("UTC").tz_convert(om_.TZ).strftime("%Y-%m-%d %H:%M"))
    cols = ["start", "end", "start_et", "hours", "kind", "T_mean", "Twb_mean", "gauge_mm", "gauges", "era", "radar_day",
            "f_rain", "f_mixed", "f_snow"]
    return ev[cols].round(2)


KIND_COLOR = {"rain": "#2E6FB0", "mixed": "#8e44ad", "warm snow": "#17becf", "cold snow": "#7f8c8d"}


def timeline(ev, name="explorer_events"):
    """The events of three winters: one bar per event (height = gauge total), coloured by kind; radar days marked."""
    fig, axes = plt.subplots(3, 1, figsize=(14, 7))
    winters = [("2023-10-15", "2024-05-01"), ("2024-10-15", "2025-05-01"), ("2025-10-15", "2026-05-01")]
    for ax, (a, b) in zip(axes, winters):
        q = ev[(ev.start >= a) & (ev.start < b)]
        for k, col in KIND_COLOR.items():
            s = q[q.kind == k]
            ax.bar(s.start, s.gauge_mm, width=s.hours / 24 + 0.4, color=col, label=f"{k} ({len(s)})", align="edge")
        for r in q[q.radar_day != ""].itertuples():
            ax.annotate("radar", (r.start, r.gauge_mm), xytext=(0, 3), textcoords="offset points", ha="left",
                        fontsize=7, rotation=90)
        ax.set(xlim=(pd.Timestamp(a), pd.Timestamp(b)), ylabel="gauge total (mm)")
        ax.legend(fontsize=7, ncol=4, loc="upper left")
        ax.set_title(f"winter {a[:4]}-{b[2:4]}", fontsize=9, loc="right")
    fig.tight_layout()
    _save(fig, name)
    return fig


def pick(ev, when=None, kind=None, radar=None, era=None, biggest=True):
    """One event: the one that contains / starts nearest to `when`, else the biggest (gauge total) of `kind`,
    optionally only radar days / one era. Returns the row (a Series)."""
    q = ev
    if kind:
        q = q[q.kind == kind]
    if radar:
        q = q[q.radar_day != ""]
    if era:
        q = q[q.era == era]
    if when is not None:
        t = pd.Timestamp(when)
        return q.loc[(q.start - t).abs().idxmin()]
    return q.loc[q.gauge_mm.idxmax() if biggest else q.index[0]]


# ------------------------------------------------------------------------------------------------- one storm

def storm_view(chosen, event, pad_before="12h", pad_after="24h", name="explorer_storm"):
    """The chosen links through one event: the METAR class and the gauges' rate, the temperature, each link's
    attenuation against its level before the event (fixed 12-h median, thin), and the median per band (thick)."""
    t0, t1 = pd.Timestamp(event.start), pd.Timestamp(event.end)
    a, b = t0 - pd.Timedelta(pad_before), t1 + pd.Timedelta(pad_after)
    lv = P.levels(chosen, a, b)
    step = "10min" if P.step_of(lv.index) < pd.Timedelta("5min") else None
    lv10 = lv.resample(step).mean() if step else lv
    A = (P.baseline_pre_event(lv10, t0) - lv10).rolling("30min").median()   # 30-min median: the levels are whole dB
    cls = P.metar_class(a, b)
    g = P.asos_rate(a, b, ids=("NYC", "LGA", "JFK"), freq="10min")
    T, _ = om_.asos_grid()
    T = T.loc[a:b].median(axis=1)
    fig, axes = plt.subplots(3, 1, figsize=(13, 8), sharex=True, gridspec_kw=dict(height_ratios=[1, 0.6, 2]))
    shade = {"rain": "#2E6FB0", "mixed": "#8e44ad", "snow": "#7f8c8d"}
    for ax in axes:
        for k, col in shade.items():
            ax.fill_between(cls.index, 0, 1, where=(cls == k).values, transform=ax.get_xaxis_transform(), color=col,
                            alpha=0.13, step="post", lw=0)
    axes[0].fill_between(g.index, g.median(axis=1), step="pre", color="k", alpha=0.55)
    axes[0].set_ylabel("gauges\n(mm/h, median)")
    axes[1].plot(T.index, T, color="#c0392b")
    axes[1].axhline(0, color="k", lw=0.6, ls=":")
    axes[1].set_ylabel("T (°C)")
    for bnd in P.BANDS:
        ids = [k for k in A if chosen.loc[k, "band"] == bnd]
        if not ids:
            continue
        for k in ids:
            axes[2].plot(A.index, A[k], color=P.COLOR[bnd], lw=0.4, alpha=0.35)
        axes[2].plot(A.index, A[ids].median(axis=1), color=P.COLOR[bnd], lw=2.4, label=f"{P.LABEL[bnd]} ({len(ids)}), median")
    axes[2].axhline(0, color="k", lw=0.6)
    axes[2].set_ylim(-3, max(10, float(np.nanpercentile(A.values, 99.5)) + 2) if A.size else 10)
    axes[2].set_ylabel("attenuation vs. before (dB)")
    hand = axes[2].get_legend_handles_labels()
    axes[2].legend(hand[0] + [plt.Rectangle((0, 0), 1, 1, color=c, alpha=0.3) for c in shade.values()],
                   hand[1] + [f"METAR {k}" for k in shade], fontsize=8, ncol=3, loc="upper right")
    axes[0].set_title(f"{event.kind} event, {t0:%Y-%m-%d %H:%M} to {t1:%Y-%m-%d %H:%M} UTC, "
                      f"{event.gauge_mm:.1f} mm at the gauges", loc="left", fontsize=10)
    fig.tight_layout()
    _save(fig, name)
    return A
