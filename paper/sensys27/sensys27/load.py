"""Read the OpenMesh v2.0.0 record through its own package (tools/openmesh_tools), plus the series it lacks.

The record's reader `openmesh_tools` ships inside openmesh-2.0.0.zip; setup() puts it on the path, so this
artifact reads the data exactly as the record's notebooks do. The only addition is data/additional/: 60 GHz radios
whose level the 2.0.0 export did not carry (see README, "Data missing from OpenMesh v2.0.0").
"""
import sys

import numpy as np
import pandas as pd

from . import ADDITIONAL, zenodo

TZ = "America/New_York"
om = None                                  # openmesh_tools, set by setup()

# cml 173 (CCNY <-> Sugar Hill, 1855.8 m) is dual-band in the network, but 2.0.0 holds only its 5.56 GHz radio
# (sublink_1 = A: CCNY -> Sugar Hill, sublink_2 = B: Sugar Hill -> CCNY). Its 65.88 GHz radio comes from
# data/additional/. It is received at CCNY from Sugar Hill (direction B), so it takes sublink_4, the slot 2.0.0 uses
# for direction B of a path's second radio (sublink_3 is A on every dual path of the record).
VBAND = ("173", "sublink_4")
VBAND_CSV = ADDITIONAL / "cml173_vband_65880.csv"
VBAND_META = ADDITIONAL / "cml173_vband_meta.csv"


def setup():
    """Fetch the record (by DOI, md5-checked) and import its openmesh_tools. Returns the record folder."""
    global om
    rec = zenodo.fetch("openmesh")
    tools = str(rec / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import openmesh_tools
    om = openmesh_tools
    om.setup(rec)
    return rec


def _need():
    if om is None:
        setup()
    return om


def sublink_meta(with_additional=True):
    """links_metadata.csv of the record; with_additional adds the cml 173 V-band row (column `additional`)."""
    m = _need().sublink_meta()
    m["additional"] = False
    if with_additional:
        a = pd.read_csv(VBAND_META, dtype={"cml_id": str})
        a = a[[c for c in m.columns if c in a.columns]].assign(additional=True)
        m = pd.concat([m, a], ignore_index=True)       # merge point of the additional series (metadata)
    return m


def vband(start=None, end=None):
    """The cml 173 V-band series: 15-min mean level (dBm), UTC index (from data/additional/)."""
    s = pd.read_csv(VBAND_CSV, index_col="time_utc", parse_dates=True)["rsl_dbm"]
    return s.loc[start:end]


def level(cml_id, sublink, start=None, end=None):
    """One sublink's level (dBm, UTC): the record's rsl where present (1-min era, to 2025-04-21), else rsl_avg
    (the network's polling interval afterwards). For (173, sublink_4) the additional 15-min series."""
    if (str(cml_id), sublink) == VBAND:
        return vband(start, end)                        # merge point of the additional series (data)
    x = _need().links([str(cml_id)], start, end, variables=("rsl", "rsl_avg"), sublinks=[sublink])
    x = x.isel(cml_id=0, sublink_id=0)
    s = x.rsl.to_series().combine_first(x.rsl_avg.to_series()).dropna()
    return s[~s.index.duplicated()]


def to_et(s):
    """UTC-naive index -> ET-naive index (America/New_York, daylight saving included)."""
    s = s.copy()
    s.index = pd.DatetimeIndex(s.index).tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    return s


def et_to_utc(t):
    return pd.Timestamp(t).tz_localize(TZ).tz_convert("UTC").tz_localize(None)


def asos_rate(start, end, ids=("NYC", "LGA", "JFK")):
    """Mean 1-min rain rate (mm/h) over the stations, flagged minutes removed (rainfall_flag != 0), UTC."""
    a = _need().asos(start, end, ids=list(ids)).rainfall_amount.load()
    return (a.to_pandas().T * 60.0).mean(axis=1)


def asos_frame(start, end, ids, var):
    return _need().asos(start, end, ids=list(ids))[var].load().to_pandas().T


def metar(start=None, end=None, stations=("NYC", "LGA", "JFK")):
    p = _need().data_dir() / "data" / "weather" / "metar" / "openmesh_metar.csv"
    m = pd.read_csv(p, usecols=["station", "time", "present_weather"], parse_dates=["time"])
    m = m[m.station.isin(stations)]
    if start is not None:
        m = m[m.time >= pd.Timestamp(start)]
    if end is not None:
        m = m[m.time <= pd.Timestamp(end)]
    return m


def ghcn(start=None, end=None):
    p = _need().data_dir() / "data" / "weather" / "ghcn" / "ghcn_daily.csv"
    g = pd.read_csv(p, parse_dates=["date", "day_start_utc", "day_end_utc"])
    if start is not None:
        g = g[g.day_end_utc >= pd.Timestamp(start)]
    if end is not None:
        g = g[g.day_start_utc <= pd.Timestamp(end)]
    return g


def wet_bulb(t, rh):
    """Stull (2011) wet-bulb temperature (deg C) from temperature (deg C) and relative humidity (%)."""
    return (t * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh) - np.arctan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035)
