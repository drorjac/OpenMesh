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

def boroughs(ax, fc="#efeeea", ec="#b9b8b2", zorder=0, lw=0.5):
    g = json.load(open(DATA / "nyc_boroughs.geojson"))
    for f in g["features"]:
        for p in f["geometry"]["coordinates"]:
            x, y = zip(*p[0])
            ax.fill(x, y, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder)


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


def _legend(ax, meta, highlight, pws, extra=()):
    hl = set(highlight) if highlight else set(P.BANDS)
    n_b = meta.groupby("band").cml_id.nunique()
    h = [Line2D([], [], color=P.COLOR[b] if b in hl else "0.75", lw=2.5,
                label=f"{P.LABEL[b]}: {int(n_b.get(b, 0))} paths") for b in P.BANDS]
    h += [Line2D([], [], ls="", marker="^", color="k", ms=8, label="ASOS gauge")]
    if pws is not None:
        h += [Line2D([], [], ls="", marker="o", color="#6A3D9A", ms=6, label=f"PWS ({len(pws)})")]
    h += [Line2D([], [], ls="", marker="*", color="#FFD23F", mec="k", ms=12, label="COSMOS testbed"), *extra]
    return h


def network_map(chosen=None, highlight=None, pws=None, box=None, ax=None, title=None, labels=True):
    """One map panel: the chosen paths (default: all) on the borough outlines, the bands in `highlight` in colour and
    the others in gray (default: every band in colour), the ASOS gauges, the PWS, COSMOS, and `box` dashed."""
    meta = chosen if chosen is not None else P.sublinks()
    lat0, lat1, lon0, lon1 = 40.57, 40.90, -74.08, -73.72
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 8 * (lat1 - lat0) / ((lon1 - lon0) / ASP)))
    boroughs(ax)
    if labels:
        for txt, (la, lo) in {"MANHATTAN": (40.792, -73.985), "BROOKLYN": (40.628, -73.925), "QUEENS": (40.74, -73.80),
                              "BRONX": (40.862, -73.865), "STATEN IS.": (40.585, -74.07)}.items():
            ax.text(lo, la, txt, fontsize=8, color="0.55", ha="center", style="italic", zorder=0.6)
    hl = set(highlight) if highlight else set(P.BANDS)
    draw_paths(ax, meta[~meta.band.isin(hl)], lw=0.8, gray=True, zorder=1)
    draw_paths(ax, meta[meta.band.isin(hl)], lw=1.2, zorder=3)
    st = om_.om.io.asos_stations()
    ax.scatter(st.lon, st.lat, marker="^", s=70, c="k", zorder=6)
    for i, r in st.iterrows():
        if lon0 < r.lon < lon1 and lat0 < r.lat < lat1:
            ax.text(r.lon + 0.006, r.lat, i, fontsize=9, va="center", zorder=7, path_effects=HALO)
    if pws is not None:
        ax.scatter(pws.lon, pws.lat, s=16, c="#6A3D9A", alpha=0.85, lw=0, zorder=5)
    ax.scatter(COSMOS[1], COSMOS[0], marker="*", s=200, c="#FFD23F", edgecolors="k", linewidths=0.7, zorder=7)
    if box is not None:
        ax.add_patch(plt.Rectangle((box[2], box[0]), box[3] - box[2], box[1] - box[0], fill=False, ec="k", lw=1.2,
                                   ls="--", zorder=8))
    km = 5 / (111.0 * np.cos(np.deg2rad(40.73)))
    ax.plot([lon1 - 0.01 - km, lon1 - 0.01], [lat0 + 0.01] * 2, color="k", lw=3, solid_capstyle="butt")
    ax.text(lon1 - 0.01 - km / 2, lat0 + 0.015, "5 km", ha="center", fontsize=9)
    ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1), aspect=ASP, xticks=[], yticks=[])
    if title:
        ax.set_title(title, fontsize=11, loc="left")
    return ax


def overview(chosen, highlight=("V-low", "V-high"), pws=None, box=None, name="explorer_map"):
    """Two maps side by side: every chosen path in colour (left), and the `highlight` bands in colour with the
    rest in gray (right)."""
    fig, axes = plt.subplots(1, 2, figsize=(17, 8.6))
    n = chosen.cml_id.nunique()
    network_map(chosen, None, pws, box, axes[0], f"All chosen paths ({n})")
    names = ", ".join(P.LABEL[b] for b in highlight)
    k = chosen[chosen.band.isin(highlight)].cml_id.nunique()
    network_map(chosen, highlight, pws, box, axes[1], f"Highlighted: {names} ({k} paths)", labels=False)
    axes[1].legend(handles=_legend(axes[1], chosen, None, pws), loc="upper left", bbox_to_anchor=(1.01, 1.0),
                   fontsize=9, frameon=False)
    fig.tight_layout()
    _save(fig, name)
    return fig


def density(chosen, box, highlight=("V-low", "V-high"), cell_km=0.5, name="explorer_density", area_name="the area"):
    """Path density (paths crossing each cell, per km²) in `box`: every chosen band (left) and the `highlight`
    bands (right), each with its paths drawn thin on top."""
    lat0, lat1, lon0, lon1 = box
    fig, axes = plt.subplots(1, 2, figsize=(15, 7 * (lat1 - lat0) / ((lon1 - lon0) / ASP) + 0.6))
    parts = [("all bands", chosen), (", ".join(P.LABEL[b] for b in highlight), chosen[chosen.band.isin(highlight)])]
    for ax, (lab, m) in zip(axes, parts):
        boroughs(ax)
        xe, ye, D = path_density(m, box, cell_km=cell_km)
        im = ax.pcolormesh(xe, ye, D, cmap="viridis", zorder=1)
        for r in m.drop_duplicates("cml_id").itertuples():
            ax.plot([r.site_0_lon, r.site_1_lon], [r.site_0_lat, r.site_1_lat], color="w", lw=0.5, alpha=0.7, zorder=2)
        fig.colorbar(im, ax=ax, label=f"paths per km² ({cell_km} km cells)", shrink=0.8)
        ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1), aspect=ASP)
        ax.tick_params(labelsize=8)
        ax.set_title(f"{area_name}, {lab}: {m.cml_id.nunique()} paths", loc="left", fontsize=10)
    fig.tight_layout()
    _save(fig, name)
    return fig


def zoom_map(chosen, sel, pws=None, highlight=None, name="explorer_zoom"):
    """The selected area on street-level tiles (if contextily is installed, else the borough outlines): the chosen
    paths (the `highlight` bands in colour, the rest gray), the gauges and the PWS."""
    lat0, lat1, lon0, lon1 = sel.box()
    fig, ax = plt.subplots(figsize=(9, 9 * (lat1 - lat0) / ((lon1 - lon0) / ASP)))
    ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1))
    try:
        import contextily as cx
        cx.add_basemap(ax, crs="EPSG:4326", source=cx.providers.Esri.WorldGrayCanvas, attribution_size=6)
    except Exception as err:                      # no contextily, or no connection to the tile server
        print(f"street tiles not available ({err.__class__.__name__}): drawing the borough outlines instead")
        boroughs(ax)
    hl = set(highlight) if highlight else set(P.BANDS)
    draw_paths(ax, chosen[~chosen.band.isin(hl)], lw=0.9, gray=True, zorder=2)
    draw_paths(ax, chosen[chosen.band.isin(hl)], lw=1.5, zorder=3)
    st = om_.om.io.asos_stations()
    ax.scatter(st.lon, st.lat, marker="^", s=90, c="k", zorder=6)
    if pws is not None:
        ax.scatter(pws.lon, pws.lat, s=45, c="#6A3D9A", edgecolor="w", zorder=5)
    ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1), aspect=ASP)
    ax.tick_params(labelsize=8)
    ax.legend(handles=_legend(ax, chosen, highlight, pws), loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=9,
              frameon=False)
    ax.set_title(f"{sel.area}: the chosen paths, the gauges and the PWS", loc="left")
    _save(fig, name)
    return fig


def interactive_map(chosen, pws=None, radar=True, highlight=None):
    """A zoomable map (folium / Leaflet) with one layer per band, the ASOS gauges, the PWS, COSMOS and the radar grid,
    each switched on and off in the layer menu (top right); hover a path for its id, frequency, length and borough.
    `highlight`: only these bands are switched on at the start."""
    try:
        import folium
    except ImportError:
        print("The interactive map is optional: pip install folium==0.20.0, then run this cell again.")
        return None
    m = folium.Map(location=[40.71, -73.95], zoom_start=12, tiles="cartodbpositron", control_scale=True)
    hl = set(highlight) if highlight else set(P.BANDS)
    for b in P.BANDS:
        q = chosen[chosen.band == b]
        fg = folium.FeatureGroup(name=f"{P.LABEL[b]} ({q.cml_id.nunique()} paths)", show=b in hl)
        for r in q.itertuples():
            folium.PolyLine([(r.site_0_lat, r.site_0_lon), (r.site_1_lat, r.site_1_lon)], color=P.COLOR[b],
                            weight=2 if b == "sub6" else 4, opacity=0.8,
                            tooltip=f"cml {r.cml_id} {r.sublink_id}: {r.freq_ghz:.2f} GHz, {r.length_km:.2f} km, "
                                    f"{r.borough or 'outside NYC'}").add_to(fg)
        fg.add_to(m)
    fg = folium.FeatureGroup(name="ASOS gauges")
    for i, r in om_.om.io.asos_stations().iterrows():
        folium.RegularPolygonMarker((r.lat, r.lon), number_of_sides=3, radius=8, color="k", fill=True, fill_opacity=1,
                                    tooltip=f"ASOS {i}").add_to(fg)
    fg.add_to(m)
    if pws is not None:
        fg = folium.FeatureGroup(name=f"PWS ({len(pws)})")
        for i, r in pws.iterrows():
            folium.CircleMarker((r.lat, r.lon), radius=4, color="#6A3D9A", fill=True, fill_opacity=0.9,
                                tooltip=f"PWS {i}").add_to(fg)
        fg.add_to(m)
    fg = folium.FeatureGroup(name="COSMOS testbed")
    folium.Marker(COSMOS, tooltip="COSMOS testbed (01_experiments)", icon=folium.Icon(color="orange", icon="star")).add_to(fg)
    fg.add_to(m)
    if radar:
        r0 = P.radar_day("rain", "2024-03-23")
        lo, la = r0.lon.values, r0.lat.values
        fg = folium.FeatureGroup(name="radar grid (MRMS, 1 km)", show=False)
        for x in lo[::1]:
            folium.PolyLine([(la.min(), x), (la.max(), x)], color="#555", weight=0.5, opacity=0.4).add_to(fg)
        for y in la[::1]:
            folium.PolyLine([(y, lo.min()), (y, lo.max())], color="#555", weight=0.5, opacity=0.4).add_to(fg)
        fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    return m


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
    try:
        import ipywidgets as W
    except ImportError:
        print("The widgets are optional: pip install ipywidgets, then run this cell again (in JupyterLab).")
        return None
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
    (UTC), hours, kind (rain, mixed, wet snow, dry snow: the mean wet-bulb of the event above / at or below -2 deg C), mean temperature and wet-bulb, gauge total (mm, the
    median of the ASOS gauges with data in the event, liquid equivalent; days a gauge disagrees with its GHCN daily
    total are left out, pipeline.gauge_minutes), the data era (1-min or polled) and the radar day if there is one."""
    ev = om_.paper_events().copy()
    ev["kind"] = ev.kind.replace({"warm snow": "wet snow", "cold snow": "dry snow"})   # as the labels: split at T_w = -2 deg C
    g = P.gauge_minutes(ev.start.min(), ev.end.max())                      # checked per day against GHCN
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


KIND_COLOR = {"rain": "#2E6FB0", "mixed": "#8e44ad", "wet snow": "#17becf", "dry snow": "#7f8c8d"}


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


# ------------------------------------------------------------------------------------------------- gauges failing

def gauge_failure(start="2026-01-20", end="2026-02-15", name="explorer_gauge_failure"):
    """When the reference fails: the ASOS 1-min gauges against each station's GHCN daily total around the snow of
    25 Jan 2026. Top: daily totals per station (bars: ASOS 1-min summed; dots: GHCN daily); days pipeline.gauge_minutes
    drops are hatched. Bottom: the raw 1-min accumulation at each station, and the record's flag (2 = the station's
    month disagrees with the radar by more than 3x)."""
    ds = om_.om.io.asos(start, end, only_ok=False)
    raw = ds.rainfall_amount.to_pandas().T
    flag = ds.rainfall_flag.to_pandas().T
    kept = P.gauge_minutes(start, end)
    g = pd.read_csv(P.fetch("openmesh") / "data" / "weather" / "ghcn" / "ghcn_daily.csv", parse_dates=["date"])
    g = g.pivot_table(index="date", columns="asos_id", values="precipitation_mm").loc[start:end]
    day = raw.resample("1D").sum(min_count=60)
    dropped = day.notna() & kept.resample("1D").count().reindex(day.index).fillna(0).eq(0)
    st = ["NYC", "LGA", "EWR", "JFK", "TEB"]
    col = dict(zip(st, ["#C0392B", "#E67E22", "#8E44AD", "#2E6FB0", "#16A085"]))
    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True, gridspec_kw=dict(height_ratios=[1.3, 1]))
    w = 0.16
    for i, s in enumerate(st):
        x = day.index + pd.Timedelta(hours=24 * (i - 2) * w)
        bad = dropped[s].values
        axes[0].bar(x[~bad], day[s].values[~bad], width=w, color=col[s], label=f"{s} ASOS 1-min")
        axes[0].bar(x[bad], day[s].values[bad], width=w, color="none", edgecolor=col[s], hatch="////", lw=0.8)
        if s in g:
            axes[0].scatter(g.index + pd.Timedelta(hours=24 * (i - 2) * w), g[s], color=col[s], edgecolor="k", s=22, zorder=5)
    from matplotlib.patches import Patch
    hd, lb = axes[0].get_legend_handles_labels()
    hd += [Patch(facecolor="none", edgecolor="k", hatch="////"), Line2D([], [], ls="", marker="o", mfc="w", mec="k")]
    lb += ["day dropped (disagrees with GHCN)", "GHCN daily total"]
    axes[0].set(ylabel="daily total (mm, log)", yscale="symlog")
    axes[0].legend(hd, lb, fontsize=8, ncol=4, loc="upper right")
    axes[0].set_title("ASOS 1-min gauges vs. their GHCN daily totals: the heated gauges keep reporting after the snow",
                      loc="left", fontsize=10)
    for s in st:
        c = raw[s].fillna(0).cumsum()
        axes[1].plot(c.index, c, color=col[s], lw=1.6, label=s)
    axes[1].axvspan(pd.Timestamp("2026-01-25 10:00"), pd.Timestamp("2026-01-26 06:00"), color="#7f8c8d", alpha=0.2,
                    label="the snowstorm (METAR)")
    axes[1].set(ylabel="raw 1-min accumulation (mm)")
    axes[1].legend(fontsize=8, ncol=6, loc="upper left")
    axes[1].set_title("The raw 1-min data accumulated: NYC, LGA and EWR keep counting for two weeks after the snow",
                      loc="left", fontsize=10)
    fig.tight_layout()
    _save(fig, name)
    t = pd.DataFrame({"ASOS raw (mm)": day.loc[start:end].sum(), "kept (mm)": kept.resample("1D").sum(min_count=60).sum(),
                      "GHCN (mm)": g.sum(), "days dropped": dropped.sum(),
                      "record flag 2 (share of minutes)": (flag == 2).mean()}).reindex(st)
    return t.round(1)


# ------------------------------------------------------------------------------------------------- sensor maps

RAIN_BOUNDS = [0.1, 0.2, 0.5, 1, 2, 4, 7, 10, 20]          # mm/h, one scale for every sensor (as the original studies)
RAIN_CMAP = mpl.colormaps["turbo"]
RAIN_NORM = mpl.colors.BoundaryNorm(RAIN_BOUNDS, RAIN_CMAP.N, extend="both")


def _scale_bar(ax, lon1, lat0, km=5, frac=0.06):
    w = km / (111.32 * np.cos(np.deg2rad(lat0)))
    x1 = lon1 - 0.01
    ax.plot([x1 - w, x1], [lat0 + 0.006] * 2, color="k", lw=2.5, solid_capstyle="butt", zorder=9)
    ax.text(x1 - w / 2, lat0 + 0.009, f"{km} km", ha="center", va="bottom", fontsize=7, zorder=9, path_effects=HALO)


def sensor_maps(hours, box, fields, links=None, points=None, radar_full=None, title="", name="sensor_maps"):
    """Hour-by-hour rain maps, one row per sensor, one column per hour, all on one colour scale (mm/h).
    fields: {row name: function(hour) -> DataArray (lat, lon)}; links: the paths drawn on the link row; points:
    (lat, lon) of the stations drawn on their row, as {row name: DataFrame}; radar_full: function(hour) -> the whole
    radar field, drawn as a last row with the box in red."""
    rows = list(fields) + (["radar, all NYC"] if radar_full is not None else [])
    lat0, lat1, lon0, lon1 = box
    asp = (lat1 - lat0) / ((lon1 - lon0) / ASP)
    fig, axes = plt.subplots(len(rows), len(hours), figsize=(2.15 * len(hours) + 1.2, 2.15 * asp * len(rows) + 0.6),
                             squeeze=False)
    for j, h in enumerate(hours):
        for i, r in enumerate(rows):
            ax = axes[i, j]
            if r == "radar, all NYC":
                F = radar_full(h)
                boroughs(ax, fc="none", ec="0.25", zorder=3, lw=0.7)
                ax.pcolormesh(F.lon, F.lat, F.where(F >= 0.1), cmap=RAIN_CMAP, norm=RAIN_NORM, shading="nearest", zorder=1)
                ax.add_patch(plt.Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0, fill=False, ec="r", lw=1.4))
                ax.set(xlim=(float(F.lon.min()), float(F.lon.max())), ylim=(float(F.lat.min()), float(F.lat.max())))
            else:
                F = fields[r](h)
                boroughs(ax, fc="none", ec="0.25", zorder=3, lw=0.7)
                ax.pcolormesh(F.lon, F.lat, F.where(F >= 0.1), cmap=RAIN_CMAP, norm=RAIN_NORM, shading="nearest", zorder=1)
                if links is not None and r.startswith("links"):
                    for q in links.itertuples():
                        ax.plot([q.site_0_lon, q.site_1_lon], [q.site_0_lat, q.site_1_lat], color="k", lw=1.2)
                if points and r in points:
                    ax.scatter(points[r].lon, points[r].lat, s=8, c="k", marker="^" if "gauge" in r else "o", lw=0)
                ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1))
                _scale_bar(ax, lon1, lat0)
            ax.set(aspect=ASP, xticks=[], yticks=[])
            if i == 0:
                ax.set_title(f"{pd.Timestamp(h):%H:%M} UTC", fontsize=10, fontweight="bold")
            if j == 0:
                ax.set_ylabel(r, fontsize=10, fontweight="bold")
    cax = fig.add_axes([0.92, 0.15, 0.012, 0.7])
    fig.colorbar(mpl.cm.ScalarMappable(RAIN_NORM, RAIN_CMAP), cax=cax, label="rain rate (mm/h, 1-h mean)")
    fig.subplots_adjust(left=0.05, right=0.9, wspace=0.05, hspace=0.06, top=0.9)
    if title:
        fig.suptitle(title, fontsize=12)
    _save(fig, name)
    return fig


# ------------------------------------------------------------------------------------------------- progress
from common import timed as _timed

for _name, _label in {
        "events": "the event catalogue (METAR classes, gauge totals, radar days)", "storm_view": "the chosen links through the event",
        "gauge_failure": "ASOS gauges vs. GHCN around the 25 Jan 2026 snow", "overview": "drawing the network maps",
        "density": "path density", "zoom_map": "drawing the zoom map", "interactive_map": "building the interactive map",
        "sensor_maps": "drawing the sensor maps"}.items():
    globals()[_name] = _timed(_label)(globals()[_name])
