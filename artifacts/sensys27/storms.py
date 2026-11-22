"""Helpers for 04_storm_workflow.ipynb: one storm from start to end, beyond the paper's figures.

Maps, link choice with simple window checks, the storm across the network and on one path, baselines and recovery,
rain from the links against radar, gauges and personal weather stations (PWS, with the OpenSense PWS checks of
pypwsqc), and the same chain on snow. The notebook shows each step in its own cells; this module holds what several
cells reuse. Times are UTC unless a label says ET.
"""
import os
import warnings

import numpy as np
import pandas as pd
import xarray as xr

os.environ.setdefault("TQDM_DISABLE", "1")
warnings.filterwarnings("ignore")

import openmesh as om_
from common import fetch

BAND_OF = [(0, 10_000, "C5"), (20_000, 30_000, "K24"), (50_000, 100_000, "V60")]
COLOR = {"C5": "#2E6FB0", "K24": "#2ca02c", "V60": "#C0392B"}
LAT0 = 40.7                                            # metres per degree for small NYC distances
M_LON, M_LAT = 111_320 * np.cos(np.deg2rad(LAT0)), 110_540


def band(freq_mhz):
    for lo, hi, b in BAND_OF:
        if lo <= freq_mhz < hi:
            return b
    return None


# ------------------------------------------------------------------------------------------------- the paths

def paths():
    """One row per path (cml_id): its highest-frequency radio (the record's top sublink), band, length, end points,
    mid point and polarization."""
    from openmesh_tools import io
    ds = io.open_links()
    top = io.top_sublink().to_pandas()
    m = om_.sublink_meta().set_index(["cml_id", "sublink_id"])
    rows = []
    for c, s in top.items():
        if (str(c), str(s)) not in m.index:               # 2.1.0's top_sublink() names sublink_1 also on the four
            s = m.loc[str(c)].frequency.idxmax()          # paths without one (70, 117, 318, 338): take the highest
        r = m.loc[(str(c), str(s))]
        rows.append(dict(cml_id=str(c), sublink_id=str(s), frequency=float(r.frequency), length=float(r.length),
                         polarization=r.polarization, site_0_lat=r.site_0_lat, site_0_lon=r.site_0_lon,
                         site_1_lat=r.site_1_lat, site_1_lon=r.site_1_lon))
    p = pd.DataFrame(rows)
    p["band"] = p.frequency.map(band)
    p["lat"] = (p.site_0_lat + p.site_1_lat) / 2
    p["lon"] = (p.site_0_lon + p.site_1_lon) / 2
    return p.set_index("cml_id")


_LEVEL = {}


def levels(start, end):
    """The top-sublink level (rsl, else rsl_avg; dBm) of every path in [start, end): DataFrame time x cml_id.
    Cached: a day of all paths takes about 25 s to read."""
    key = (str(start), str(end))
    if key not in _LEVEL:
        from openmesh_tools import io
        ds = io.open_links()
        x = io.select_top(ds[["rsl", "rsl_avg"]].sel(time=slice(start, pd.Timestamp(end) - pd.Timedelta("1s")))).load()
        x = om_.fill(x) if "sublink_id" in x.dims else x
        lv = x.rsl.fillna(x.rsl_avg).transpose("time", "cml_id").to_pandas()
        lv.columns = lv.columns.astype(str)
        _LEVEL[key] = lv
    return _LEVEL[key]


def sublink_level(cml, sub, start, end):
    """Both level variables of one sublink, rsl else rsl_avg (Series, dBm), and rsl_max (Series)."""
    from openmesh_tools import io
    x = io.open_links()[["rsl", "rsl_avg", "rsl_max"]].sel(cml_id=[str(cml)], sublink_id=[sub],
                                                          time=slice(start, end)).load()
    x = om_.fill(x).isel(cml_id=0, sublink_id=0).to_dataframe()
    return x["rsl"].fillna(x["rsl_avg"]).rename("level"), x["rsl_max"]


# ------------------------------------------------------------------------------------------------- 2. checks

def window_checks(lv, wet, min_cover=0.9, max_dry_std=1.5, stuck_hours=6, max_step=6.0):
    """Simple checks of every path in a window (lv: time x cml_id levels; wet: boolean Series on lv.index).
    coverage: share of stamps with a value; dry_std: standard deviation (dB) of the dry stamps around their 1-h
    median (noise when nothing happens); stuck_h: longest run (h) of an unchanged value; step_db: jump of the dry
    median between the first and the last third of the window (a level step, e.g. a re-aligned antenna).
    Returns one row per path with the values and a column per failed check."""
    step = (lv.index[1] - lv.index[0]) if len(lv) > 1 else pd.Timedelta("1min")
    dry = lv[~wet.reindex(lv.index).fillna(True).values]
    noise = (dry - dry.rolling("1h", min_periods=3).median()).std()
    same = lv.diff().eq(0) & lv.notna()
    runs = {}
    for c in lv:
        s = same[c].values
        best = cur = 0
        for v in s:
            cur = cur + 1 if v else 0
            best = max(best, cur)
        runs[c] = best * step / pd.Timedelta("1h")
    n = len(dry)
    third = max(n // 3, 1)
    jump = (dry.iloc[-third:].median() - dry.iloc[:third].median()).abs()
    t = pd.DataFrame({"coverage": lv.notna().mean(), "dry_std": noise, "stuck_h": pd.Series(runs),
                      "step_db": jump})
    t["low coverage"] = t.coverage < min_cover
    t["noisy when dry"] = t.dry_std > max_dry_std
    t["stuck value"] = t.stuck_h >= stuck_hours
    t["level step"] = t.step_db > max_step
    t["kept"] = ~t[["low coverage", "noisy when dry", "stuck value", "level step"]].any(axis=1)
    return t


# ------------------------------------------------------------------------------------------------- weather

def asos_rate(start, end, ids=("NYC", "LGA", "JFK", "EWR", "TEB"), freq="15min"):
    """ASOS 1-min rain summed to `freq` and expressed in mm/h (DataFrame time x station)."""
    g = om_.asos_frame(start, end, ids, "rainfall_amount")
    return g.resample(freq).sum(min_count=1) * (pd.Timedelta("1h") / pd.Timedelta(freq))


def gauge_wet(index, start, end, pad="1h"):
    """Wet where any ASOS gauge reports rain, widened by `pad` on both sides."""
    g = om_.asos_frame(start, end, ("NYC", "LGA", "JFK", "EWR", "TEB"), "rainfall_amount").max(axis=1)
    w = (g > 0).astype(float).rolling(pad, center=True, min_periods=1).max() > 0
    return w.reindex(index, method="nearest", tolerance=pd.Timedelta("10min")).fillna(False).astype(bool)


def metar_class(start, end):
    """The paper's precipitation class from METAR (dry / rain / mixed / snow), 10-min steps."""
    return om_.city_phase().loc[start:end]


def radar_day(kind, day):
    from openmesh_tools import io
    return io.radar(kind, day)


def radar_on_path(r, row, var="rainfall_amount_15min"):
    """A radar field averaged over the grid cells the path crosses (the record's radar_along_link), in mm/h."""
    from openmesh_tools import analysis
    da = r[var].rename({[d for d in r[var].dims if d.startswith("time")][0]: "time"})
    s = analysis.radar_along_link(da, row.site_0_lat, row.site_0_lon, row.site_1_lat, row.site_1_lon)
    per_h = {"rainfall_amount_15min": 4.0, "rainfall_amount_1h": 1.0}.get(var, 1.0)
    return s * per_h


def kokx_class_on_path(day, kind, row):
    """KOKX hydrometeor class (NOAA HHC codes) along the path, the most frequent code per 10-min stamp."""
    from openmesh_tools import io
    k = io.radar_kokx(kind, day).hydrometeor_class
    tdim = [d for d in k.dims if d.startswith("time")][0]
    lats = np.linspace(row.site_0_lat, row.site_1_lat, 15)
    lons = np.linspace(row.site_0_lon, row.site_1_lon, 15)
    v = np.stack([k.sel(lat=a, lon=b, method="nearest").values for a, b in zip(lats, lons)], axis=1)
    mode = [pd.Series(r[(r != 255) & np.isfinite(r)]).mode().iloc[0] if ((r != 255) & np.isfinite(r)).any() else np.nan
            for r in v]
    return pd.Series(mode, index=pd.DatetimeIndex(k[tdim].values))


HHC = {10: "biological", 20: "ground clutter", 30: "ice crystals", 40: "dry snow", 50: "wet snow",
       60: "light/moderate rain", 70: "heavy rain", 80: "big drops", 90: "graupel", 100: "hail/rain", 110: "large hail",
       120: "giant hail", 140: "unknown", 150: "range folded"}


# ------------------------------------------------------------------------------------------------- 4. baselines

def wet_rolling_std(level, window="60min", threshold=0.8):
    sd = level.rolling(window, center=True, min_periods=5).std()
    return sd > threshold


def baseline_rolling(level, window="24h"):
    """Centred rolling median of all stamps (the record's simple proxy): no wet / dry needed, but a long event
    pulls it down."""
    return level.rolling(window, center=True, min_periods=10).median()


def baseline_dry_median(level, wet, window="6h", hold="72h"):
    """Median of the dry stamps of the past `window`, held through wet spells (at most `hold`)."""
    ok = (~wet.reindex(level.index).fillna(False)) & level.notna()
    med = level.where(ok).rolling(window, min_periods=10).median()
    med = med.where(ok)
    return med.ffill(limit=max(1, int(pd.Timedelta(hold) / (level.index[1] - level.index[0]))))


def baseline_constant(level, wet, n_last=30):
    """pycomlink's constant baseline: the mean of the last `n_last` dry values, held through each wet spell."""
    from pycomlink.processing.baseline import baseline_constant as bc
    w = wet.reindex(level.index).fillna(False).values
    return pd.Series(bc(level.ffill().bfill().values.astype(float), w, n_average_last_dry=n_last), index=level.index)


def event_block(start, end, after, gap="3h"):
    """Start and end (UTC) of the first precipitation block at the ASOS gauges after `after`: 10-min steps with
    precipitation at any gauge, ending at the first dry gap longer than `gap`."""
    g = asos_rate(start, end, freq="10min").max(axis=1)
    w = g[g > 0].loc[after:]
    cut = w.index[(w.index.to_series().diff() > pd.Timedelta(gap)).values]
    t1 = w.index[w.index < cut[0]][-1] if len(cut) else w.index[-1]
    return w.index[0], t1 + pd.Timedelta("10min")


def baseline_pre_event(level, t0, pre="12h"):
    """One number per path: the median level of the `pre` hours before the event starts (the paper's Fig 14
    baseline). Unlike a moving baseline it does not follow a link that stays low after the event."""
    return level.loc[pd.Timestamp(t0) - pd.Timedelta(pre):pd.Timestamp(t0)].median()


def recovery_hours(A, end, within=1.0, hold="30min"):
    """Hours after `end` until the attenuation A stays below `within` dB for `hold`; NaN if it never does."""
    a = A.loc[pd.Timestamp(end):]
    if a.empty:
        return np.nan
    ok = (a < within).astype(float)
    n = max(1, int(pd.Timedelta(hold) / (a.index[1] - a.index[0]))) if len(a) > 1 else 1
    good = ok.rolling(n, min_periods=n).min() == 1
    if not good.any():
        return np.nan
    t = good.idxmax() - pd.Timedelta(hold)
    return max(0.0, (t - pd.Timestamp(end)) / pd.Timedelta("1h"))


# ------------------------------------------------------------------------------------------------- 5. rain

def rain_rate(A, row, waa=None):
    """Rain rate (mm/h) from attenuation A (dB) of one path: optional wet-antenna correction (pycomlink, Leijnse et
    al. 2008), then the ITU-R P.838 power law (pycomlink.calc_R_from_A)."""
    from pycomlink.processing import k_R_relation, wet_antenna
    a = np.clip(np.asarray(A, float), 0, None)
    f_ghz, L_km = row.frequency / 1e3, row.length / 1e3
    pol = "V" if str(row.polarization).lower().startswith("v") else "H"
    if waa == "leijnse":
        a = np.clip(a - wet_antenna.waa_leijnse_2008_from_A_obs(a, f_ghz * 1e9, pol, L_km), 0, None)
    return pd.Series(k_R_relation.calc_R_from_A(a, L_km, f_GHz=f_ghz, pol=pol, R_min=0.1), index=A.index)


def link_rain_table(lv, P, wet, waa=None):
    """Rain rate (mm/h) of every path in lv (time x cml_id), with the dry-median baseline and wet flag `wet`."""
    out = {}
    for c in lv:
        base = baseline_dry_median(lv[c], wet)
        A = (base - lv[c]).clip(lower=0)
        A = A.where(wet.reindex(A.index).fillna(False), 0.0)   # rain only in wet stamps
        out[c] = rain_rate(A.fillna(0), P.loc[c], waa=waa).where(lv[c].notna())
    return pd.DataFrame(out)


def totals_mm(rate, start, end):
    """Rain total (mm) per column of a rate table (mm/h) in [start, end)."""
    r = rate.loc[start:pd.Timestamp(end) - pd.Timedelta("1s")]
    dt = (r.index[1] - r.index[0]) / pd.Timedelta("1h")
    return r.sum() * dt


# ------------------------------------------------------------------------------------------------- 6. PWS

def pws_record():
    """The OpenMesh PWS record (Zenodo, by DOI, md5-checked): every station's 5-min rain (mm) as one Dataset
    (id x time) with lon / lat and metre coordinates x / y for distances."""
    import netCDF4
    d = fetch("pws")
    f = d / "pws_wu_os.nc"
    with netCDF4.Dataset(f) as n:                       # closed before xarray opens the groups (HDF5 handles)
        groups = list(n.groups)
    parts = []
    for g in groups:
        with xr.open_dataset(f, group=g) as q:
            q = q[["rainfall_amount"]].load()
        s = q.rainfall_amount.isel(id=0).to_series().resample("5min").sum(min_count=1)
        parts.append(xr.DataArray(s.values[None, :], dims=("id", "time"),
                                  coords=dict(id=[g], time=s.index.values, lon=("id", q.lon.values),
                                              lat=("id", q.lat.values))))
    ds = xr.concat(parts, "id", join="outer").to_dataset(name="rainfall")
    return ds.assign_coords(x=("id", ds.lon.values * M_LON), y=("id", ds.lat.values * M_LAT))


def pws_qc(ds, max_distance=10e3):
    """The OpenSense PWS checks (pypwsqc, after de Vos et al. 2019): faulty zeros (FZ), high influx (HI) and station
    outlier (SO), each against the median of the stations within `max_distance`. Flag 1 = failed, 0 = passed,
    -1 = not evaluated. Returns the dataset with fz_flag, hi_flag, so_flag."""
    import poligrain as plg
    import pypwsqc.flagging as fl
    dm = plg.spatial.calc_point_to_point_distances(ds, ds)
    q = fl.fz_filter(ds.copy(), nint=6, n_stat=5, distance_matrix=dm, max_distance=max_distance)
    q = fl.hi_filter(q, hi_thres_a=0.4, hi_thres_b=10, nint=6, n_stat=5, distance_matrix=dm, max_distance=max_distance)
    q = fl.so_filter(q, evaluation_period=8064, mmatch=200, gamma=0.15, n_stat=5, distance_matrix=dm,
                     max_distance=max_distance)
    return q


def nearest(points, lat, lon):
    """The nearest row of `points` (lat / lon columns) to a point, with its distance in km."""
    d = np.hypot((points.lat - lat) * M_LAT, (points.lon - lon) * M_LON) / 1e3
    i = d.idxmin()
    return i, float(d[i])
