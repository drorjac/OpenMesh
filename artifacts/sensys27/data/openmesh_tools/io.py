"""Loading the OpenMesh record.

data/links/openmesh_links.nc     OpenSense CML: cml_id (a path between two sites) x sublink_id x time (the network's stamps)
data/links/links_metadata.csv     one row per sublink (cml_id, sublink_id, ends, frequency, length, polarization, direction)
data/weather/asos/openmesh_asos.nc    OpenSense PWS: id x time
data/weather/asos/asos_stations.csv   one row per station
data/weather/radar/openmesh_radar_<kind>_<day>.nc  NOAA MRMS days; openmesh_radar_kokx_<kind>_<day>.nc  KOKX
                                        on the same grid; data/weather/radar/radar_events.csv
"""
import os
from pathlib import Path

import pandas as pd
import xarray as xr

_DATA = None
_OPEN = {}                     # one open dataset per file: opening the same netCDF again and again ends in HDF errors
SIGNALS = ("rsl", "rsl_avg", "rsl_max")


def _open(path):
    path = Path(path)
    if path not in _OPEN:
        _OPEN[path] = xr.open_dataset(path)
    return _OPEN[path]


def set_data_dir(path):
    """Point the package at the unpacked data record (the folder that holds data/links/ and data/weather/)."""
    global _DATA
    candidate = Path(path).expanduser().resolve()
    if not (candidate / "data" / "links").is_dir():
        raise FileNotFoundError(f"{candidate} has no data/links/ folder: is this the OpenMesh data record?")
    _DATA = candidate
    _OPEN.clear()


def find_data(data=None):
    """Find data beside the package (repository) or one level above (unpacked release).

    An explicit path or OPENMESH_DATA takes precedence and is checked rather than
    silently falling back to a different record.
    """
    explicit = data if data is not None else os.environ.get("OPENMESH_DATA")
    if explicit is not None:
        candidate = Path(explicit).expanduser().resolve()
        if not (candidate / "data" / "links").is_dir():
            raise FileNotFoundError(f"{candidate} has no data/links/ folder: is this the OpenMesh data record?")
        return candidate
    package = Path(__file__).resolve().parent
    for c in (package.parent, package.parent.parent, package.parent / "data"):   # record root, or publish/data in the repo
        if c and (Path(c).expanduser() / "data" / "links").is_dir():
            return Path(c).expanduser().resolve()
    return None


def setup(data=None):
    """Start of every notebook: find the data record (see find_data), set the plot style and
    the table display. Returns the folder."""
    import warnings
    from .style import style
    for m in ("Mean of empty slice", "All-NaN slice encountered", "invalid value encountered", "Degrees of freedom"):
        warnings.filterwarnings("ignore", message=m, category=RuntimeWarning)   # empty windows and gaps: harmless
    found = find_data(data)
    if found is not None:
        set_data_dir(found)
    style()
    pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
    return data_dir()


def data_dir():
    if _DATA is not None:
        return _DATA
    found = find_data()
    if found is not None:
        set_data_dir(found)
        return _DATA
    raise RuntimeError("Set the data folder: om.set_data_dir('/path/to/openmesh-<version>') "
                       "or the environment variable OPENMESH_DATA")


def open_links():
    """The whole link file, lazily (cml_id x sublink_id x time). Opened once and shared: do not close it."""
    return _open(data_dir() / "data" / "links" / "openmesh_links.nc")


def top_sublink(reverse=False):
    """Per cml_id, the sublink of the path's highest-frequency radio, site_0 -> site_1 (reverse=True: the other way).
    It is sublink_1 / sublink_2, except on the 8 paths where version 2.1 added a 60 GHz radio to a 5 GHz path of
    2.0.0 (112, 173, 270, 273, 279, 280, 332, 350): their 2.0.0 sublinks stay, and the 60 GHz radio is sublink_3 / 4.
    Use with select_top(), or as ds.sel(sublink_id=top_sublink().sel(cml_id=...))."""
    import numpy as np
    f = open_links().frequency
    f1 = f.sel(sublink_id="sublink_1")
    use3 = (f.sel(sublink_id="sublink_3") > f1.fillna(0)).values if "sublink_3" in f.sublink_id else False
    a, b = ("sublink_2", "sublink_4") if reverse else ("sublink_1", "sublink_3")
    return xr.DataArray(np.where(use3, b, a), coords={"cml_id": f1.cml_id.values}, dims="cml_id")


def select_top(x, reverse=False):
    """x (anything with cml_id and sublink_id dims, e.g. the link file or the hourly summary) at each path's
    top_sublink(): sublink_id is gone as a dimension and kept as a coordinate along cml_id."""
    return x.sel(sublink_id=top_sublink(reverse).sel(cml_id=x.cml_id.values))


def sublink_meta():
    """links_metadata.csv: one row per sublink, as the OpenMesh v1 table plus the direction (A: site_0 -> site_1)."""
    return pd.read_csv(data_dir() / "data" / "links" / "links_metadata.csv", dtype={"cml_id": str})


def band_of(freq_mhz):
    """V60 / K24 / C5 from a frequency in MHz, "" when unknown."""
    f = float(freq_mhz)
    return "V60" if f >= 50_000 else "K24" if f >= 20_000 else "C5" if f > 0 else ""


def split_of(freq_mhz):
    """band_of, with V60 split at 63 GHz: "V60 upper" (64-70 GHz) or "V60 lower" (58-63 GHz)."""
    b = band_of(freq_mhz)
    return (b + (" upper" if float(freq_mhz) > 63_000 else " lower")) if b == "V60" else b


def link_meta(availability=False):
    """One row per cml_id (path): its ends and length, and from its highest-frequency radio the frequency, band and
    split (V60 upper / lower).
    n_radios > 1 when several radios share the path (each radio = two sublinks). availability=True adds the share of
    the network's stamps with any signal value on the path (reads the whole file: about a minute)."""
    ds = open_links()
    m = pd.DataFrame({v: ds[v].values for v in ["site_0_lat", "site_0_lon", "site_0_alt", "site_1_lat", "site_1_lon",
                                                 "site_1_alt", "length"]}, index=ds.cml_id.values.astype(str))
    f = ds.frequency.to_pandas()
    f.index = f.index.astype(str)
    m["frequency"] = f.max(axis=1)
    m["band"] = m.frequency.map(band_of)
    m["split"] = m.frequency.map(split_of)
    m["n_radios"] = (f.notna().sum(axis=1) // 2).astype(int)
    m["bands"] = f.apply(lambda r: "+".join(dict.fromkeys(band_of(x) for x in r.dropna().iloc[::2])), axis=1)
    if availability:
        has = None
        for v in SIGNALS:
            x = ds[v].notnull().any("sublink_id")
            has = x if has is None else has | x
        m["availability"] = has.mean("time").values
    m.index.name = "cml_id"
    return m.reset_index()


def links(cml_ids=None, start=None, end=None, variables=SIGNALS, sublinks=None):
    """Signal levels for a selection, loaded into memory.

    cml_ids: list of ids, a band ("V60", "K24", "C5": paths whose highest-frequency radio is in that band), or None.
    """
    ds = open_links()
    if isinstance(cml_ids, str):
        m = link_meta()
        ds = ds.sel(cml_id=list(m[m.band == cml_ids].cml_id))
    elif cml_ids is not None:
        ds = ds.sel(cml_id=[str(c) for c in cml_ids])
    if sublinks is not None:
        ds = ds.sel(sublink_id=list(sublinks))
    return ds[list(variables)].sel(time=slice(start, end)).load()


ERA_END = pd.Timestamp("2025-04-21 01:00")      # last stamp of the 8 s era (one row per minute up to here)


def aggregation_window():
    """The window (s) of rsl_avg / rsl_max at every stamp: 60 s up to ERA_END (the minute's aggregate), after it the
    time since the previous stamp (the network's polling interval)."""
    t = pd.DatetimeIndex(open_links().time.values)
    w = pd.Series(t.to_series().diff().dt.total_seconds().values, index=t, name="window_s")
    w[t <= ERA_END] = 60.0
    return w


def hourly():
    """Hourly summary of every path and sublink: median, min, max and count of the level (rsl, else rsl_avg), the
    count of rsl_max and the count of minutes where rsl_max is below the level. Reads the whole file (a few minutes)."""
    import numpy as np
    nc = open_links()                                  # the shared dataset: a second handle on the file crashes HDF5
    cids = [str(c) for c in nc.cml_id.values]; subs = [str(s) for s in nc.sublink_id.values]
    t = pd.DatetimeIndex(nc.time.values)
    h0 = t[0].floor("h"); n_h = int((t[-1].floor("h") - h0) / pd.Timedelta("1h")) + 1
    hid = ((t.floor("h") - h0) / pd.Timedelta("1h")).astype(int).values
    shape, n_s = (len(cids), len(subs), n_h), len(cids) * len(subs)
    out = {k: np.full(shape, np.nan, np.float32) for k in ("median", "min", "max")}
    out.update({k: np.zeros(shape, np.int32) for k in ("n", "n_max", "n_max_below")})
    a = 0
    while a < len(t):
        b = min(a + 44_640, len(t))
        if b < len(t):
            b = int(np.searchsorted(hid, hid[b]))          # blocks end on an hour boundary
        rd = lambda v: nc[v].isel(time=slice(a, b)).values.astype(np.float32).reshape(n_s, b - a).T
        rsl, avg, mx = rd("rsl"), rd("rsl_avg"), rd("rsl_max")
        lvl = pd.DataFrame(np.where(np.isnan(rsl), avg, rsl)); g = lvl.groupby(hid[a:b])
        hs = np.unique(hid[a:b]); shp = (len(cids), len(subs), len(hs))
        for k, f in (("median", g.median()), ("min", g.min()), ("max", g.max()), ("n", g.count())):
            out[k][:, :, hs] = f.values.T.reshape(shp)
        out["n_max"][:, :, hs] = pd.DataFrame(mx).groupby(hid[a:b]).count().values.T.reshape(shp)
        out["n_max_below"][:, :, hs] = pd.DataFrame((mx < lvl.values - 0.5).astype(np.int32)).groupby(
            hid[a:b]).sum().values.T.reshape(shp)
        a = b
    return xr.Dataset({k: (("cml_id", "sublink_id", "time"), v) for k, v in out.items()},
                      coords=dict(cml_id=cids, sublink_id=subs, time=pd.date_range(h0, periods=n_h, freq="h")))


def asos(start=None, end=None, ids=None, only_ok=True):
    """ASOS 1-min stations. only_ok: rainfall_amount where rainfall_flag != 0 is set to NaN."""
    ds = _open(data_dir() / "data" / "weather" / "asos" / "openmesh_asos.nc").copy()
    if ids is not None:
        ds = ds.sel(id=list(ids))
    ds = ds.sel(time=slice(start, end))
    if only_ok:
        ds["rainfall_amount"] = ds.rainfall_amount.where(ds.rainfall_flag == 0)
    return ds


def asos_stations():
    """asos_stations.csv (Station ID, Latitude, Longitude, Elevation, Description), with lat / lon columns added."""
    s = pd.read_csv(data_dir() / "data" / "weather" / "asos" / "asos_stations.csv")
    return s.assign(lat=s.Latitude, lon=s.Longitude).set_index("Station ID")


def radar_events():
    return pd.read_csv(data_dir() / "data" / "weather" / "radar" / "radar_events.csv", parse_dates=["day"])


def radar(kind, day):
    """One MRMS example day: rainfall_amount_1h, rainfall_amount_15min, precip_flag over NYC."""
    return xr.open_dataset(data_dir() / "data" / "weather" / "radar" / f"openmesh_radar_{kind}_{pd.Timestamp(day):%Y-%m-%d}.nc")


def radar_kokx(kind, day):
    """The KOKX radar on the same day, grid and 10-min stamps as radar(kind, day): hydrometeor_class (NOAA HHC codes,
    255 = no scan), reflectivity (N0B, dBZ), scan_time_hhc, scan_time_n0b."""
    return xr.open_dataset(data_dir() / "data" / "weather" / "radar" /
                           f"openmesh_radar_kokx_{kind}_{pd.Timestamp(day):%Y-%m-%d}.nc")
