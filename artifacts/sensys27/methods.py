"""Helpers for 03_methods.ipynb: picking links, wet / dry classification, baselines, rain retrieval, detection.

The notebook shows each step in its own cells; this module only holds what several cells reuse. The OpenSense
community package pycomlink provides the constant baseline, the wet-antenna models and the k-R power law; the
rolling-standard-deviation wet / dry rule (Schleiss and Berne 2010) is three lines and written out here.
"""
import os
import warnings

import numpy as np
import pandas as pd

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TQDM_DISABLE", "1")              # pycomlink progress bars
warnings.filterwarnings("ignore")

import openmesh as om_

BANDS = {"sub-6 GHz": (0, 6_000), "K-band": (20_000, 30_000), "lower V-band": (57_000, 63_000),
         "upper V-band": (63_000, 71_000)}
BROOKLYN = dict(lat=(40.62, 40.72), lon=(-74.02, -73.90))


# ------------------------------------------------------------------------------------------------- 1. picking links

def sublinks(availability=True):
    """One row per sublink: the record's links_metadata.csv plus band, length in km and the path's availability."""
    from openmesh_tools import io as oio
    m = om_.sublink_meta(with_additional=False)
    m["band"] = None
    for b, (lo, hi) in BANDS.items():
        m.loc[(m.frequency >= lo) & (m.frequency < hi), "band"] = b
    m["length_km"] = m.length / 1e3
    m["lat"] = (m.site_0_lat + m.site_1_lat) / 2
    m["lon"] = (m.site_0_lon + m.site_1_lon) / 2
    if availability:
        m["path_availability"] = m.cml_id.astype(str).map(path_availability())
    return m


_AVAIL = {}


def path_availability():
    """Share of the record's time stamps with any signal value on the path, per cml_id: the record's
    link_meta(availability=True), computed 8 paths at a time (the file's chunks) so that it needs about 0.3 GB instead
    of reading the whole signal arrays at once (about 8 GB). Same values; cached after the first call (about 1 min)."""
    if "a" not in _AVAIL:
        from openmesh_tools import io as oio
        ds = om_.om.open_links()
        out = {}
        for i in range(0, ds.sizes["cml_id"], 8):
            part = ds.isel(cml_id=slice(i, i + 8))
            has = None
            for v in oio.SIGNALS:
                x = part[v].notnull().any("sublink_id")
                has = x if has is None else has | x
            out.update(zip(part.cml_id.values.astype(str), has.mean("time").values))
        _AVAIL["a"] = pd.Series(out, name="availability")
    return _AVAIL["a"]


def coverage(meta, start, end):
    """Share of 10-min steps with a value, per sublink, in [start, end) (UTC)."""
    ds = om_.om.open_links()
    x = om_.fill(ds[["rsl", "rsl_avg"]].sel(time=slice(start, end)).load())
    lv = x.rsl.fillna(x.rsl_avg).resample(time="10min").mean()
    share = lv.notnull().mean("time").to_pandas()            # cml_id x sublink_id
    return pd.Series([float(share.loc[str(c), s]) for c, s in zip(meta.cml_id, meta.sublink_id)], index=meta.index)


def one_per_path(meta, by="coverage"):
    """Keep one sublink per path (cml_id): the one with the highest `by`."""
    return meta.sort_values(by, ascending=False).drop_duplicates("cml_id")


def draw_picks(meta, ax=None, title=None):
    """The record's paths in light gray and the picked sublinks on top, coloured by band."""
    import matplotlib.pyplot as plt
    from openmesh_tools import io as oio, plots
    ax = plots.map_axes(ax, figsize=(7, 7))
    plots.draw_links(ax, oio.link_meta().assign(band="C5"), lw=0.5, label=False)
    col = {"sub-6 GHz": "#2E6FB0", "K-band": "#2ca02c", "lower V-band": "#ff7f0e", "upper V-band": "#C0392B"}
    for b, q in meta.groupby("band"):
        for r in q.itertuples():
            ax.plot([r.site_0_lon, r.site_1_lon], [r.site_0_lat, r.site_1_lat], color=col[b], lw=2.5, zorder=4)
        ax.plot([], [], color=col[b], lw=2.5, label=f"{b} ({len(q)})")
    ax.legend(loc="lower right", fontsize=8)
    if title:
        ax.set_title(title, fontsize=10)
    return ax


# ------------------------------------------------------------------------------------------------- 2. time series

def raw(cml, sub, start, end):
    """The record's three level variables of one sublink (DataFrame, UTC): rsl, rsl_avg, rsl_max."""
    ds = om_.om.open_links()
    x = ds[["rsl", "rsl_avg", "rsl_max"]].sel(cml_id=[str(cml)], sublink_id=[sub], time=slice(start, end)).load()
    x = om_.fill(x).isel(cml_id=0, sublink_id=0)
    return x.to_dataframe()[["rsl", "rsl_avg", "rsl_max"]]


# ------------------------------------------------------------------------------------------------- 3. wet / dry

def wet_gauges(index, start, end, ids=("NYC", "LGA", "JFK"), pad="1h"):
    """Wet where any ASOS gauge reports precipitation, widened by `pad` on both sides."""
    r = om_.asos_frame(start, end, ids, "rainfall_amount").max(axis=1)
    w = (r > 0).astype(float).rolling(pad, center=True, min_periods=1).max() > 0
    return w.reindex(index, method="nearest", tolerance=pd.Timedelta("10min")).fillna(False).astype(bool)


def wet_metar(index):
    """The paper's wet steps: METAR / SPECI class at LGA, JFK (and NYC from July 2024) is rain, mixed or snow, +-1 h."""
    w = om_.wet_mask()
    return w.reindex(index, method="ffill").fillna(False).astype(bool)


def wet_rolling_std(level, window="60min", threshold=0.8):
    """Schleiss and Berne (2010): wet where the rolling standard deviation of the level exceeds `threshold` (dB)."""
    sd = level.rolling(window, center=True, min_periods=5).std()
    return sd > threshold, sd


def scores(flag, ref):
    """Hit rate, false-alarm ratio and accuracy of a wet flag against a reference wet flag."""
    j = pd.concat([flag.astype(bool), ref.astype(bool)], axis=1, join="inner").dropna()
    f, r = j.iloc[:, 0], j.iloc[:, 1]
    tp, fp, fn, tn = (f & r).sum(), (f & ~r).sum(), (~f & r).sum(), (~f & ~r).sum()
    return dict(hit_rate=tp / max(tp + fn, 1), false_alarm_ratio=fp / max(tp + fp, 1),
                accuracy=(tp + tn) / max(len(j), 1), wet_share_ref=r.mean(), wet_share_flag=f.mean())


# ------------------------------------------------------------------------------------------------- 4. baselines

def baseline_pre_event(level, start, wet, pre="6h"):
    """The paper's Fig 14 baseline: median of the dry steps in the `pre` hours before the event (one number)."""
    x = level.loc[pd.Timestamp(start) - pd.Timedelta(pre): pd.Timestamp(start) - pd.Timedelta("1min")]
    x = x[~wet.reindex(x.index).fillna(True).values]
    return float(x.median()) if x.notna().sum() >= 3 else np.nan


def baseline_dynamic(level, wet, window="12h", hold="72h"):
    """The paper's Sec 3.2 baseline: median of the preceding `window` worth of dry samples (counted in samples),
    carried through wet spells for at most `hold`."""
    step = level.index[1] - level.index[0]
    n = int(pd.Timedelta(window) / step)
    ok = (~wet.reindex(level.index).fillna(False)) & level.notna()
    med = level[ok].rolling(n, min_periods=max(3, n // 4)).median().shift(1)
    return med.reindex(level.index).ffill(limit=int(pd.Timedelta(hold) / step))


def baseline_pycomlink(level, wet, n_average_last_dry=6):
    """pycomlink.processing.baseline.baseline_constant: the mean of the last dry values, held through each wet spell."""
    from pycomlink.processing.baseline import baseline_constant
    b = baseline_constant(level.values.astype(float), wet.reindex(level.index).fillna(False).values,
                          n_average_last_dry=n_average_last_dry)
    return pd.Series(b, index=level.index)


def baseline_rolling(level, window="24h"):
    """The record's own simple proxy (openmesh_tools.analysis.attenuation): centred 24-h rolling median of all steps."""
    return level.rolling(window, center=True, min_periods=10).median()


# ------------------------------------------------------------------------------------------------- 5. rain

def rain_rate(A, meta_row, waa=None):
    """Rain rate (mm/h) from attenuation A (dB) of one sublink: optional wet-antenna correction (pycomlink:
    'leijnse' 2008 or 'pastorek' 2021), then the ITU-R P.838 power law (pycomlink.calc_R_from_A)."""
    from pycomlink.processing import k_R_relation, wet_antenna
    a = np.clip(np.asarray(A, float), 0, None)
    f_ghz, L_km = meta_row.frequency / 1e3, meta_row.length / 1e3
    pol = "V" if str(meta_row.polarization).lower().startswith("v") else "H"
    if waa == "leijnse":
        a = a - wet_antenna.waa_leijnse_2008_from_A_obs(a, f_ghz * 1e9, pol, L_km)
    elif waa == "pastorek":
        a = a - wet_antenna.waa_pastorek_2021_from_A_obs(a, f_ghz * 1e9, pol, L_km)
    a = np.clip(a, 0, None)
    return pd.Series(k_R_relation.calc_R_from_A(a, L_km, f_GHz=f_ghz, pol=pol, R_min=0.1), index=A.index)


def gauges_day(start, end, ids=("NYC", "LGA", "JFK"), min_minutes=1200):
    """ASOS 1-min rain (mm) of the stations with at least `min_minutes` valid minutes in [start, end): DataFrame."""
    g = om_.asos_frame(start, end, ids, "rainfall_amount")
    g = g.loc[pd.Timestamp(start):pd.Timestamp(end) - pd.Timedelta("1min")]
    return g[[c for c in g if g[c].notna().sum() >= min_minutes]]


def nearby_wet(start, end, sublink="top", radius=15, min_links=3, min_cover=0.8):
    """pycomlink's nearby-link wet / dry (Overeem et al. 2016) for every path with 1-min data (to Apr 2025):
    15-min minimum level, short gaps filled (<= 1 h, the method's 24-h max fails on any gap), length in km.
    sublink="top": each path's highest-frequency radio, site_0 -> site_1 (the record's top_sublink()).
    Returns (wet DataFrame time x cml_id, number of paths)."""
    from pycomlink.processing.wet_dry.nearby_wetdry import nearby_wetdry, calc_distance_between_cml_endpoints
    ds = om_.om.open_links()
    if sublink == "top":
        x = om_.fill(om_.om.io.select_top(ds.rsl.sel(time=slice(start, end))).load())
    else:
        x = om_.fill(ds.rsl.sel(sublink_id=[sublink], time=slice(start, end)).load()).isel(sublink_id=0)
    pmin = x.resample(time="15min").min()
    pmin = pmin.where(pmin.notnull().mean("time") > min_cover, drop=True).interpolate_na("time", limit=4)
    pmin = pmin.assign_coords(length=pmin.length / 1000)                  # the method expects km
    c = pmin.cml_id
    dist = calc_distance_between_cml_endpoints(cml_ids=c.values, site_a_latitude=ds.site_0_lat.sel(cml_id=c),
                                               site_a_longitude=ds.site_0_lon.sel(cml_id=c),
                                               site_b_latitude=ds.site_1_lat.sel(cml_id=c),
                                               site_b_longitude=ds.site_1_lon.sel(cml_id=c))
    wet, _ = nearby_wetdry(pmin.transpose("cml_id", "time"), dist, radius=radius, min_links=min_links)
    return (wet.to_pandas().T > 0), int(c.size)


def nearest_asos(lat, lon):
    """The ASOS station nearest to a point."""
    from openmesh_tools import io as oio
    st = oio.asos_stations()                                   # index: station id; columns lat, lon
    d = np.hypot(st.lat - lat, (st.lon - lon) * np.cos(np.deg2rad(lat)))
    return str(d.idxmin())
