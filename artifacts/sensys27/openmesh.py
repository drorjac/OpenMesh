"""NYC Mesh link analysis (paper Sec. 3 and 5) from the OpenMesh v2.0.0 record, for 02_openmesh_analysis.ipynb.

    setup()               fetch the record by DOI (md5 checked) and import its reader, tools/openmesh_tools
    dataset_numbers()     A1  abstract, Sec 3, Table 2
    fig10e()              A2  Fig 10e, five upper V-band links, 22-24 Feb 2026
    fig11()               A3  Fig 11, four bands in dry vs. wet snow
    fig12(), dualband_events(), gallery()   A4  Fig 12, the dual-band path, and every event both radios saw
    fig14()               A5  Fig 14 (b, c), post-event attenuation

The three 60 GHz series the record lacks are read from data/ (see README, "Data missing from OpenMesh v2.0.0").
"""
import colorsys
import sys

import numpy as np
import pandas as pd
import matplotlib.colors as mc
import matplotlib.dates as md
import matplotlib.dates as mdates
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from common import DATA, FIG, check, fetch



# ---- Reader: the OpenMesh v2.0.0 record through its own package, plus the series it lacks --------------------------

TZ = "America/New_York"
om = None                                  # openmesh_tools, set by setup()

# cml 173 (CCNY <-> Sugar Hill, 1855.8 m) is dual-band in the network, but 2.0.0 holds only its 5.56 GHz radio
# (sublink_1 = A: CCNY -> Sugar Hill, sublink_2 = B: Sugar Hill -> CCNY). Its 65.88 GHz radio comes from
# data/. It is received at CCNY from Sugar Hill (direction B), so it takes sublink_4, the slot 2.0.0 uses
# for direction B of a path's second radio (sublink_3 is A on every dual path of the record).
VBAND = ("173", "sublink_4")
VBAND_CSV = DATA / "cml173_vband_65880.csv"
VBAND_META = DATA / "cml173_vband_meta.csv"


def setup():
    """Fetch the record (by DOI, md5-checked) and import its openmesh_tools. Returns the record folder."""
    global om
    rec = fetch("openmesh")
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
    """The cml 173 V-band series: 15-min mean level (dBm), UTC index (from data/)."""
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


_PWS = {}


def pws(start, end, var="rainfall_amount"):
    """Weather Underground PWS of the PWS record (Zenodo 10.5281/zenodo.17508286, 37 stations, 2023-10-29 to
    2024-07-01, 5-min, UTC): one column per station. rainfall_amount is mm per 5 min; temperature deg C.
    The record covers only the first winter, so only Fig 11 (Jan and Feb 2024) uses it."""
    import xarray as xr
    import netCDF4
    if "path" not in _PWS:
        _PWS["path"] = fetch("pws") / "pws_wu_os.nc"
        with netCDF4.Dataset(_PWS["path"]) as nc_:
            _PWS["ids"] = list(nc_.groups)
    cols = {}
    for sid in _PWS["ids"]:
        g = xr.open_dataset(_PWS["path"], group=sid)
        cols[sid] = g[var].squeeze().sel(time=slice(pd.Timestamp(start), pd.Timestamp(end))).to_series()
        g.close()
    return pd.DataFrame(cols)


def wet_bulb(t, rh):
    """Stull (2011) wet-bulb temperature (deg C) from temperature (deg C) and relative humidity (%)."""
    return (t * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh) - np.arctan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035)


# ---- A1: dataset numbers (paper: abstract, Sec 3, Table 2). --------------------------------------------------------

# Band edges as in the paper (Sec 3 and Table 2): sub-6 GHz (NYC Mesh 5.29-5.83 GHz), K-band (24 GHz),
# lower V-band (V-low, 58 to 63 GHz), upper V-band (V-high, 64 to 70 GHz). The record has nothing between 6 and 24 GHz,
# between 24.2 and 58 GHz, or between 62.64 and 64.80 GHz (the empty gap between 802.11ad channel groups).

EDGES_MHZ = [0, 6_000, 30_000, 63_000, 71_000]
BAND_LABELS = ["sub-6 GHz", "K-band", "lower V-band", "upper V-band"]
PAPER = {"links": 372, "sublinks": 758, "sub-6 GHz": 678, "K-band": 14, "lower V-band": 8, "upper V-band": 58,
         "first month": "2023-10", "last month": "2026-11"}


def band(freq_mhz):
    return pd.cut(freq_mhz, EDGES_MHZ, labels=BAND_LABELS, right=False)


def dataset_numbers():
    m = sublink_meta(with_additional=False)           # the record only: the paper counts 2.0.0 as published
    m["band"] = band(m.frequency)
    check("A1", "links (cml_id)", int(m.cml_id.nunique()), PAPER["links"], 0)
    check("A1", "sublinks", int(len(m)), PAPER["sublinks"], 0)
    counts = m.band.value_counts()
    for b in BAND_LABELS:
        check("A1", f"sublinks {b}", int(counts.get(b, 0)), PAPER[b], 0)
    t = om.open_links().time.values
    check("A1", "first month", str(pd.Timestamp(t[0]).to_period("M")), PAPER["first month"])
    check("A1", "last month", str(pd.Timestamp(t[-1]).to_period("M")), PAPER["last month"])
    tab = (m.groupby("band", observed=False)
             .agg(sublinks=("sublink_id", "size"), paths=("cml_id", "nunique"),
                  f_min_ghz=("frequency", lambda f: f.min() / 1e3), f_max_ghz=("frequency", lambda f: f.max() / 1e3),
                  median_length_m=("length", "median")))
    tab["paper_sublinks"] = [PAPER[b] for b in tab.index]
    dual = m.groupby("cml_id").frequency.apply(lambda f: f.round(-3).nunique() > 1).sum()
    print(f"\ntime axis {pd.Timestamp(t[0])} to {pd.Timestamp(t[-1])} UTC; {dual} dual-frequency paths in 2.0.0. "
          "With the cml 173 V-band radio (data/) the upper V-band would hold 59 sublinks; the paper counts "
          "the record as published (58).")
    return tab.round(2)


# ---- A2: Fig 10e, five upper V-band links in Brooklyn through the snowstorm of 22-24 February 2026. ----------------

# Relative RSS = level - a constant reference per link (dBm, as the paper), traces offset by 10 dB. The paper's panels
# (a)-(d) are NYS Mesonet camera frames (not public); only their times are marked here.
# 
# Links (top to bottom, as the paper):
#   64.8 GHz 2.9 km   data/ series A1 (not in 2.0.0: airFiber 60 LR, whose 60 GHz level the export lacks)
#   69.1 GHz 3.6 km   record cml 6,  sublink_1
#   69.1 GHz 3.3 km   record cml 5,  sublink_1
#   68.0 GHz 1.4 km   data/ series A2 (as A1)
#   68.0 GHz 1.1 km   record cml 17, sublink_1
# Precipitation: ASOS rate (NYC, LGA, JFK) and the METAR snow hours, from the record.

STORM_LINKS = [  # (source, id, sublink, label, reference dBm)
    ("additional", "A1", None, "64.8 GHz, 2.9 km (additional)", -66.0),
    ("record", "6", "sublink_1", "69.1 GHz, 3.6 km", -61.0),
    ("record", "5", "sublink_1", "69.1 GHz, 3.3 km", -38.0),
    ("additional", "A2", None, "68.0 GHz, 1.4 km (additional)", -51.0),
    ("record", "17", "sublink_1", "68.0 GHz, 1.1 km", -57.0),
]
MARKS = {"(a)": "2026-02-22 06:35", "(b)": "2026-02-22 14:35", "(c)": "2026-02-23 18:00", "(d)": "2026-02-24 07:45"}  # ET
WIN = ("2026-02-21 19:00", "2026-02-24 09:00")                                                                      # ET
SNOW_PAPER = ("2026-02-22 07:28", "2026-02-23 15:27")     # the paper's shaded snowfall period (ET)
GAP = pd.Timedelta("15min")
COLORS = ["#1b4f72", "#b03a2e", "#1e8449", "#7d3c98", "#b9770e"]


def storm_additional(series):
    """One of the two Feb 2026 V-band series of data/ (dBm, UTC, the network's 6-min polling)."""
    a = pd.read_csv(DATA / "storm_2026-02_vband.csv", parse_dates=["time_utc"])
    return a[a.series == series].set_index("time_utc").rsl_dbm.rename(series)


def storm_series():
    """Relative RSS of the five links, ET, one column each (labels as the figure)."""
    a, b = et_to_utc(WIN[0]) - pd.Timedelta("1h"), et_to_utc(WIN[1]) + pd.Timedelta("1h")
    out = {}
    for src, i, sub, lab, ref in STORM_LINKS:
        s = storm_additional(i).loc[a:b] if src == "additional" else level(i, sub, a, b)
        out[lab] = to_et(s - ref)
    return out


def fig10e():
    """Saves figures/fig10e_storm_vband.{png,pdf}; checks that the traces fade during the snowfall and recover."""
    d = storm_series()
    x0, x1 = pd.Timestamp(WIN[0]), pd.Timestamp(WIN[1])
    au, bu = et_to_utc(WIN[0]), et_to_utc(WIN[1])
    rate = to_et(asos_rate(au, bu).resample("30min").mean())
    m = metar(au, bu)
    m["kind"] = m.present_weather.map(metar_type)
    snow_h = to_et(m[m.kind == "snow"].groupby(m.time.dt.floor("h")).size()).index

    fig, (axp, ax) = plt.subplots(2, 1, figsize=(8, 5.4), sharex=True, gridspec_kw=dict(height_ratios=[1, 4]))
    for t in snow_h:
        axp.axvspan(t, t + pd.Timedelta("1h"), color="#d4e8fb", lw=0, zorder=0)
    axp.plot(rate.index, rate.values, color="0.3", lw=1.2)
    axp.set_ylabel("ASOS\nmm/h"); axp.grid(alpha=.4)
    axp.set_title("A2 (Fig 10e): five upper V-band links, 22-24 Feb 2026 (blue: METAR snow hours)", loc="left", fontsize=10)
    ax.axvspan(pd.Timestamp(SNOW_PAPER[0]), pd.Timestamp(SNOW_PAPER[1]), color="#eaf3fd", lw=0, zorder=0)
    rows = []
    for i, (lab, s) in enumerate(d.items()):
        y = s.loc[x0 - pd.Timedelta("1h"): x1 + pd.Timedelta("1h")] - 10 * i
        ax.axhline(-10 * i, color="0.6", lw=0.6, ls=(0, (3, 2)))
        br = np.r_[0, np.cumsum(np.diff(y.index.values) > GAP.to_timedelta64())]
        for k in np.unique(br):
            seg = y[br == k]
            ax.plot(seg.index, seg.values, color=COLORS[i], lw=0.9)
        ax.text(x0 + pd.Timedelta("1h"), -10 * i + 0.8, lab, ha="left", va="bottom", fontsize=8, color=COLORS[i],
                path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
        pre = s.loc[pd.Timestamp("2026-02-21 19:00"):pd.Timestamp(SNOW_PAPER[0])]
        dur = s.loc[pd.Timestamp(SNOW_PAPER[0]):pd.Timestamp(SNOW_PAPER[1])]
        c_ = s.loc[pd.Timestamp(MARKS["(c)"]) - pd.Timedelta("1h"):pd.Timestamp(MARKS["(c)"]) + pd.Timedelta("1h")]
        d_ = s.loc[pd.Timestamp(MARKS["(d)"]) - pd.Timedelta("1h"):pd.Timestamp(MARKS["(d)"]) + pd.Timedelta("1h")]
        base = pre.median()
        rows.append(dict(link=lab, baseline=base, min_during=dur.min() - base, at_c=c_.median() - base,
                         at_d=d_.median() - base, valid_during=dur.count()))
    for lab, t in MARKS.items():
        t = pd.Timestamp(t)
        for axx in (axp, ax):
            axx.axvline(t, color="#d62728", lw=1, ls=(0, (3, 1.5)))
        ax.annotate(lab, (t, 1), xycoords=("data", "axes fraction"), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8, color="#d62728", fontweight="bold")
    ax.set_xlim(x0, x1); ax.set_ylim(-62, 4)
    ax.set_ylabel("Relative RSS (dB), offset 10 dB"); ax.set_xlabel("Time (ET)")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d\n%H:%M"))
    ax.grid(axis="x", alpha=.4)
    t = pd.DataFrame(rows).set_index("link").round(1)
    # the paper's statements (Sec 5.1): fades of roughly 10-20 dB during the snowfall; at (c) the top three links are
    # still attenuated and the bottom two have recovered; at (d) all five are near baseline
    check("A2", "links fading >= 10 dB below their pre-storm median", int((t.min_during <= -10).sum()), (">=", 3))
    check("A2", "deepest fade during the snowfall", float(t.min_during.min()), unit="dB")
    # (c) and (d) are qualitative in the paper (read off the figure): reported, not checked
    check("A2", "at (c), +-1 h: links >= 2 dB down (paper: top three notable)", int((t.at_c <= -2).sum()))
    check("A2", "at (d), +-1 h: links within 2 dB of baseline (paper: all five)", int((t.at_d > -2).sum()))
    FIG.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig10e_storm_vband.{ext}", dpi=200, bbox_inches="tight")
    return t


# ---- A3: Fig 11, multi-band response. (a) cold, dry snow 15-17 Jan 2024; (b) near-0 C wet / mixed 12-14 Feb 2024. ----

# Rows: precipitation (ASOS, mean of the 5 stations), temperature T and wet-bulb T_w (ASOS mean; Stull 2011), snow depth
# (GHCN daily, NWS stations), and relative RSS in four bands (10-min median of the level minus its 90th percentile in the
# window, offset per band). Shading: precipitation type from the METAR present weather at NYC, LGA and JFK (hourly).
# 
# The paper's links, in the 2.0.0 numbering (its script used the numbering before the 2026-11-09 renumbering):
#   upper V  cml 173 V-band 65.88 GHz 1.9 km (data/)   cml 19  66.96 GHz 2.8 km
#   lower V  -- (not in 2.0.0, see MISSING)                        cml 32  60.48 GHz 1.1 km
#   K        cml 35  24.2 GHz 1.4 km                               cml 36  24.2 GHz 1.5 km
#   sub-6    cml 173 5.56 GHz 1.9 km                               cml 354 5.33 GHz 3.0 km

MB_EV = {
    "jan": dict(title="(a) cold, dry snow, 15-17 Jan 2024", win=("2024-01-15 15:00", "2024-01-17 02:00"),
                paper_spans=[("2024-01-15 21:50", "2024-01-16 01:00", "snow"), ("2024-01-16 02:00", "2024-01-16 10:00", "snow"),
                             ("2024-01-16 10:00", "2024-01-16 16:40", "mixed"), ("2024-01-16 16:40", "2024-01-16 18:20", "snow")]),
    "feb": dict(title="(b) near-0 °C wet / mixed, 12-14 Feb 2024", win=("2024-02-12 20:00", "2024-02-14 01:00"),
                paper_spans=[("2024-02-13 01:20", "2024-02-13 02:00", "rain"), ("2024-02-13 02:20", "2024-02-13 02:40", "mixed"),
                             ("2024-02-13 02:40", "2024-02-13 03:10", "rain"), ("2024-02-13 03:10", "2024-02-13 03:40", "mixed"),
                             ("2024-02-13 03:40", "2024-02-13 13:50", "snow")]),
}
# (band, 1 = dark / 0 = light): (cml_id, sublink, label). sublink_2 as the paper's script; None = not in 2.0.0.
MB_LINKS = {("V-high", 1): ("173", "sublink_4", "65.9 GHz, 1.9 km (additional)"),
         ("V-high", 0): ("19", "sublink_2", "67.0 GHz, 2.8 km"),
         ("V-low", 1): None,
         ("V-low", 0): ("32", "sublink_2", "60.5 GHz, 1.1 km"),
         ("K", 1): ("35", "sublink_2", "24.2 GHz, 1.4 km"), ("K", 0): ("36", "sublink_2", "24.2 GHz, 1.5 km"),
         ("sub6", 1): ("173", "sublink_2", "5.6 GHz, 1.9 km"), ("sub6", 0): ("354", "sublink_2", "5.3 GHz, 3.0 km")}
MISSING = [
    "lower V-band, dark trace: Jan 62.6 GHz 770 m, Feb 60.5 GHz and 58.3 GHz 230 m (OpenMesh v1 links): no 2.0.0 path "
    "has lower V-band data in these windows other than cml 32, so the band shows one trace",
    "upper V-band, dark trace (65.9 GHz, 1.9 km): the cml 173 V-band radio, missing from 2.0.0; provided in data/ "
    "(15-min means, so its 10-min median is that 15-min series)",
    "NYS Mesonet precipitation, temperature and snow depth (the paper's snow depth is Mesonet's): not in the record; snow "
    "depth here is the GHCN daily value of the NWS stations (one value per day)",
    "PWS: drawn from the separate PWS record (Zenodo 10.5281/zenodo.17508286, median of the stations); T_w stays "
    "ASOS only (the paper averages ASOS, Mesonet and PWS)",
    "METAR shading: the paper's spans were set by hand from the METAR reports; here they are derived hourly from the "
    "present-weather codes of NYC, LGA and JFK (one station reporting precipitation is enough), so edges differ by up to ~2 h",
]
MB_BANDS = ["V-high", "V-low", "K", "sub6"]
OFFSET = {"V-high": 0, "V-low": -20, "K": -40, "sub6": -60}
BAND_NAME = {"V-high": "Upper\nV-band", "V-low": "Lower\nV-band", "K": "K-band", "sub6": "Sub-6\nGHz"}
BASE = {"sub6": "#1f77b4", "K": "#2ca02c", "V-low": "#ff7f0e", "V-high": "#d62728"}
SHADE = {"snow": "#d4e8fb", "mixed": "#e2e2e2", "rain": "#eadff3"}
SNOW = "#17becf"


def shade(b, i):
    h, l, s = colorsys.rgb_to_hls(*mc.to_rgb(BASE[b]))
    return colorsys.hls_to_rgb(h, float(np.linspace(min(.78, l + .16), max(.3, l - .16), 2)[i]), s)


def metar_type(code):
    """rain / snow / mixed / None from a METAR present-weather string."""
    if not isinstance(code, str):
        return None
    sn = "SN" in code or "SG" in code
    ra = "RA" in code or "DZ" in code
    if "PL" in code or "FZ" in code or "UP" in code or (sn and ra):
        return "mixed"
    return "snow" if sn else "rain" if ra else None


def metar_spans(a_utc, b_utc):
    """Hourly precipitation type (majority of the NYC / LGA / JFK reports with precipitation), as ET spans."""
    m = metar(a_utc, b_utc)
    m["kind"] = m.present_weather.map(metar_type)
    m = m.dropna(subset=["kind"])
    if m.empty:
        return []
    h = m.groupby(m.time.dt.floor("h")).kind.agg(lambda k: k.value_counts().index[0])
    h.index = to_et(pd.Series(0, index=h.index)).index
    out = []
    for t, k in h.items():
        if out and out[-1][2] == k and out[-1][1] == t:
            out[-1][1] = t + pd.Timedelta("1h")
        else:
            out.append([t, t + pd.Timedelta("1h"), k])
    return [tuple(x) for x in out]


def mb_data(ev):
    E = MB_EV[ev]
    a, b = (et_to_utc(t) for t in E["win"])
    L = {}
    for key, ln in MB_LINKS.items():
        if ln is None:
            continue
        s = level(ln[0], ln[1], a, b)
        L[key] = to_et(s.resample("15min").mean() if ln[1] == "sublink_4" else s.resample("10min").median())  # NaN in gaps: lines break
    ids = ("EWR", "JFK", "LGA", "NYC", "TEB")
    P = to_et(asos_rate(a, b, ids).resample("10min").mean())
    T = asos_frame(a, b, ids, "temperature")
    RH = asos_frame(a, b, ids, "relative_humidity").clip(0, 100)
    Tw = pd.DataFrame(wet_bulb(T.values, RH.values), index=T.index, columns=T.columns)
    T = to_et(T.mean(axis=1).resample("10min").mean())
    Tw = to_et(Tw.mean(axis=1).resample("10min").mean())
    g = ghcn(a, b)
    g = g[g.network == "NWS first-order"].groupby("day_end_utc").snow_depth_mm.mean() / 10.0     # cm
    g.index = to_et(pd.Series(0, index=g.index)).index
    # PWS (Weather Underground, PWS record): median over the stations of the 30-min rate, and of the temperature.
    # The median damps the spikes of single unheated gauges; 2024 is inside the record (to 2024-07-01).
    pr = pws(a, b, "rainfall_amount")
    PP = to_et((pr.resample("30min").sum(min_count=3) * 2).median(axis=1))
    PT = to_et(pws(a, b, "temperature").resample("10min").mean().median(axis=1))
    return dict(L=L, P=P, T=T, Tw=Tw, SD=g, spans=metar_spans(a, b), PP=PP, PT=PT, n_pws=int(pr.notna().any().sum()))


def mb_draw(ev, fig, x0f, w, left=True):
    E, d = MB_EV[ev], mb_data(ev)
    t0, t1 = (pd.Timestamp(t) for t in E["win"])
    bottom, top = 0.10, 0.86
    hr = np.array([0.72, 0.92, 2.6]); hs = 0.025
    hh = hr / hr.sum() * (top - bottom - 2 * hs)
    ys = [top - hh[0], top - hh[0] - hs - hh[1], bottom]
    axP = fig.add_axes([x0f, ys[0], w, hh[0]])
    axT = fig.add_axes([x0f, ys[1], w, hh[1]], sharex=axP)
    axR = fig.add_axes([x0f, ys[2], w, hh[2]], sharex=axP)
    axS = axT.twinx(); axS.grid(False)
    axT.set_zorder(axS.get_zorder() + 1); axT.patch.set_visible(False)
    for ax in (axP, axS, axR):
        for a, b, k in d["spans"]:
            ax.axvspan(a, b, color=SHADE[k], lw=0, zorder=0)
    axP.plot(d["P"].index, d["P"].values, color="#555555", lw=0.9)
    axP.plot(d["PP"].index, d["PP"].values, color="#e08a00", lw=0.9, ls=(0, (3, 1.5)))
    axP.set_ylim(0, max(1.0, float(d["P"].loc[t0:t1].max()) * 1.15, float(d["PP"].loc[t0:t1].max()) * 1.15))
    axT.axhline(0, color="0.45", lw=0.5, ls=":")
    axT.plot(d["T"].index, d["T"].values, color="k", lw=0.9)
    axT.plot(d["Tw"].index, d["Tw"].values, color="k", lw=0.9, ls=(0, (3, 1.5)))
    axT.plot(d["PT"].index, d["PT"].values, color="#e08a00", lw=0.8)
    axS.step(d["SD"].index, d["SD"].values, where="pre", color=SNOW, lw=1.1)
    axS.set_ylim(0, max(3.0, float(d["SD"].max() if len(d["SD"]) else 0) * 1.3))
    axS.spines["right"].set_visible(True)
    axS.set_ylabel("Depth (cm)", color=SNOW)
    traces = {}
    for b in MB_BANDS:
        for i in (1, 0):
            key, ln = (b, i), MB_LINKS[(b, i)]
            off = OFFSET[b] - (0 if i == 1 else 5)
            c = shade(b, i)
            if ln is None:
                axR.text(0.99, off + 0.7, "not in 2.0.0", transform=axR.get_yaxis_transform(), ha="right",
                         va="bottom", fontsize=6.5, color="0.45", style="italic")
                continue
            s = d["L"][key].loc[t0:t1]
            r = s - s.quantile(0.90)
            traces[key] = r
            axR.axhline(off, color=c, lw=0.5, ls=(0, (2, 2)), alpha=0.7)
            axR.plot(r.index, (r + off).values, color=c, lw=0.9)
            axR.text(0.99, off + (0.7 if i == 1 else -0.7), ln[2], transform=axR.get_yaxis_transform(), ha="right",
                     va="bottom" if i == 1 else "top", fontsize=6.5, color=c)
        if not left:
            axR.text(1.02, OFFSET[b] - 2.5, BAND_NAME[b], transform=axR.get_yaxis_transform(), ha="left",
                     va="center", fontweight="bold", color=BASE[b], clip_on=False)
    axR.set_ylim(-75, 4); axR.set_yticks([0, -20, -40, -60])
    for ax in (axP, axT, axR):
        ax.set_xlim(t0, t1)
        ax.grid(axis="y", visible=False)
    axR.xaxis.set_major_locator(md.HourLocator(byhour=range(0, 24, 6)))
    axR.xaxis.set_major_formatter(plt.FuncFormatter(
        lambda x, _: md.num2date(x).strftime("%b %-d") if md.num2date(x).hour == 0 else md.num2date(x).strftime("%H:%M")))
    for ax in (axP, axT):
        ax.tick_params(axis="x", labelbottom=False)
    axP.set_title(E["title"], loc="left")
    if left:
        axP.set_ylabel("Precip.\n(mm/h)"); axT.set_ylabel("$T$, $T_w$ (°C)"); axR.set_ylabel("Relative RSS (dB)")
    axR.set_xlabel("Time (ET)")
    # numbers: minimum relative RSS per trace, ASOS peak, temperature range (no paper values: informational)
    for (b, i), r in traces.items():
        check("A3", f"{ev}: min relative RSS {b} {MB_LINKS[(b, i)][0]}/{MB_LINKS[(b, i)][1][-1]}", round(float(r.min()), 1), unit="dB")
    # the paper (abstract, Sec 5.2): V-band fades of 10 to over 20 dB in wet / mixed snow, minimal in cold dry snow.
    # Checked per precipitation type with the METAR-derived spans (d["spans"], ET). The paper's hand-set spans start
    # the Jan mixed phase at 10:00 ET; METAR reports freezing rain and ice pellets from 13:10 UTC = 08:10 ET.
    # Dry snow = the snow before the first mixed span (the snow after it falls on antennas still wet).
    vh = [r for (b, i), r in traces.items() if b == "V-high"]
    sp_all = [(a, b, k) for a, b, k in d["spans"] if b > t0 and a < t1]
    for kind in ("snow", "mixed"):
        sp = [(a, b) for a, b, k in sp_all if k == kind]
        if ev == "jan" and kind == "snow":      # clip at the first METAR report of mixed precipitation (exact time)
            m_ = metar(et_to_utc(t0), et_to_utc(t1))
            mx = m_[m_.present_weather.map(metar_type) == "mixed"].time
            mix0 = to_et(pd.Series(0, index=[mx.min()])).index[0] if len(mx) else t1
            sp = [(a, min(b, mix0)) for a, b in sp if a < mix0]
        vals = [float(r.loc[a:b].min()) for r in vh for a, b in sp if r.loc[a:b].notna().any()]
        if not vals:
            continue
        m = min(vals)
        if ev == "jan" and kind == "snow":
            check("A3", "jan: upper V-band min during dry snow (paper: minimal)", round(m, 1), (">=", -3.0), unit="dB")
        elif ev == "feb" and kind == "snow":
            check("A3", "feb: upper V-band min during wet snow (paper: 10 to over 20)", round(m, 1), ("<=", -10.0),
                  unit="dB")
        else:
            check("A3", f"{ev}: upper V-band min during {kind} spans", round(m, 1), unit="dB")
    check("A3", f"{ev}: ASOS peak (5 stations, 10-min)", round(float(d["P"].loc[t0:t1].max()), 2), unit="mm/h")
    tot = lambda x, h: float(x.loc[t0:t1].sum() * h)
    check("A3", f"{ev}: ASOS total in the window", round(tot(d["P"], 1 / 6), 1), unit="mm")
    check("A3", f"{ev}: PWS total in the window (median of {d['n_pws']} stations)", round(tot(d["PP"], 0.5), 1), unit="mm")
    check("A3", f"{ev}: ASOS mean T range", f"{d['T'].loc[t0:t1].min():.1f} to {d['T'].loc[t0:t1].max():.1f}", unit="°C")
    return d


def fig11():
    """Saves figures/fig11_multiband.{png,pdf}; prints METAR spans next to the paper's and the series the record lacks."""
    FIG.mkdir(exist_ok=True)
    fig = plt.figure(figsize=(14, 6.0))
    D = {}
    for j, ev in enumerate(("jan", "feb")):
        D[ev] = mb_draw(ev, fig, 0.06 + j * 0.47, 0.38, left=(j == 0))
    h = ([Line2D([], [], color="#555555", label="ASOS precip."),
          Line2D([], [], color="#e08a00", ls=(0, (3, 1.5)), label="PWS precip. / T (median)"),
          Line2D([], [], color="k", label="$T$"),
          Line2D([], [], color="k", ls=(0, (3, 1.5)), label="$T_w$"), Line2D([], [], color=SNOW, label="Snow depth (GHCN)")]
         + [Patch(facecolor=SHADE[k], label=f"{k.capitalize()} (METAR)") for k in ("snow", "mixed", "rain")])
    fig.legend(handles=h, loc="upper center", ncol=8, bbox_to_anchor=(0.5, 1.0), fontsize=8)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig11_multiband.{ext}", dpi=200, bbox_inches="tight")
    print("\nPrecipitation-type spans (ET): derived from METAR here | read off the paper figure")
    for ev in MB_EV:
        print(f"  {ev}:")
        here = [f"{a:%d %H:%M}-{b:%H:%M} {k}" for a, b, k in D[ev]["spans"]
                if b > pd.Timestamp(MB_EV[ev]["win"][0]) and a < pd.Timestamp(MB_EV[ev]["win"][1])]
        paper = [f"{pd.Timestamp(a):%d %H:%M}-{pd.Timestamp(b):%H:%M} {k}" for a, b, k in MB_EV[ev]["paper_spans"]]
        for k in range(max(len(here), len(paper))):
            print(f"    {here[k] if k < len(here) else '':28s} | {paper[k] if k < len(paper) else ''}")
    print("\nSeries the paper's Fig 11 uses that the record lacks:")
    for m in MISSING:
        print("  -", m)
    return fig


# ---- A4: Fig 12, the dual-band path cml 173 (CCNY <-> Sugar Hill, 1855.8 m), and more dual-band events. ------------

# 5.6 GHz: the record (cml 173, 5.56 GHz). ~66 GHz: data/ (65.88 GHz; missing from 2.0.0).
# Relative RSS = 15-min mean level - constant reference (dBm), as in the paper. Precipitation: mean of the ASOS 1-min
# rates at NYC (Central Park), LGA and JFK, 30-min mean. The paper's Fig 12 also draws NYS Mesonet and PWS rates;
# neither is in the record, so they are left out here.
# 
# Beyond the paper: events() scans every ASOS precipitation event of the period both radios cover (Oct 2023 to Apr 2026)
# and measures each radio's drop against its own 6-h pre-event baseline; gallery() draws the strongest rain and
# snow / mixed events in the layout of Fig 12.

COLS = dict(c="#5dabe2", v="#9e3637", asos="#6e6e6e")      # as the paper: 5.6 GHz, ~66 GHz, ASOS
DB_CML = "173"
# 5.6 GHz direction per event: the record's sublink whose values equal the internal main_1to0 (rain) / main_0to1
# (snow) series used for the paper (checked value by value: 100 % equal). sublink_1 = A (CCNY -> Sugar Hill).
DB_EV = {
    "rain": dict(x0="2026-03-03 03:25", x1="2026-03-06 21:00", c_sub="sublink_2", ref_c=-63.63, ref_v=-44.0,
                 ticks=["2026-03-04", "2026-03-05", "2026-03-06"], fmt="%b %-d", minor=12,
                 paper=dict(v_min=-19.5, v_t="2026-03-05 23:15", c_min=-4.37, asos_max=10.16)),
    "snow": dict(x0="2025-12-13 11:10", x1="2025-12-15 01:00", c_sub="sublink_1", ref_c=-65.95, ref_v=-44.0,
                 ticks=["2025-12-13 12:00", "2025-12-14", "2025-12-14 12:00", "2025-12-15"], fmt=None, minor=6,
                 paper=dict(v_min=-16.5, v_t="2025-12-14 07:45", c_min=-4.05, asos_max=1.78)),
}
TOL_DB, TOL_MMH = 0.25, 0.5
RSS_LIM, PR_LIM = (-25, 3), (0, 11)
BOTH = ("2023-10-29", "2026-04-30 23:59")     # the period both radios cover (the additional series ends in Apr 2026)


def _l15(cml, sub, a, b):
    s = level(cml, sub, a, b)
    return s if sub == "sublink_4" else s.resample("15min").mean()   # the additional series is already 15-min


def db_data(ev):
    """The event's series in ET: c, v (relative RSS, dB) and asos (mm/h, 30-min mean)."""
    e = DB_EV[ev]
    a = et_to_utc(e["x0"]) - pd.Timedelta("2h")
    b = et_to_utc(e["x1"]) + pd.Timedelta("2h")
    c = _l15(DB_CML, e["c_sub"], a, b) - e["ref_c"]
    v = vband(a, b) - e["ref_v"]
    p = asos_rate(a, b).resample("30min").mean()
    return {k: to_et(s) for k, s in dict(c=c, v=v, asos=p).items()}


def _cut(s, x0, x1, gap="40min"):
    s = s.loc[x0 - pd.Timedelta("1h"): x1 + pd.Timedelta("1h")].dropna().sort_index()
    br = s.index.to_series().diff() > pd.Timedelta(gap)               # break the line at data gaps
    nan = pd.Series(np.nan, index=s.index[br.values] - pd.Timedelta("1min"))
    return pd.concat([s, nan]).sort_index()


def _pair(fig, box, x0, x1, d, rss_lim=RSS_LIM, pr_lim=PR_LIM, ylabels=True, frac=0.36):
    """Precipitation (top) and RSS (bottom) on one time axis, as Fig 12 (v2 layout). box = (l, b, w, h)."""
    l, b, w, h = box
    gap = 0.02
    hp = (h - gap) * frac
    axr = fig.add_axes([l, b, w, h - gap - hp])
    axp = fig.add_axes([l, b + h - hp, w, hp], sharex=axr)
    y = _cut(d["asos"], x0, x1)
    axp.plot(y.index, y.values, color=COLS["asos"], lw=0.9)
    axr.axhline(0, color="0.6", lw=0.5, ls=(0, (3, 2)), zorder=1)
    for k in ("c", "v"):
        y = _cut(d[k], x0, x1)
        axr.plot(y.index, y.values, color=COLS[k], lw=1.0, zorder=3)
    axp.set_ylim(*pr_lim)
    axr.set_ylim(*rss_lim)
    axr.set_xlim(x0, x1)
    plt.setp(axp.get_xticklabels(), visible=False)
    axp.tick_params(axis="x", which="both", length=0)
    for ax in (axp, axr):
        ax.grid(axis="x", which="major", visible=True)
        ax.grid(axis="y", visible=True)
    if ylabels:
        axp.set_ylabel("mm/h")
        axr.set_ylabel("RSS (dB)")
    return axp, axr


def handles():
    return [Line2D([], [], color=COLS["c"], lw=1.4, label="5.6 GHz RSS (record)"),
            Line2D([], [], color=COLS["v"], lw=1.4, label="~66 GHz RSS (data/)"),
            Line2D([], [], color=COLS["asos"], lw=1.4, label="ASOS (NYC, LGA, JFK)")]


def fig12():
    """Fig 12 (b) rain and (c) snow, with the paper's minima checked. Saves figures/fig12_dualband.{png,pdf}."""
    FIG.mkdir(exist_ok=True)
    fig = plt.figure(figsize=(10, 3.4))
    for j, ev in enumerate(("rain", "snow")):
        e, d = DB_EV[ev], db_data(ev)
        x0, x1 = pd.Timestamp(e["x0"]), pd.Timestamp(e["x1"])
        axp, axr = _pair(fig, (0.07 + j * 0.48, 0.15, 0.42, 0.68), x0, x1, d, ylabels=(j == 0))
        tk = pd.DatetimeIndex(e["ticks"])
        axr.set_xticks(tk)
        axr.set_xticklabels([t.strftime(e["fmt"]) if e["fmt"] else
                             (t.strftime("%b %-d") if t.hour == 0 else t.strftime("%H:%M")) for t in tk])
        axr.xaxis.set_minor_locator(mdates.HourLocator(byhour=range(0, 24, e["minor"])))
        axr.set_xlabel("Time (ET)")
        axp.set_title(f"({'b' if ev == 'rain' else 'c'}) {ev}", loc="left")
        w = lambda s: s.loc[x0:x1]
        p = e["paper"]
        check("A4", f"{ev}: ~66 GHz min relative RSS", round(float(w(d["v"]).min()), 2), p["v_min"], TOL_DB, "dB")
        check("A4", f"{ev}: ~66 GHz time of min (ET)", str(w(d["v"]).idxmin())[:16], p["v_t"])
        check("A4", f"{ev}: 5.6 GHz min relative RSS", round(float(w(d["c"]).min()), 2), p["c_min"], TOL_DB, "dB")
        check("A4", f"{ev}: ASOS peak (30-min mean)", round(float(w(d["asos"]).max()), 2), p["asos_max"], TOL_MMH, "mm/h")
    fig.legend(handles=handles(), loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.0))
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig12_dualband.{ext}", dpi=200, bbox_inches="tight")
    return fig


# ------------------------------------------------------------------------------------------ more dual-band events

def _phase(cat):
    """Precipitation type of an event from the ASOS present-weather minutes (NYC, LGA, JFK)."""
    n = pd.Series(cat).value_counts()
    rain, snow, other = n.get("rain", 0), n.get("snow", 0), n.get("mix", 0) + n.get("ice", 0)
    tot = rain + snow + other
    if tot == 0:
        return "unknown", np.nan
    if snow / tot >= 0.6:
        return "snow", snow / tot
    if rain / tot >= 0.6:
        return "rain", rain / tot
    return "mixed", max(rain, snow) / tot


def dualband_events(wet=0.2, merge="3h", min_total=4.0, min_cover=0.6, pre="6h", post="3h"):
    """Every ASOS precipitation event of the period both radios cover, with each radio's drop.

    An event: 30-min ASOS mean rate (NYC, LGA, JFK) >= `wet` mm/h, wet spells less than `merge` apart joined,
    total >= `min_total` mm. Kept when both radios report in >= `min_cover` of its hours and in the `pre` window.
    Drop = min over [onset, end + post] of the 15-min level minus the median of the `pre` hours before onset.
    5.6 GHz is sublink_2, the same direction as the ~66 GHz radio (Sugar Hill -> CCNY).
    Phase: share of rain / snow / mix+ice among the precipitating ASOS present-weather minutes (>= 60 % names it).
    """
    a, b = BOTH
    r = asos_rate(a, b).resample("30min").mean()
    cat = asos_frame(a, b, ("NYC", "LGA", "JFK"), "precip_category")
    c = level(DB_CML, "sublink_2", a, b).resample("15min").mean()
    v = vband(a, b)
    on = (r >= wet).fillna(False)
    t = r.index[on.values]
    grp = (t.to_series().diff() > pd.Timedelta(merge)).cumsum()
    rows = []
    for _, tt in t.to_series().groupby(grp.values):
        s0, s1 = tt.iloc[0], tt.iloc[-1] + pd.Timedelta("30min")
        total = float((r.loc[s0:s1 - pd.Timedelta("1min")] * 0.5).sum())
        if total < min_total:
            continue
        hrs = pd.date_range(s0.floor("h"), s1.ceil("h"), freq="h", inclusive="left")
        cover = lambda x: x.loc[s0:s1].resample("h").count().reindex(hrs, fill_value=0).gt(0).mean()
        pre0 = s0 - pd.Timedelta(pre)
        base_c, base_v = c.loc[pre0:s0].median(), v.loc[pre0:s0].median()
        cc, cv = cover(c), cover(v)
        if not (cc >= min_cover and cv >= min_cover and np.isfinite(base_c) and np.isfinite(base_v)):
            continue
        w1 = s1 + pd.Timedelta(post)
        dc, dv = c.loc[s0:w1] - base_c, v.loc[s0:w1] - base_v
        ph, share = _phase(cat.loc[s0:s1].values.ravel())
        rows.append(dict(start_et=to_et(pd.Series(0, index=[s0])).index[0],
                         end_et=to_et(pd.Series(0, index=[s1])).index[0], start_utc=s0, end_utc=s1,
                         phase=ph, phase_share=round(share, 2), hours=(s1 - s0) / pd.Timedelta("1h"),
                         asos_total_mm=round(total, 1), asos_peak_mmh=round(float(r.loc[s0:s1].max()), 2),
                         drop_66ghz_db=round(float(dv.min()), 1), drop_5p6ghz_db=round(float(dc.min()), 1),
                         cover_66ghz=round(cv, 2), cover_5p6ghz=round(cc, 2),
                         samples_per_h_66ghz=round(vband(s0, s1).count() / max((s1 - s0) / pd.Timedelta("1h"), 1), 1)))
    df = pd.DataFrame(rows)
    df["ratio_66_over_5p6"] = (df.drop_66ghz_db / df.drop_5p6ghz_db.where(df.drop_5p6ghz_db < -0.5)).round(1)
    for ev, e in DB_EV.items():                    # flag the paper's two events
        x0, x1 = et_to_utc(e["x0"]), et_to_utc(e["x1"])
        df.loc[(df.start_utc < x1) & (df.end_utc > x0), "paper_fig12"] = ev
    FIG.mkdir(exist_ok=True)
    df.drop(columns=["start_utc", "end_utc"]).to_csv(FIG / "dualband_events.csv", index=False)
    print(f"{len(df)} events with both radios ({BOTH[0]} to {BOTH[1][:10]}): "
          + ", ".join(f"{k} {n}" for k, n in df.phase.value_counts().items()) + "; figures/dualband_events.csv")
    check("A4", "events with both radios (scan)", int(len(df)))
    for ph in ("rain", "snow", "mixed"):
        x = df[df.phase == ph]
        if len(x):
            check("A4", f"median ~66 GHz drop, {ph} events (n={len(x)})", float(x.drop_66ghz_db.median()), unit="dB")
            check("A4", f"median 5.6 GHz drop, {ph} events (n={len(x)})", float(x.drop_5p6ghz_db.median()), unit="dB")
    return df


def pick(df, n_rain=4, n_snow=4):
    """The strongest events by ASOS total: n_rain rain, n_snow snow or mixed (the paper's two always included)."""
    df = df.sort_values("asos_total_mm", ascending=False)
    keep = []
    for phases, n in ((("rain",), n_rain), (("snow", "mixed"), n_snow)):
        x = df[df.phase.isin(phases)]
        paper = x[x.paper_fig12.notna()].drop_duplicates("paper_fig12")     # the largest part of each paper event
        sel = list(paper.index) + list(x[x.paper_fig12.isna()].index)
        keep += sorted(sel[:n], key=lambda i: df.at[i, "start_et"])
    return df.loc[keep]


def gallery(df, n_rain=4, n_snow=4, pad="6h"):
    """Small multiples of the picked events, relative to each radio's 6-h pre-event baseline.
    Saves figures/dualband_gallery.{png,pdf}."""
    sel = pick(df, n_rain, n_snow)
    ncol = 4
    nrow = int(np.ceil(len(sel) / ncol))
    fig = plt.figure(figsize=(14, 3.6 * nrow + 0.4))
    pad = pd.Timedelta(pad)
    for k, (_, e) in enumerate(sel.iterrows()):
        a, b = e.start_utc - pad, e.end_utc + pad
        base0 = e.start_utc - pd.Timedelta("6h")
        c = level(DB_CML, "sublink_2", base0 - pd.Timedelta("1h"), b).resample("15min").mean()
        v = vband(base0 - pd.Timedelta("1h"), b)
        d = dict(c=to_et(c - c.loc[base0:e.start_utc].median()),
                 v=to_et(v - v.loc[base0:e.start_utc].median()),
                 asos=to_et(asos_rate(a, b).resample("30min").mean()))
        x0, x1 = to_et(pd.Series(0, index=[a, b])).index
        i, j = divmod(k, ncol)
        h = (1 - 0.06) / nrow
        box = (0.05 + j * 0.24, 1 - 0.06 - (i + 1) * h + 0.06 / nrow, 0.19, h - 0.19 / nrow)
        pmax = max(2.0, float(d["asos"].loc[x0:x1].max()) * 1.15)
        lo = min(-6.0, float(np.nanmin([d["v"].loc[x0:x1].min(), d["c"].loc[x0:x1].min()])) - 2)
        axp, axr = _pair(fig, box, x0, x1, d, rss_lim=(lo, 3), pr_lim=(0, pmax), ylabels=(j == 0))
        hours = (x1 - x0) / pd.Timedelta("1h")
        axr.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 6 if hours <= 36 else 12)))
        axr.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: mdates.num2date(x).strftime(
            "%b %-d" if mdates.num2date(x).hour == 0 else "%H:%M")))
        tag = f"  [paper Fig 12, {e.paper_fig12}]" if isinstance(e.paper_fig12, str) else ""
        axp.set_title(f"{e.phase}: {e.start_et:%Y-%m-%d}{tag}\n{e.asos_total_mm:.0f} mm, ~66 GHz {e.drop_66ghz_db:+.0f} dB, "
                      f"5.6 GHz {e.drop_5p6ghz_db:+.0f} dB", loc="left", fontsize=8.5)
    fig.legend(handles=handles(), loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.0))
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"dualband_gallery.{ext}", dpi=170, bbox_inches="tight")
    cols = ["start_et", "phase", "hours", "asos_total_mm", "asos_peak_mmh", "drop_66ghz_db", "drop_5p6ghz_db",
            "ratio_66_over_5p6", "samples_per_h_66ghz", "paper_fig12"]
    return fig, sel[cols]


# ---- A5: post-event attenuation (accretion), the result of Fig 14 (b) and (c), from public data only. --------------

# The paper's Fig 14 comes from the classifier pipeline, which uses NYS Mesonet gauges (not public) to time the event
# ends. This module rebuilds the same two views from the OpenMesh record alone, with every rule stated here:
# 
# Events  ASOS 30-min mean rate (NYC, LGA, JFK) >= 0.2 mm/h, wet spells less than 3 h apart joined, total >= 2 mm,
#         at least 1 h long. Type from the ASOS present-weather minutes: rain when >= 80 % of the precipitating minutes
#         are rain; snow when >= 60 % are snow, mixed or ice and some are snow (the paper's rule: snow or mixed).
#         Wet snow / dry snow split by the event-mean wet-bulb temperature T_w (ASOS, Stull 2011): dry at <= -2 C,
#         wet at -2 to 2 C (the paper's split); a "snow" event with T_w above 2 C is dropped.
#         t = 0 is the end of the last wet 30-min interval. A link-event is followed until the next event starts
#         (at least 6 h later, else the event is dropped) or for 12 h.
# Links   every K-band and V-band sublink of 2.0.0 (80) at 10-min medians; kept: the sublinks that faded (90th
#         percentile of A during the event >= 2 dB) in at least one rain and one snow event, as the paper's 68.
# A       attenuation = median level over the 24 h before the event (>= 30 % valid) minus the level.
#         Attenuated: A >= max(2 dB, 3 x the standard deviation of the 24-h baseline) (the paper's rule).
# Dry     reference: days whose 12:00 UTC has no ASOS precipitation from 30 h before to 12 h after.
# 
# (b) one upper V-band link, record cml 18 sublink_1 (66.96 GHz, 1.3 km, the paper's link): a rain event and the two snow
#     events of Fig 11 (15-17 Jan 2024, dry; 12-14 Feb 2024, wet), aligned at the event end.
# (c) share of link-events attenuated from 6 h before to 12 h after the end, rain vs snow vs dry (95 % Wilson CI).

PERIOD = ("2023-10-29", "2026-11-01 23:59")
LINK_B = ("18", "sublink_1", "66.96 GHz, 1.3 km")
SNOW_B = {"dry snow, 15-17 Jan 2024": "2024-01-16 06:00", "wet snow, 12-14 Feb 2024": "2024-02-13 08:00"}  # UTC
STEPS = np.arange(-6 * 6, 12 * 6 + 1)             # 10-min steps from the event end
H = STEPS / 6.0                                    # the same in hours
OFFS = pd.to_timedelta(STEPS * 10, unit="min")
AFFECTED_DB, NOISE_K, RESP_DB = 2.0, 3.0, 2.0
ACC_COL = {"rain": "k", "snow": "#1aa7c6", "wet snow": "#7b3fa0", "dry snow": "#1aa7c6", "dry weather": "0.6"}
_cache = {}


def _wilson(k, n, z=1.96):
    n = np.asarray(n, dtype=float)
    p = np.where(n > 0, k / np.maximum(n, 1), np.nan)
    n = np.where(n > 0, n, np.nan)
    d = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / d
    w = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / d
    return p, c - w, c + w


def accretion_events(wet=0.2, merge="3h", min_total=2.0, min_hours=1.0, clean="6h"):
    """The ASOS precipitation events of the record period with type, wet-bulb and the start of the next event (UTC)."""
    if "events" in _cache:
        return _cache["events"]
    a, b = PERIOD
    r = asos_rate(a, b).resample("30min").mean()
    cat = asos_frame(a, b, ("NYC", "LGA", "JFK"), "precip_category")
    t_air = asos_frame(a, b, ("NYC", "LGA", "JFK"), "temperature")
    rh = asos_frame(a, b, ("NYC", "LGA", "JFK"), "relative_humidity").clip(0, 100)
    twb = pd.Series(np.nanmean(wet_bulb(t_air.values, rh.values), axis=1), index=t_air.index)
    t = r.index[(r >= wet).fillna(False).values]
    grp = (t.to_series().diff() > pd.Timedelta(merge)).cumsum()
    rows = []
    for _, tt in t.to_series().groupby(grp.values):
        s0, s1 = tt.iloc[0], tt.iloc[-1] + pd.Timedelta("30min")
        total = float((r.loc[s0:s1 - pd.Timedelta("1min")] * 0.5).sum())
        if total < min_total or (s1 - s0) < pd.Timedelta(hours=min_hours):
            continue
        n = pd.Series(cat.loc[s0:s1].values.ravel()).value_counts()
        rain, snow, other = n.get("rain", 0), n.get("snow", 0), n.get("mix", 0) + n.get("ice", 0)
        tot = rain + snow + other
        kind = ("rain" if tot and rain / tot >= 0.8 else
                "snow" if tot and snow > 0 and (snow + other) / tot >= 0.6 else None)
        rows.append(dict(start=s0, end=s1, kind=kind, total_mm=round(total, 1), hours=(s1 - s0) / pd.Timedelta("1h"),
                         twb_mean=float(twb.loc[s0:s1].mean())))
    ev = pd.DataFrame(rows)
    ev["next_start"] = ev.start.shift(-1).fillna(pd.Timestamp(PERIOD[1]))
    ev["prev_end"] = ev.end.shift(1).fillna(pd.Timestamp(PERIOD[0]))
    ev.loc[(ev.kind == "snow") & (ev.twb_mean > 2), "kind"] = None      # warm "snow" (ice pellets / hail codes)
    ev = ev[ev.kind.notna() & (ev.next_start - ev.end >= pd.Timedelta(clean))].reset_index(drop=True)
    ev.loc[ev.kind == "snow", "snow_class"] = np.where(ev.loc[ev.kind == "snow", "twb_mean"] <= -2, "dry snow", "wet snow")
    dry = r.isna() | (r <= 0)
    noon = pd.date_range(PERIOD[0], PERIOD[1], freq="D") + pd.Timedelta("12h")
    ok = [x for x in noon if dry.loc[x - pd.Timedelta("30h"): x + pd.Timedelta("12h")].all()
          and r.loc[x - pd.Timedelta("30h"): x + pd.Timedelta("12h")].notna().mean() > 0.9]
    dw = pd.DataFrame(dict(start=ok, end=ok, kind="dry weather", next_start=[x + pd.Timedelta("13h") for x in ok]))
    _cache["events"] = (ev, dw)
    return ev, dw


def _level10(cml, sub):
    k = (cml, sub)
    if k not in _cache:
        _cache[k] = level(cml, sub).resample("10min").median()
    return _cache[k]


def link_events(cml, sub, ev):
    """A(t) of one sublink for every event row: (table, traces array [n_events x len(H)])."""
    x = _level10(cml, sub)
    rows, tr = [], []
    for e in ev.itertuples():
        pre = x.loc[e.start - pd.Timedelta("24h"): e.start - pd.Timedelta("10min")]
        if pre.notna().mean() < 0.3:
            continue
        base, sd = pre.median(), pre.std()
        win = x.reindex(e.end + OFFS)
        a = (base - win).to_numpy(dtype=float, copy=True)
        a[(H > 0) & (win.index.values >= np.datetime64(e.next_start))] = np.nan       # stop at the next event
        if e.kind == "dry weather":
            dur = np.array([0.0])
        else:
            dur = (base - x.loc[e.start:e.end]).values
        post6 = a[(H >= 0) & (H <= 6)]
        cover = np.concatenate([np.isfinite(dur), np.isfinite(post6)]).mean()
        if cover < 0.6:
            continue
        rows.append(dict(cml_id=cml, sublink_id=sub, kind=e.kind, start=e.start, end=e.end,
                         snow_class=getattr(e, "snow_class", None), twb_mean=getattr(e, "twb_mean", np.nan),
                         a_p90=np.nanpercentile(dur, 90) if np.isfinite(dur).any() else np.nan,
                         thr=max(AFFECTED_DB, NOISE_K * (sd if np.isfinite(sd) else 0))))
        tr.append(a)
    return pd.DataFrame(rows), np.array(tr).reshape(len(tr), len(H))


def study():
    """Every K/V sublink x event (and dry reference). Returns (table, traces) for the kept sublinks."""
    if "study" in _cache:
        return _cache["study"]
    ev, dw = accretion_events()
    m = sublink_meta(with_additional=False)
    kv = m[m.frequency >= 20_000][["cml_id", "sublink_id"]].values
    T, TR = [], []
    for cml, sub in kv:
        t, tr = link_events(str(cml), sub, pd.concat([ev, dw], ignore_index=True))
        T.append(t); TR.append(tr)
    T = pd.concat(T, ignore_index=True)
    TR = np.vstack([x for x in TR if len(x)])
    resp = T[T.kind != "dry weather"].assign(r=lambda d: d.a_p90 >= RESP_DB)
    both = resp[resp.r].groupby(["cml_id", "sublink_id"]).kind.nunique()
    keep = set(both[both == 2].index)
    sel = np.array([(c, s) in keep for c, s in zip(T.cml_id, T.sublink_id)])
    _cache["study"] = (T[sel].reset_index(drop=True), TR[sel], len(kv), len(keep))
    return _cache["study"]


def share():
    """(c): share of link-events attenuated at each step, per kind, with the 95 % CI."""
    T, TR, n_all, n_keep = study()
    out = {}
    att = np.where(np.isfinite(TR), TR >= T.thr.values[:, None], np.nan)
    for k in ("rain", "snow", "dry weather"):
        z = att[(T.kind == k).values]
        n = np.isfinite(z).sum(axis=0)
        p, lo, hi = _wilson(np.nansum(z, axis=0), n)
        out[k] = pd.DataFrame(dict(share=p, lo=lo, hi=hi, n=n), index=H)
    return out, T, n_all, n_keep


def panel_b(ax):
    """(b): link 18 sublink_1 after the largest rain event and the two snow events of Fig 11."""
    ev, _ = accretion_events()
    cml, sub, lab = LINK_B
    t, tr = link_events(cml, sub, ev)
    curves = {}
    rn = t[(t.kind == "rain") & ((t.end + pd.Timedelta("12h")) <= ev.set_index("end").loc[t.end, "next_start"].values)]
    if len(rn):
        i = rn.a_p90.idxmax()
        curves[f"rain, {t.at[i, 'start']:%-d %b %Y}"] = tr[i]
    for name, when in SNOW_B.items():
        hit = t[(t.start <= pd.Timestamp(when)) & (t.end >= pd.Timestamp(when))]
        if len(hit):
            curves[name] = tr[hit.index[0]]
    for name, a in curves.items():
        c = ACC_COL["rain"] if name.startswith("rain") else ACC_COL[name.split(",")[0]]
        y = pd.Series(a, index=H).rolling(3, center=True, min_periods=1).median()
        ax.plot(H, y, color=c, lw=2, label=name)
    ax.axvline(0, color="0.4", lw=1, ls="--"); ax.axhline(0, color="0.7", lw=0.8)
    ax.set_xlim(-6, 12); ax.set_xticks([-6, 0, 6, 12])
    ax.set_xlabel("Hours from the event end"); ax.set_ylabel("Attenuation A (dB)")
    ax.set_title(f"(b) record cml {cml} {sub}: {lab}", loc="left", fontsize=9.5)
    ax.legend(fontsize=7.5, loc="upper right"); ax.grid(alpha=.4)
    return curves


def fig14():
    """Saves figures/fig14bc_post_event.{png,pdf} and checks the paper's two statements."""
    fig, (axb, axc) = plt.subplots(1, 2, figsize=(10, 3.6))
    curves = panel_b(axb)
    at = lambda a, h: float(np.nanmedian(a[(H >= h - 0.25) & (H <= h + 0.25)]))
    # the paper (Sec 5.3, its own event ends): rain below 1 dB within ~30 min; wet snow ~11 dB at the end, ~3 dB at
    # +2 h; dry snow 7-9 dB through the next 12 h
    paper_b = {("rain", 0.5): "< 1", ("wet snow", 0): "~11", ("wet snow", 2): "~3", ("dry snow", 2): "7-9",
               ("dry snow", 6): "7-9", ("dry snow", 12): "7-9"}
    for name, a in curves.items():
        kind = "rain" if name.startswith("rain") else name.split(",")[0]
        for h in (0, 0.5, 2, 6, 12):
            p = paper_b.get((kind, h))
            check("A5", f"(b) {kind}: A at +{h:g} h" + (f" (paper {p} dB)" if p else ""), round(at(a, h), 1), unit="dB")
    names = list(curves)
    r_ = [n for n in names if n.startswith("rain")]
    if r_ and all(n in curves for n in SNOW_B):
        a6 = {k: at(curves[k], 6) for k in names}
        order = (a6[list(SNOW_B)[0]] > a6[list(SNOW_B)[1]] > a6[r_[0]])
        check("A5", "(b) A at +6 h: dry snow > wet snow > rain", "yes" if order else "no", "yes")
    sh, T, n_all, n_keep = share()
    for k, d in sh.items():
        axc.fill_between(d.index, d.lo * 100, d.hi * 100, color=ACC_COL[k], alpha=.15, lw=0)
        n_ev = int((T.kind == k).sum())
        axc.plot(d.index, d.share * 100, color=ACC_COL[k], lw=2, label=f"{k} ({n_ev} link-events)")
    axc.axvline(0, color="0.4", lw=1, ls="--")
    axc.set_xlim(-6, 12); axc.set_xticks([-6, 0, 6, 12]); axc.set_ylim(0, None)
    axc.set_xlabel("Hours from the event end"); axc.set_ylabel("Link-events attenuated (%)")
    axc.set_title(f"(c) {n_keep} of {n_all} K/V sublinks (faded in rain and snow)", loc="left", fontsize=9.5)
    axc.legend(fontsize=7.5); axc.grid(alpha=.4)
    fig.suptitle("A5 (Fig 14b, c): post-event attenuation, public data only (ASOS / METAR event ends)", x=0.01,
                 ha="left", fontsize=10)
    v = lambda k, h: round(float(sh[k].share.loc[h]) * 100, 1)
    check("A5", "(c) sublinks kept (paper: 68)", n_keep)
    for k in ("snow", "rain"):
        n = int((T.kind == k).sum())
        check("A5", f"(c) {k}: link-events", n)
    paper = {("snow", 0): 40, ("rain", 0): 13, ("snow", 12): 10, ("rain", 12): 4}
    for (k, h), p in paper.items():
        check("A5", f"(c) {k}: % attenuated at +{h} h (paper ~{p} %)", v(k, h), unit="%")
    check("A5", "(c) dry weather: % attenuated, median over the window (paper ~3 %)",
          round(float(sh["dry weather"].share.median()) * 100, 1), unit="%")
    for h in (0, 3, 6, 12):
        check("A5", f"(c) snow share > rain share at +{h} h", "yes" if v("snow", h) > v("rain", h) else "no", "yes")
    FIG.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig14bc_post_event.{ext}", dpi=200, bbox_inches="tight")
    return pd.DataFrame({k: d.share.loc[[-6, 0, 1, 2, 3, 6, 12]] * 100 for k, d in sh.items()}).round(1)


# ---- A5 extra: more antenna views (recovery time; wet vs dry snow) ---------------------------------------------------

def recovery_hours(a, steps_hold=6, below_db=1.0):
    """Hours from the event end until A stays below `below_db` for `steps_hold` 10-min steps (NaN: not within 12 h)."""
    post = a[H >= 0]
    ok = np.isfinite(post) & (post < below_db)
    for i in range(len(post) - steps_hold + 1):
        if ok[i:i + steps_hold].all():
            return H[H >= 0][i]
    return np.nan


def fig14_extra():
    """Antenna views beyond the paper, from the same link-events as Fig 14c (A5):
    (a) time to recover (A below 1 dB for 1 h) after rain, wet snow and dry snow, as an ECDF (not recovered within
    12 h: right of the axis); (b) share of attenuated link-events after wet vs. dry snow vs. rain.
    Saves figures/fig14x_antenna_extra.{png,pdf}."""
    T, TR, n_all, n_keep = study()
    cls = np.where(T.kind == "rain", "rain", np.where(T.snow_class == "dry snow", "dry snow",
                   np.where(T.snow_class == "wet snow", "wet snow", "")))
    rec = np.array([recovery_hours(a) for a in TR])
    resp = (T.a_p90 >= RESP_DB).values
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
    out = {}
    for k in ("rain", "wet snow", "dry snow"):
        m = (cls == k) & resp
        r = np.where(np.isnan(rec[m]), np.inf, rec[m])
        if not m.any():
            continue
        x = np.sort(r); y = np.arange(1, len(x) + 1) / len(x)
        a1.step(np.where(np.isinf(x), 12.5, x), y * 100, where="post", color=ACC_COL[k], lw=2,
                label=f"{k} ({m.sum()} link-events that faded)")
        out[k] = dict(n=int(m.sum()), median_h=float(np.median(r)), within_1h=float(np.mean(r <= 1) * 100),
                      not_in_12h=float(np.mean(np.isinf(r)) * 100))
        att = np.where(np.isfinite(TR[cls == k]), TR[cls == k] >= T.thr.values[cls == k][:, None], np.nan)
        n = np.isfinite(att).sum(axis=0)
        p, lo, hi = _wilson(np.nansum(att, axis=0), n)
        a2.fill_between(H, lo * 100, hi * 100, color=ACC_COL[k], alpha=.15, lw=0)
        a2.plot(H, p * 100, color=ACC_COL[k], lw=2, label=f"{k} ({int((cls == k).sum())} link-events)")
    a1.set_xlim(0, 12.5); a1.set_xticks([0, 1, 3, 6, 12]); a1.set_ylim(0, 100)
    a1.set_xlabel("Hours from the event end to recovery (A < 1 dB for 1 h)"); a1.set_ylabel("Link-events recovered (%)")
    a1.set_title("(a) recovery time", loc="left", fontsize=9.5); a1.legend(fontsize=7.5, loc="lower right"); a1.grid(alpha=.4)
    a2.axvline(0, color="0.4", lw=1, ls="--"); a2.set_xlim(-6, 12); a2.set_xticks([-6, 0, 6, 12]); a2.set_ylim(0, None)
    a2.set_xlabel("Hours from the event end"); a2.set_ylabel("Link-events attenuated (%)")
    a2.set_title("(b) wet vs. dry snow vs. rain", loc="left", fontsize=9.5); a2.legend(fontsize=7.5); a2.grid(alpha=.4)
    fig.suptitle("A5+ (beyond the paper): antenna recovery after rain, wet snow and dry snow", x=0.01, ha="left",
                 fontsize=10)
    for k, v in out.items():
        check("A5+", f"{k}: median recovery time ({v['n']} faded link-events)", round(v["median_h"], 1), unit="h")
        check("A5+", f"{k}: % recovered within 1 h", round(v["within_1h"], 1), unit="%")
        check("A5+", f"{k}: % not recovered within 12 h", round(v["not_in_12h"], 1), unit="%")
    if {"rain", "wet snow", "dry snow"} <= set(out):
        o = out["dry snow"]["median_h"] > out["wet snow"]["median_h"] > out["rain"]["median_h"]
        check("A5+", "median recovery: dry snow > wet snow > rain", "yes" if o else "no")
    _save(fig, "fig14x_antenna_extra")
    return pd.DataFrame(out).T.round(1)


def _save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")


# ---- A6: Fig 14a, upper V-band links after the cold snow of 25-26 January 2026 ---------------------------------------
# The paper's five links come from the raw network archive; three are airFiber 60 LR radios missing from 2.0.0. Here:
# the five upper V-band paths of the record with the deepest fade in the snowy interval (one sublink per path, >= 80 %
# of the window), relative RSS = level - 75th percentile of the window (the paper's reference), offset by 10 dB.
# Recovery marker: the first time after the snowy interval that the centred 1-h mean of relative RSS is >= -0.5 dB.

A6_WIN = ("2026-01-24 07:00", "2026-01-27 05:30")        # ET, as the paper
A6_SNOW = ("2026-01-25 07:00", "2026-01-26 02:00")       # ET, the paper's snowy interval


def fig14a(n=5):
    """Saves figures/fig14a_cold_snow_links.{png,pdf}; returns the picked links with fade and recovery delay."""
    x0, x1 = pd.Timestamp(A6_WIN[0]), pd.Timestamp(A6_WIN[1])
    s0, s1 = pd.Timestamp(A6_SNOW[0]), pd.Timestamp(A6_SNOW[1])
    au, bu = et_to_utc(A6_WIN[0]), et_to_utc(A6_WIN[1])
    m = sublink_meta(with_additional=False)
    m = m[(m.frequency >= 63_000)]
    cand = []
    for cml, g in m.groupby("cml_id"):
        best = None
        for sub in g.sublink_id:
            s = to_et(level(cml, sub, au, bu).resample("10min").median())
            if s.loc[x0:x1].notna().mean() < 0.8:
                continue
            r = s - s.loc[x0:x1].quantile(0.75)
            fade = float(r.loc[s0:s1].rolling(12, min_periods=6).median().min())
            if best is None or fade < best[0]:
                best = (fade, sub, r)
        if best:
            row = g[g.sublink_id == best[1]].iloc[0]
            cand.append(dict(cml_id=cml, sublink_id=best[1], fade=best[0], r=best[2],
                             label=f"{row.frequency / 1e3:.1f} GHz, {row.length / 1e3:.1f} km"))
    pick = sorted(cand, key=lambda c: c["fade"])[:n]
    rate = to_et(asos_rate(au, bu, ("EWR", "JFK", "LGA", "NYC", "TEB")).resample("10min").mean())
    T = asos_frame(au, bu, ("EWR", "JFK", "LGA", "NYC", "TEB"), "temperature").mean(axis=1)
    T = to_et(T.resample("10min").mean())
    fig, (axp, axt, ax) = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True, gridspec_kw=dict(height_ratios=[1, 1, 4]))
    for a_ in (axp, axt, ax):
        a_.axvspan(s0, s1, color="#d4e8fb", lw=0, zorder=0)
    axp.plot(rate.index, rate.values, color="0.3", lw=1); axp.set_ylabel("ASOS\nmm/h")
    axt.plot(T.index, T.values, color="k", lw=1); axt.axhline(0, color="0.5", lw=0.6, ls=":"); axt.set_ylabel("T (°C)")
    rows = []
    for i, c in enumerate(pick):
        y = c["r"].loc[x0:x1]
        ax.axhline(-10 * i, color="0.6", lw=0.6, ls=(0, (3, 2)))
        ax.plot(y.index, y.values - 10 * i, color=COLORS[i % len(COLORS)], lw=0.9)
        ax.text(x0 + pd.Timedelta("1h"), -10 * i + 0.8, f"cml {c['cml_id']} {c['sublink_id']}: {c['label']}",
                fontsize=8, color=COLORS[i % len(COLORS)], path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
        sm = c["r"].rolling(6, center=True, min_periods=3).mean().loc[s1:]
        rec = sm[sm >= -0.5].index.min() if (sm >= -0.5).any() else pd.NaT
        if pd.notna(rec):
            ax.plot(rec, float(sm.loc[rec]) - 10 * i, marker="D", color="#d62728", ms=6, zorder=5)
        rows.append(dict(link=f"cml {c['cml_id']} {c['sublink_id']}", label=c["label"], fade_db=round(c["fade"], 1),
                         recovery_h_after_end=round((rec - s1) / pd.Timedelta("1h"), 1) if pd.notna(rec) else np.nan))
    ax.set_xlim(x0, x1); ax.set_ylabel("Relative RSS (dB), offset 10 dB"); ax.set_xlabel("Time (ET)")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d\n%H:%M"))
    for a_ in (axp, axt, ax):
        a_.grid(axis="x", alpha=.4)
    axp.set_title("A6 (Fig 14a): upper V-band paths of the record after the cold snow of 25-26 Jan 2026 "
                  "(red diamonds: recovery)", loc="left", fontsize=9.5)
    t = pd.DataFrame(rows).set_index("link")
    late = int((t.recovery_h_after_end.fillna(99) > 3).sum())
    check("A6", "links recovering > 3 h after the snow ends (paper: hours, most links)", late, (">=", 3))
    check("A6", "links not recovered by the end of the window (paper: the bottom link)",
          int(t.recovery_h_after_end.isna().sum()))
    check("A6", "air temperature max during the window (paper: below freezing)",
          round(float(T.loc[x0:x1].max()), 1), unit="°C")
    _save(fig, "fig14a_cold_snow_links")
    return t


# ---- A7: Fig 15, attenuation vs. path length, during and after the event ----------------------------------------------
# Events, types and the baseline as A5 (ASOS / METAR). During: the 30-min intervals of the event with an ASOS rate
# >= 1 mm/h (the paper's rule); after: the first 30 min after rain, the first hour after snow (the paper's windows).
# A sublink-event counts when its 24-h baseline is quiet (std <= 1 dB) and it has data in the window. Each point is a
# sublink's average over the storms of a class (the paper: "each point is a link's storm average"). Upper V-band (red)
# and sub-6 GHz (blue); lines are least-squares fits (slope in dB/km).

A7_BANDS = {"upper V-band": (63_000, 71_000, "#c0392b"), "sub-6 GHz": (0, 6_000, "#2e86c1")}
A7_POST = {"rain": "30min", "snow": "1h"}


def _a7_points():
    if "a7" in _cache:
        return _cache["a7"]
    ev, _ = accretion_events()
    a, b = PERIOD
    r30 = asos_rate(a, b).resample("30min").mean()
    meta = sublink_meta(with_additional=False)
    meta["band"] = None
    for k, (lo, hi, _) in A7_BANDS.items():
        meta.loc[(meta.frequency >= lo) & (meta.frequency < hi), "band"] = k
    meta = meta.dropna(subset=["band"])
    ds = om.open_links()
    ci = {str(c): k for k, c in enumerate(ds.cml_id.values)}
    si = {str(x): k for k, x in enumerate(ds.sublink_id.values)}
    idx = [(ci[str(m_.cml_id)], si[m_.sublink_id]) for m_ in meta.itertuples()]
    rows = []
    for e in ev.itertuples():                                  # one read of all links per event, then array maths
        w0, w1 = e.start - pd.Timedelta("24h"), e.end + pd.Timedelta("2h")
        x = ds[["rsl", "rsl_avg"]].sel(time=slice(w0, w1)).load()
        lv = x.rsl.fillna(x.rsl_avg).resample(time="10min").median()
        t = pd.DatetimeIndex(lv.time.values)
        v = lv.values                                          # (cml, sublink, time)
        pre = v[:, :, t < e.start]
        with np.errstate(all="ignore"):
            ok = (np.isfinite(pre).mean(axis=2) >= 0.3) & (np.nanstd(pre, axis=2) <= 1.0)
            A = np.nanmedian(pre, axis=2)[:, :, None] - v
            wet = r30.loc[e.start:e.end - pd.Timedelta("1min")]
            wet = wet[wet >= 1.0].index
            win = np.zeros(len(t), bool)
            for w in wet:
                win |= (t >= w) & (t < w + pd.Timedelta("30min"))
            dur = np.nanmean(A[:, :, win], axis=2) if win.any() else np.full(A.shape[:2], np.nan)
            pw = (t >= e.end) & (t < e.end + pd.Timedelta(A7_POST[e.kind]))
            aft = np.nanmean(A[:, :, pw], axis=2) if pw.any() else np.full(A.shape[:2], np.nan)
        rate = float(r30.loc[wet].mean()) if len(wet) else np.nan
        for m_, (c, k) in zip(meta.itertuples(), idx):
            if ok[c, k]:
                rows.append(dict(cml_id=m_.cml_id, sublink_id=m_.sublink_id, band=m_.band, kind=e.kind,
                                 length_km=m_.length / 1e3, during=dur[c, k], after=aft[c, k], rate=rate))
    P = pd.DataFrame(rows)
    _cache["a7"] = P
    return P


def fig15():
    """Saves figures/fig15_post_len.{png,pdf}: a 2 x 2 grid (rows rain / snow, columns during / after)."""
    P = _a7_points()
    S = P.groupby(["cml_id", "sublink_id", "band", "kind"]).agg(
        length_km=("length_km", "first"), during=("during", "mean"), after=("after", "mean"), n=("during", "size")
    ).reset_index()
    fig, axs = plt.subplots(2, 2, figsize=(9, 6.2), sharex=True)
    slopes = {}
    for i, kind in enumerate(("rain", "snow")):
        for j, col in enumerate(("during", "after")):
            ax = axs[i, j]
            for band, (_, _, c) in A7_BANDS.items():
                q = S[(S.kind == kind) & (S.band == band)].dropna(subset=[col])
                if len(q) < 3:
                    continue
                ax.scatter(q.length_km, q[col], s=10, color=c, alpha=.55, lw=0)
                k_, b_ = np.polyfit(q.length_km, q[col], 1)
                xx = np.array([q.length_km.min(), q.length_km.max()])
                ax.plot(xx, k_ * xx + b_, color=c, lw=2, label=f"{band}: {k_:+.2f} dB/km, n={len(q)}")
                slopes[(kind, col, band)] = (k_, float(q[col].median()), len(q))
            ax.axhline(0, color="0.6", lw=0.6)
            ax.set_title(f"{kind}, {col}" + (f" (first {A7_POST[kind]})" if col == "after" else " (>= 1 mm/h)"),
                         loc="left", fontsize=9.5)
            ax.legend(fontsize=7.5); ax.grid(alpha=.4)
            if j == 0:
                ax.set_ylabel("Attenuation (dB)")
            if i == 1:
                ax.set_xlabel("Path length (km)")
    fig.suptitle("A7 (Fig 15): attenuation vs. path length; each point a sublink's storm average", x=0.01, ha="left",
                 fontsize=10)
    paper = {("rain", "during", "upper V-band"): 1.05, ("snow", "during", "upper V-band"): 0.30}
    for (kind, col, band), (k_, med, n) in slopes.items():
        p = paper.get((kind, col, band))
        check("A7", f"{band}, {kind}, {col}: slope" + (f" (paper {p:+.2f})" if p is not None else ""),
              round(k_, 2), unit="dB/km")
        check("A7", f"{band}, {kind}, {col}: median attenuation (n={n})", round(med, 2), unit="dB")
    r = lambda kind: float(P[P.kind == kind].drop_duplicates(["kind", "rate"]).rate.mean())
    check("A7", "mean ASOS rate in the >= 1 mm/h intervals, rain (paper 4.8)", round(r("rain"), 1), unit="mm/h")
    check("A7", "mean ASOS rate in the >= 1 mm/h intervals, snow (paper 2.0)", round(r("snow"), 1), unit="mm/h")
    v = lambda k: slopes.get(k, (np.nan,))[0]
    check("A7", "upper V-band slope during: rain > snow",
          "yes" if v(("rain", "during", "upper V-band")) > v(("snow", "during", "upper V-band")) else "no", "yes")
    post_flat = all(abs(v((k, "after", b))) < abs(v(("rain", "during", "upper V-band")))
                    for k in ("rain", "snow") for b in A7_BANDS if (k, "after", b) in slopes)
    check("A7", "after the event: slopes flatter than upper V-band in rain", "yes" if post_flat else "no", "yes")
    _save(fig, "fig15_post_len")
    return S


# ---- D: the data (start of the notebook) ----------------------------------------------------------------------------

def _capture(fn, name, *a, **k):
    """Run a plotting function of the record's own package (openmesh_tools), which calls plt.show(), and save the
    figures it draws as figures/<name>[_n].{png,pdf}. Returns the function's result."""
    show, before = plt.show, set(plt.get_fignums())
    plt.show = lambda *a_, **k_: None
    try:
        res = fn(*a, **k)
    finally:
        plt.show = show
    new = [n for n in plt.get_fignums() if n not in before]
    for i, n in enumerate(new):
        _save(plt.figure(n), name if len(new) == 1 else f"{name}_{i + 1}")
    return res


def network_overview():
    """D1: the paths on a map by band, with the ASOS gauges and the PWS stations (PWS record), and the per-band
    table. Saves figures/d1_network_map and d1_link_features_{1,2}. Uses the record's openmesh_tools.plots."""
    from openmesh_tools import io as oio, plots
    lm = oio.link_meta()
    pmeta = fetch("pws") / "pws_metadata.csv"
    _capture(plots.network_map, "d1_network_map", lm, pws_metadata=str(pmeta))
    _capture(plots.link_features, "d1_link_features", lm, fontsize=11)
    return plots.network_table(lm)


def weather_overview():
    """D2: the three winters at JFK (GHCN daily snowfall, snow depth, max / min temperature), with the ASOS events of
    A5 marked by type and the record's ten radar days. Saves figures/d2_weather_overview.{png,pdf}."""
    g = ghcn()
    j = g[g.ghcn_id == "USW00094789"].copy()               # JFK, NWS first-order station
    j["date"] = pd.to_datetime(j.date)
    ev, _ = accretion_events()
    from openmesh_tools import io as oio
    rd = oio.radar_events()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 5.2), sharex=True, gridspec_kw=dict(height_ratios=[1.3, 1]))
    a1.bar(j.date, j.snowfall_mm / 10, width=1.0, color="#1aa7c6", label="snowfall (cm)")
    a1.plot(j.date, j.snow_depth_mm / 10, color="#1b4f72", lw=1, label="snow depth (cm)")
    for e in ev.itertuples():
        c = "#1aa7c6" if e.kind == "snow" else "0.75"
        a1.axvline(e.start, ymin=0.93, ymax=1.0, color=c, lw=1.2)
    for d_, k in zip(rd.day, rd.kind):
        a1.axvline(d_, color="#7d3c98" if k == "snow" else "#b9770e", lw=0.8, ls="--")
    a1.set_ylabel("cm"); a1.legend(loc="upper left", fontsize=8)
    a1.set_title("D2: JFK (GHCN-Daily): snowfall, snow depth and temperature; ticks on top: ASOS events (blue snow, gray "
                 "rain); dashed: the record's radar days (purple snow, brown rain)", loc="left", fontsize=9)
    a2.fill_between(j.date, j.tmin_c, j.tmax_c, color="#f5b7b1", lw=0)
    a2.axhline(0, color="0.4", lw=0.8); a2.set_ylabel("T min-max (°C)")
    for a_ in (a1, a2):
        a_.grid(alpha=.3)
    _save(fig, "d2_weather_overview")
    w = j[j.date.dt.month.isin([11, 12, 1, 2, 3])]
    season = (w.date - pd.offsets.MonthBegin(11)).dt.year.where(w.date.dt.month >= 11, w.date.dt.year - 1)
    tab = w.groupby(season).agg(snowfall_cm=("snowfall_mm", lambda s: s.sum() / 10),
                                snow_days=("snowfall_mm", lambda s: int((s >= 10).sum())),
                                max_depth_cm=("snow_depth_mm", lambda s: s.max() / 10))
    tab.index = [f"{y}-{str(y + 1)[2:]}" for y in tab.index]
    tab["ASOS snow events (A5)"] = [int(((ev.kind == "snow") & (ev.start.dt.year + (ev.start.dt.month >= 11) - 1
                                                                 == int(s[:4]))).sum()) for s in tab.index]
    tab["ASOS rain events (A5)"] = [int(((ev.kind == "rain") & (ev.start.dt.year + (ev.start.dt.month >= 11) - 1
                                                                 == int(s[:4]))).sum()) for s in tab.index]
    return tab.round(1)


def sampling():
    """D3: the record's sampling over time (1-min aggregates to Apr 2025, the network's polling interval after it),
    from the record's openmesh_tools.plots.windows. Saves figures/d3_sampling."""
    from openmesh_tools import plots
    return _capture(plots.windows, "d3_sampling")


# ---- X: additional analyses with the record's own tools (end of the notebook) -----------------------------------------

X_DAYS = ["2023-11-22", "2023-12-18", "2024-03-10", "2024-03-23", "2024-02-13"]   # radar days with minute data


def accumulation(days=X_DAYS):
    """X2: rain from the links (ITU-R P.838-3 power law, the record's analysis.rain_accumulation) against the radar along
    the same paths, the ASOS gauges and GHCN, on the record's radar days with minute data: four rain days and the
    wet-snow day 13 Feb 2024 (the Fig 11b event). The power law is a rain retrieval: on the snow day its result is
    attenuation-equivalent rain. Saves figures/x2_accumulation."""
    from openmesh_tools import analysis, plots, io as oio
    kinds = dict(zip(oio.radar_events().day.dt.strftime("%Y-%m-%d"), oio.radar_events().kind))
    orig = analysis.radar_on_paths                 # the record's helper reads the "rain" radar file; snow days have
    analysis.radar_on_paths = lambda day, ids, kind=None: orig(day, ids, kinds.get(pd.Timestamp(day).strftime(
        "%Y-%m-%d"), "rain"))                      # their own file, so pick it by the day's kind
    try:
        tab, res = analysis.rain_accumulation(days)
    finally:
        analysis.radar_on_paths = orig
    _capture(plots.accumulation, "x2_accumulation", res)
    for d_ in days:
        c = tab[d_]
        ratio = c["links, median (mm)"] / c["ASOS, median (mm)"] if c["ASOS, median (mm)"] else np.nan
        kind = "snow" if d_ == "2024-02-13" else "rain"
        check("X2", f"{d_} ({kind}): links / ASOS day total", round(float(ratio), 2))
    return tab


def outages(days=X_DAYS):
    """X3: share of minutes without a value per band and rain class at the gauges (the record's analysis.outages)."""
    from openmesh_tools import analysis
    return analysis.outages(days)
