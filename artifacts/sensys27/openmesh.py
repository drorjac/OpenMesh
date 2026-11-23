"""NYC Mesh link analysis (paper Sec. 3 and 5) from the OpenMesh v2.1.0 record, for 02_openmesh_explorer.ipynb (part 2).

    setup()               fetch the record by DOI (md5 checked) and import its reader, tools/openmesh_tools
    dataset_numbers()     A1  abstract, Sec 3, Table 2
    snowstorm_links()              A2  Fig 10e, five upper V-band links, 22-24 Feb 2026
    dry_vs_wet_snow()               A3  Fig 11, four bands in dry vs. wet snow
    two_frequencies(), two_frequencies_events(), two_frequencies_gallery()   A4  Fig 12, the dual-band path, and every event both radios saw
    post_event()               A6  Fig 14 (b, c), post-event attenuation

The few series the record lacks or holds only in part are read from data/ (README, "The files in data/").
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



# ---- Reader: the OpenMesh v2.1.0 record through its own package, plus two series it holds only in part -----------

TZ = "America/New_York"
om = None                                  # openmesh_tools, set by setup()

# cml 173 (CCNY <-> Sugar Hill, 1855.8 m), 65.88 GHz radio received at Sugar Hill = the record's cml 173 sublink_3.
# The record keeps fewer minutes of it than the 15-min series the paper used (data/, 67 % of its 15-min means
# identical to the record's, the rest from more minutes); Fig 12 reads that series, as the paper.
VBAND = ("173", "sublink_3")
VBAND_CSV = DATA / "cml173_vband_65880.csv"

# cml 381 sublink_1 (5916 -> its station 155, 66.96 GHz, 1821.9 m) starts in the record on 2024-04-03. Before that,
# the access point's own series (OpenMesh 2.0.0 cml 18 sublink_1, which 2.1 drops because an access point's own series
# is not one path) fills it: of the access point's four paths it matches this one best (where both exist, 69 % of
# 148 k minutes within 1 dB, median -1 dB, r = 0.93). A best guess, not a measured assignment (README).
FILL = {("381", "sublink_1"): (DATA / "cml381_s1_ap_2023-10_2024-04.csv.gz", "2024-04-03")}
_FILL = {}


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


def sublink_meta(with_additional=False):
    """links_metadata.csv of the record (every series of the artifact is on one of its sublinks)."""
    m = _need().sublink_meta()
    m["additional"] = False
    return m


def _fill_series(key):
    if key not in _FILL:
        f, cut = FILL[key]
        s = pd.read_csv(f, index_col="time_utc", parse_dates=True)["rsl_dbm"]
        _FILL[key] = s.loc[:pd.Timestamp(cut) - pd.Timedelta("1min")]
    return _FILL[key]


def fill(x):
    """Add the FILL series to x (a loaded Dataset with rsl, or the rsl DataArray, any subset of the record) where x
    has no value: the merge point of data/ into the record. Returns x unchanged when x holds none of the FILL keys."""
    import xarray as xr
    da = x["rsl"] if isinstance(x, xr.Dataset) else x
    out = da
    for key in FILL:
        hit = (da.cml_id.astype(str) == key[0]) & (da.sublink_id == key[1])
        if not bool(hit.any()):
            continue
        s = _fill_series(key)
        t = pd.DatetimeIndex(da.time.values)
        if t.size == 0 or t[0] > s.index[-1]:
            continue
        f = xr.DataArray(s.reindex(t).values.astype(da.dtype), coords={"time": da.time}, dims="time")
        out = xr.where(hit & out.isnull() & f.notnull(), f, out)
    out = out.transpose(*da.dims).assign_attrs(da.attrs)
    if isinstance(x, xr.Dataset):
        x = x.copy()
        x["rsl"] = out
        return x
    return out


def vband(start=None, end=None):
    """The cml 173 V-band series as the paper: 15-min mean level (dBm), UTC index (from data/)."""
    s = pd.read_csv(VBAND_CSV, index_col="time_utc", parse_dates=True)["rsl_dbm"]
    return s.loc[start:end]


def level(cml_id, sublink, start=None, end=None):
    """One sublink's level (dBm, UTC): the record's rsl where present (1-min era, to 2025-04-21), else rsl_avg
    (the network's polling interval afterwards). For (173, sublink_3) the paper's 15-min series; for (381, sublink_1)
    the record with the FILL series before 2024-04-03."""
    if (str(cml_id), sublink) == VBAND:
        return vband(start, end)
    x = _need().links([str(cml_id)], start, end, variables=("rsl", "rsl_avg"), sublinks=[sublink])
    x = fill(x).isel(cml_id=0, sublink_id=0)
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


PWS_CSV = DATA / "pws_fig11_2024.csv"
PWS_META = DATA / "pws_metadata.csv"


def pws(start, end, var="rainfall_amount"):
    """Weather Underground PWS for the two Fig 11 events (data/pws_fig11_2024.csv, 37 stations, 5-min, UTC), one
    column per station. rainfall_rate: mm/h; rainfall_amount: mm per 5 min; temperature: deg C; relative_humidity: %.
    Extract of the OpenMesh PWS record (Zenodo 10.5281/zenodo.17508286, CC BY-NC 4.0, 2023-10 to 2024-07)."""
    col = {"rainfall_rate": "rainfall_rate_mmh", "rainfall_amount": "rainfall_mm", "temperature": "temperature_c",
           "relative_humidity": "relative_humidity_pct"}[var]
    d = pd.read_csv(PWS_CSV, parse_dates=["time_utc"])
    d = d[(d.time_utc >= pd.Timestamp(start)) & (d.time_utc <= pd.Timestamp(end))]
    return d.pivot_table(index="time_utc", columns="station", values=col, aggfunc="first")


def wet_bulb(t, rh):
    """Stull (2011) wet-bulb temperature (deg C) from temperature (deg C) and relative humidity (%)."""
    return (t * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(t + rh) - np.arctan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035)


# ---- A1: dataset numbers (paper: abstract, Sec 3, Table 2). --------------------------------------------------------

# Band edges as in the paper (Sec 3 and Table 2) and the record's tools (V60 split at 63 GHz): sub-6 GHz (NYC Mesh
# 5.29-5.83 GHz), K-band (24 GHz), lower V-band (V-low, 58.32-62.64 GHz), upper V-band (V-high, 63.72-69.12 GHz). The
# record has nothing between 6 and 24 GHz or between 24.2 and 58 GHz. The one radio between 62.64 and 64.80 GHz is cml
# 392 (158 m) at 63.72 GHz, the bonded 802.11ad channel 3+4; like the record, the artifact counts it as upper V-band.

EDGES_MHZ = [0, 6_000, 30_000, 63_000, 71_000]
BAND_LABELS = ["sub-6 GHz", "K-band", "lower V-band", "upper V-band"]
PAPER = {"links": 376, "sublinks": 773, "sub-6 GHz": 629, "K-band": 14, "lower V-band": 19, "upper V-band": 111,
         "first month": "2023-10", "last month": "2026-11"}


def band(freq_mhz):
    return pd.cut(freq_mhz, EDGES_MHZ, labels=BAND_LABELS, right=False)


def dataset_numbers():
    m = sublink_meta()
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
    print(f"\ntime axis {pd.Timestamp(t[0])} to {pd.Timestamp(t[-1])} UTC; {dual} dual-frequency paths.")
    return tab.round(2)


# ---- A2: Fig 10e, five upper V-band links in Brooklyn through the snowstorm of 22-24 February 2026. ----------------

# Relative RSS = level - a constant reference per link (dBm, as the paper), traces offset by 10 dB. The paper's panels
# (a)-(d) are NYS Mesonet camera frames (not public); only their times are marked here.
# 
# Links (top to bottom, as the paper):
#   64.8 GHz 2.9 km   data/ series A1 (the paper's series: both directions of the record's cml 391, mixed; README)
#   69.1 GHz 3.6 km   record cml 6,  sublink_1
#   69.1 GHz 3.3 km   record cml 5,  sublink_1
#   68.0 GHz 1.4 km   record cml 375, sublink_1
#   68.0 GHz 1.1 km   record cml 17, sublink_1
# Precipitation: ASOS rate (NYC, LGA, JFK) and the METAR snow hours, from the record.

STORM_LINKS = [  # (source, id, sublink, label, reference dBm)
    ("additional", "A1", None, "64.8 GHz, 2.9 km (additional)", -66.0),
    ("record", "6", "sublink_1", "69.1 GHz, 3.6 km", -61.0),
    ("record", "5", "sublink_1", "69.1 GHz, 3.3 km", -38.0),
    ("record", "375", "sublink_1", "68.0 GHz, 1.4 km", -51.0),
    ("record", "17", "sublink_1", "68.0 GHz, 1.1 km", -57.0),
]
# marker times, window and shading as the paper's figure script (measured from the original panel; the camera frames
# themselves are stamped 06:35, 14:35, 18:00 and 07:45 ET)
STORM_MARKS = {"(a)": "2026-02-22 06:08", "(b)": "2026-02-22 14:33", "(c)": "2026-02-23 17:58", "(d)": "2026-02-24 07:42"}  # ET
STORM_WIN = ("2026-02-21 19:04", "2026-02-24 09:01")                                                                      # ET
STORM_SNOW = ("2026-02-22 07:28", "2026-02-23 15:27")     # the paper's shaded snowfall period (ET)
GAP = pd.Timedelta("15min")
COLORS = ["#1b4f72", "#b03a2e", "#1e8449", "#7d3c98", "#b9770e"]


def storm_additional(series):
    """One of the two Feb 2026 V-band series of data/ (dBm, UTC, the network's 6-min polling)."""
    a = pd.read_csv(DATA / "storm_2026-02_vband.csv", parse_dates=["time_utc"])
    return a[a.series == series].set_index("time_utc").rsl_dbm.rename(series)


def storm_series(links=STORM_LINKS, win=STORM_WIN, snow=STORM_SNOW):
    """Relative RSS of the links (ET, one column each): level minus the link's reference (dBm; when a link has none,
    the median of its level before the snowfall starts)."""
    a, b = et_to_utc(win[0]) - pd.Timedelta("1h"), et_to_utc(win[1]) + pd.Timedelta("1h")
    out = {}
    for ln in links:
        src, i, sub, lab = ln[:4]
        ref = ln[4] if len(ln) > 4 else None
        s = storm_additional(i).loc[a:b] if src == "additional" else level(i, sub, a, b)
        s = to_et(s)
        if ref is None:
            ref = float(s.loc[:pd.Timestamp(snow[0])].median())
        out[lab] = s - ref
    return out


def snowstorm_links(links=None, win=STORM_WIN, snow=STORM_SNOW, marks=STORM_MARKS, name="snowstorm_vband_links"):
    """Links through a snowstorm: relative RSS offset by 10 dB, ASOS rate and METAR snow hours on top.
    Default: the paper's five links, window, snowfall period and camera times (Fig 10e). links: a list of
    (source, id, sublink, label[, reference dBm]), e.g. from links_from_table(); win / snow: (start, end) ET;
    marks: {label: time ET} or {}. Saves figures/<name>.{png,pdf}."""
    paper = links is None
    links = STORM_LINKS if paper else links
    d = storm_series(links, win, snow)
    x0, x1 = pd.Timestamp(win[0]), pd.Timestamp(win[1])
    au, bu = et_to_utc(win[0]), et_to_utc(win[1])
    rate = to_et(asos_rate(au, bu).resample("30min").mean())
    m = metar(au, bu)
    m["kind"] = m.present_weather.map(metar_type)
    snow_h = to_et(m[m.kind == "snow"].groupby(m.time.dt.floor("h")).size()).index

    fig, (axp, ax) = plt.subplots(2, 1, figsize=(8, 5.4), sharex=True, gridspec_kw=dict(height_ratios=[1, 4]))
    for t in snow_h:
        axp.axvspan(t, t + pd.Timedelta("1h"), color="#d4e8fb", lw=0, zorder=0)
    axp.plot(rate.index, rate.values, color="0.3", lw=1.2)
    axp.set_ylabel("ASOS\nmm/h"); axp.grid(alpha=.4)
    axp.set_title(f"{len(links)} links through the snowstorm of {pd.Timestamp(snow[0]):%-d}-{pd.Timestamp(snow[1]):%-d %b %Y} (blue: METAR snow hours)", loc="left",
                  fontsize=10)
    ax.axvspan(pd.Timestamp(snow[0]), pd.Timestamp(snow[1]), color="#eaf3fd", lw=0, zorder=0)
    rows = []
    for i, (lab, s) in enumerate(d.items()):
        y = s.loc[x0 - pd.Timedelta("1h"): x1 + pd.Timedelta("1h")] - 10 * i
        ax.axhline(-10 * i, color="0.6", lw=0.6, ls=(0, (3, 2)))
        br = np.r_[0, np.cumsum(np.diff(y.index.values) > GAP.to_timedelta64())]
        for k in np.unique(br):
            seg = y[br == k]
            ax.plot(seg.index, seg.values, color=COLORS[i % len(COLORS)], lw=0.9)
        ax.text(x0 + pd.Timedelta("1h"), -10 * i + 0.8, lab, ha="left", va="bottom", fontsize=8,
                color=COLORS[i % len(COLORS)], path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
        pre = s.loc[x0:pd.Timestamp(snow[0])]
        dur = s.loc[pd.Timestamp(snow[0]):pd.Timestamp(snow[1])]
        base = pre.median()
        row = dict(link=lab, baseline=base, min_during=dur.min() - base, valid_during=dur.count())
        for mk, tm in marks.items():
            row[f"at {mk}"] = s.loc[pd.Timestamp(tm) - pd.Timedelta("1h"):pd.Timestamp(tm) + pd.Timedelta("1h")].median() - base
        rows.append(row)
    for lab, t in marks.items():
        t = pd.Timestamp(t)
        for axx in (axp, ax):
            axx.axvline(t, color="#d62728", lw=1, ls=(0, (3, 1.5)))
        ax.annotate(lab, (t, 1), xycoords=("data", "axes fraction"), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8, color="#d62728", fontweight="bold")
    ax.set_xlim(x0, x1); ax.set_ylim(-10 * (len(links) - 1) - 20.7, 2.9)
    ax.set_ylabel("Relative RSS (dB), offset 10 dB"); ax.set_xlabel("Time (ET)")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d\n%H:%M"))
    ax.grid(axis="x", alpha=.4)
    t = pd.DataFrame(rows).set_index("link").round(1)
    if paper:
        # the paper's statements (Sec 5.1): fades of roughly 10-20 dB during the snowfall; at (c) the top links are
        # still attenuated; at (d) all five are near baseline. (c) and (d) are read off the figure: reported only
        check("A2", "links fading >= 10 dB below their pre-storm median", int((t.min_during <= -10).sum()), (">=", 3))
        check("A2", "deepest fade during the snowfall", float(t.min_during.min()), unit="dB")
        check("A2", "at (c), +-1 h: links >= 2 dB down (paper: top three notable)", int((t["at (c)"] <= -2).sum()))
        check("A2", "at (d), +-1 h: links within 2 dB of baseline (paper: all five)", int((t["at (d)"] > -2).sum()))
    FIG.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    return t


# ---- A3: Fig 11, multi-band response. (a) cold, dry snow 15-17 Jan 2024; (b) near-0 C wet / mixed 12-14 Feb 2024. ----

# As the paper's figure script (identified by curve matching against the paper's panels):
#   links    10-min median of the 1-min level, minus its 90th percentile in the window; dark trace at the band offset
#            (0 / -20 / -40 / -60 dB), light trace 5 dB lower. Six traces from the record, four from OpenMesh v1
#            (the ESSD record, 10.5281/zenodo.15287692; byte-identical to the file the paper used): those radios have no
#            data in OpenMesh 2 for these dates.
#   weather  ASOS (mean of the 5 stations) and PWS (mean of the stations, data/pws_fig11_2024.csv) rain rate, 10-min mean;
#            T and T_w (Stull 2011) = mean of the network means. The paper also averages in NYS Mesonet (not public), and
#            draws Mesonet precipitation and snow depth; here snow depth is the GHCN daily value of the NWS stations.
#   shading  the paper's precipitation-type spans and event markers (set by hand from the METAR reports).
# Links (v2 = OpenMesh 2 cml / sublink, the same in 2.0.0 and 2.1.0; the paper's script used the numbering before the
# 2026-11-09 renumbering):
#   upper V  v1 22/1 65.9 GHz 1.9 km (both)       v2 19/2 67.0 GHz 2.8 km
#   lower V  v1 16/1 62.6 GHz 770 m (Jan)          v2 32/2 60.5 GHz 1.1 km (Jan)
#            v1 5/1 60.5 GHz 230 m (Feb)           v1 7/1 58.3 GHz 230 m (Feb)
#   K        v2 35/2 24.2 GHz 1.4 km               v2 36/2 24.2 GHz 1.5 km
#   sub-6    v2 173/2 5.6 GHz 1.9 km               v2 354/2 5.3 GHz 3.0 km

_MULTIBAND_LINKS = {("V-high", 1): ("v1", "22", "sublink_1", "65.9 GHz, 1.9 km"),
              ("V-high", 0): ("v2", "19", "sublink_2", "67.0 GHz, 2.8 km"),
              ("K", 1): ("v2", "35", "sublink_2", "24.2 GHz, 1.4 km"), ("K", 0): ("v2", "36", "sublink_2", "24.2 GHz, 1.5 km"),
              ("sub6", 1): ("v2", "173", "sublink_2", "5.6 GHz, 1.9 km"),
              ("sub6", 0): ("v2", "354", "sublink_2", "5.3 GHz, 3.0 km")}
# paper_spans: the shading, by the paper's own rule (Sec 3): 10-min steps, latest KLGA and KJFK METAR report
# within 70 min, snow > mixed > rain > dry, times in ET. The submitted paper's shading was copied by hand from an
# older figure and runs about 1 h late; these are the spans the rule gives.
MULTIBAND_EVENTS = {
    "jan": dict(title="(a) cold, dry snow, 15-17 Jan 2024", win=("2024-01-15 15:00", "2024-01-17 02:00"),
                paper_spans=[("2024-01-15 20:00", "2024-01-16 08:50", "snow"), ("2024-01-16 08:50", "2024-01-16 15:30", "mixed"),
                             ("2024-01-16 15:30", "2024-01-16 17:20", "snow")],
                markers=[("2024-01-15 20:13", "Precip. onset"), ("2024-01-16 08:44", "RSS drop"),
                         ("2024-01-16 18:10", "Precip. ends")],
                links={**_MULTIBAND_LINKS, ("V-low", 1): ("v1", "16", "sublink_1", "62.6 GHz, 770 m"),
                       ("V-low", 0): ("v2", "32", "sublink_2", "60.5 GHz, 1.1 km")},
                p_lim=(0, 2.35), t_lim=(-8.6, 1.0)),
    "feb": dict(title="(b) near-0 °C wet / mixed, 12-14 Feb 2024", win=("2024-02-12 20:00", "2024-02-14 01:00"),
                paper_spans=[("2024-02-12 23:50", "2024-02-13 01:30", "mixed"), ("2024-02-13 01:30", "2024-02-13 02:00", "rain"),
                             ("2024-02-13 02:00", "2024-02-13 02:30", "mixed"), ("2024-02-13 02:30", "2024-02-13 13:00", "snow")],
                markers=[("2024-02-13 01:29", "RSS drop, precip. onset"), ("2024-02-13 13:59", "Precip. ends")],
                links={**_MULTIBAND_LINKS, ("V-low", 1): ("v1", "5", "sublink_1", "60.5 GHz, 230 m"),
                       ("V-low", 0): ("v1", "7", "sublink_1", "58.3 GHz, 230 m")},
                p_lim=(0, 4.5), t_lim=(-0.7, 6.1)),
}
MISSING = [
    "NYS Mesonet precipitation, temperature and snow depth: not public; T and T_w average ASOS and PWS only, snow depth is "
    "the GHCN daily value of the NWS stations (one value per day)",
    "PWS: the public PWS record (37 stations, data/pws_fig11_2024.csv); the paper's PWS set is larger (quality-checked "
    "merge of all feeds)",
]
_V1 = {}


def v1_level(cml, sub, start, end):
    """1-min level (dBm, UTC) of one sublink of OpenMesh v1 (the ESSD record, fetched by DOI)."""
    import xarray as xr
    if "ds" not in _V1:
        _V1["ds"] = xr.open_dataset(fetch("openmesh_v1") / "dataset" / "links" / "ds_openmesh.nc")
    s = _V1["ds"].rsl.sel(cml_id=str(cml), sublink_id=sub, time=slice(pd.Timestamp(start), pd.Timestamp(end))).to_series()
    return s.dropna()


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


def multiband_data(ev, E=None):
    """The series of one Fig 11 panel (ET). E: an entry like MULTIBAND_EVENTS[ev] (window, links, spans, markers)."""
    E = E or MULTIBAND_EVENTS[ev]
    a, b = (et_to_utc(t) for t in E["win"])
    L = {}
    for key, (src, cml, sub, lab) in E["links"].items():
        s = v1_level(cml, sub, a, b) if src == "v1" else level(cml, sub, a, b)
        s = s[~s.index.duplicated()].resample("10min").median().dropna()
        L[key] = to_et(s)
    ids = ("EWR", "JFK", "LGA", "NYC", "TEB")
    P = to_et(asos_rate(a, b, ids).resample("10min").mean())
    T = asos_frame(a, b, ids, "temperature")
    RH = asos_frame(a, b, ids, "relative_humidity").clip(0, 100)
    Tw = pd.DataFrame(wet_bulb(T.values, RH.values), index=T.index, columns=T.columns)
    pr = pws(a, b, "rainfall_rate")
    pt, ph = pws(a, b, "temperature"), pws(a, b, "relative_humidity").clip(0, 100)
    ptw = pd.DataFrame(wet_bulb(pt.values, ph.reindex_like(pt).values), index=pt.index, columns=pt.columns)
    m10 = lambda x: x.resample("10min").mean().mean(axis=1)
    PP = to_et(m10(pr))                                                   # PWS: mean of the stations, as the paper
    Tn = pd.concat([m10(T), m10(pt)], axis=1).mean(axis=1)                # mean of the network means (ASOS, PWS)
    Twn = pd.concat([m10(Tw), m10(ptw)], axis=1).mean(axis=1)
    g = ghcn(a, b)
    g = g[g.network == "NWS first-order"].groupby("day_end_utc").snow_depth_mm.mean() / 10.0     # cm
    g.index = to_et(pd.Series(0, index=g.index)).index
    return dict(L=L, P=P, PP=PP, T=to_et(Tn), Tw=to_et(Twn), SD=g, spans=metar_spans(a, b),
                n_pws=int(pr.notna().any().sum()))


def multiband_draw(ev, fig, x0f, w, left=True, E=None):
    E = E or MULTIBAND_EVENTS[ev]
    d = multiband_data(ev, E)
    t0, t1 = (pd.Timestamp(t) for t in E["win"])
    bottom, top = 0.10, 0.84
    hr = np.array([0.72, 0.92, 2.6]); hs = 0.025
    hh = hr / hr.sum() * (top - bottom - 2 * hs)
    ys = [top - hh[0], top - hh[0] - hs - hh[1], bottom]
    axP = fig.add_axes([x0f, ys[0], w, hh[0]])
    axT = fig.add_axes([x0f, ys[1], w, hh[1]], sharex=axP)
    axR = fig.add_axes([x0f, ys[2], w, hh[2]], sharex=axP)
    axS = axT.twinx(); axS.grid(False)
    axT.set_zorder(axS.get_zorder() + 1); axT.patch.set_visible(False)
    spans = [(pd.Timestamp(a), pd.Timestamp(b), k) for a, b, k in E["paper_spans"]] if E.get("paper_spans") else d["spans"]
    for ax in (axP, axS, axR):
        for a, b, k in spans:
            ax.axvspan(a, b, color=SHADE[k], lw=0, zorder=0)
    for t, lab in E.get("markers", []):
        for ax in (axP, axT, axR):
            ax.axvline(pd.Timestamp(t), color="k", lw=0.7, ls=(0, (3, 2)), zorder=4)
        axP.annotate(lab, (pd.Timestamp(t), 1), xycoords=("data", "axes fraction"), xytext=(0, 2),
                     textcoords="offset points", ha="center", va="bottom", fontsize=7, fontweight="bold")
    axP.plot(d["P"].index, d["P"].values, color="#555555", lw=0.9)
    axP.plot(d["PP"].index, d["PP"].values, color="#9467bd", lw=0.9)
    pl = E.get("p_lim") or (0, max(1.0, float(pd.concat([d["P"], d["PP"]]).loc[t0:t1].max()) * 1.15))
    axP.set_ylim(*pl)
    axT.axhline(0, color="0.45", lw=0.5, ls=":")
    axT.plot(d["T"].index, d["T"].values, color="k", lw=0.9)
    axT.plot(d["Tw"].index, d["Tw"].values, color="k", lw=0.9, ls=(0, (3, 1.5)))
    if E.get("t_lim"):
        axT.set_ylim(*E["t_lim"])
    axS.step(d["SD"].index, d["SD"].values, where="pre", color=SNOW, lw=1.1)
    axS.set_ylim(0, max(3.0, float(d["SD"].max() if len(d["SD"]) else 0) * 1.3))
    axS.spines["right"].set_visible(True)
    axS.set_ylabel("Depth (cm)", color=SNOW)
    traces = {}
    for b in MB_BANDS:
        for i in (1, 0):
            key = (b, i)
            off = OFFSET[b] - (0 if i == 1 else 5)
            c = shade(b, i)
            if key not in E["links"] or key not in d["L"]:
                continue
            src, cml, sub, lab = E["links"][key]
            s = d["L"][key].loc[t0:t1]
            if s.empty:
                continue
            r = s - s.quantile(0.90)
            traces[key] = r
            axR.axhline(off, color=c, lw=0.5, ls=(0, (2, 2)), alpha=0.7)
            br = r.index.to_series().diff() > pd.Timedelta("15min")          # dashed bridge over gaps
            rr = pd.concat([r, pd.Series(np.nan, index=r.index[br.values] - pd.Timedelta("1min"))]).sort_index()
            axR.plot(rr.index, (rr + off).values, color=c, lw=0.9)
            axR.text(0.99, off + (0.7 if i == 1 else -0.7), lab + (" (OpenMesh v1)" if src == "v1" else ""),
                     transform=axR.get_yaxis_transform(), ha="right", va="bottom" if i == 1 else "top",
                     fontsize=6.5, color=c)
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
    axP.set_title(E["title"], loc="left", pad=14)
    if left:
        axP.set_ylabel("Precip.\n(mm/h)"); axT.set_ylabel("$T$, $T_w$ (°C)"); axR.set_ylabel("Relative RSS (dB)")
    axR.set_xlabel("Time (ET)")
    # numbers: minimum relative RSS per trace, ASOS peak, temperature range (no paper values: informational)
    for (b, i), r in traces.items():
        src, cml, sub, _ = E["links"][(b, i)]
        check("A3", f"{ev}: min relative RSS {b} {src} {cml}/{sub[-1]}", round(float(r.min()), 1), unit="dB")
    # the paper (abstract, Sec 5.2): V-band fades of 10 to over 20 dB in wet / mixed snow, minimal in cold dry snow.
    # Checked per precipitation type with the METAR-derived spans (d["spans"], ET). The shading (paper_spans) starts
    # the Jan mixed phase at 08:50 ET; the first single METAR report of mixed precipitation (JFK) is 13:10 UTC = 08:10 ET.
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
    check("A3", f"{ev}: PWS total in the window (mean of {d['n_pws']} stations)", round(tot(d["PP"], 1 / 6), 1), unit="mm")
    check("A3", f"{ev}: T range (mean of ASOS and PWS)", f"{d['T'].loc[t0:t1].min():.1f} to {d['T'].loc[t0:t1].max():.1f}", unit="°C")
    return d


def dry_vs_wet_snow(events=None, name="dry_vs_wet_snow_four_bands"):
    """Fig 11 (default: the paper's two events and links). events: {key: dict like MULTIBAND_EVENTS[...]} to draw other events or
    links (missing keys are taken from the paper's entry). Saves figures/<name>.{png,pdf}."""
    FIG.mkdir(exist_ok=True)
    ev_defs = events or MULTIBAND_EVENTS
    fig = plt.figure(figsize=(7 * len(ev_defs), 6.2))
    D = {}
    n = len(ev_defs)
    for j, (ev, E) in enumerate(ev_defs.items()):
        D[ev] = multiband_draw(ev, fig, 0.06 + j * 0.94 / n, 0.94 / n - 0.09, left=(j == 0), E=E)
    h = ([Line2D([], [], color="#555555", label="ASOS"), Line2D([], [], color="#9467bd", label="PWS"),
          Line2D([], [], color="k", label="$T$"), Line2D([], [], color="k", ls=(0, (3, 1.5)), label="$T_w$"),
          Line2D([], [], color=SNOW, label="Snow depth (GHCN)")]
         + [Patch(facecolor=SHADE[k], label=k.capitalize()) for k in ("snow", "mixed", "rain")])
    fig.legend(handles=h, loc="upper center", ncol=8, bbox_to_anchor=(0.5, 1.0), fontsize=8)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    if events is None:
        print("\nThe paper's Fig 11 also draws (not public):")
        for m in MISSING:
            print("  -", m)
    return fig


# ---- A4: Fig 12, the dual-band path cml 173 (CCNY <-> Sugar Hill, 1855.8 m), and more dual-band events. ------------

# 5.6 GHz: the record (cml 173, 5.56 GHz). ~66 GHz: the paper's 15-min series of cml 173 sublink_3 (data/; see VBAND).
# Relative RSS = 15-min mean level - constant reference (dBm), as in the paper. Precipitation: mean of the ASOS 1-min
# rates at NYC (Central Park), LGA and JFK, 30-min mean. The paper's Fig 12 also draws NYS Mesonet and PWS rates;
# neither is in the record, so they are left out here.
# 
# Beyond the paper: events() scans every ASOS precipitation event of the period both radios cover (Oct 2023 to Apr 2026)
# and measures each radio's drop against its own 6-h pre-event baseline; two_frequencies_gallery() draws the strongest rain and
# snow / mixed events in the layout of Fig 12.

COLS = dict(c="#5dabe2", v="#9e3637", asos="#6e6e6e")      # as the paper: 5.6 GHz, ~66 GHz, ASOS
DB_CML = "173"
# 5.6 GHz direction per event: the record's sublink whose values equal the internal main_1to0 (rain) / main_0to1
# (snow) series used for the paper (checked value by value: 100 % equal). sublink_1 = A (CCNY -> Sugar Hill), the
# direction of the ~66 GHz series; so the snow panel shows one direction, the rain panel the two opposite directions.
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
    return s if (str(cml), sub) == VBAND else s.resample("15min").mean()   # the additional series is already 15-min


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


def two_frequencies():
    """Fig 12 (b) rain and (c) snow, with the paper's minima checked. Saves figures/one_path_two_frequencies.{png,pdf}."""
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
        fig.savefig(FIG / f"one_path_two_frequencies.{ext}", dpi=200, bbox_inches="tight")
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


def two_frequencies_events(wet=0.2, merge="3h", min_total=4.0, min_cover=0.6, pre="6h", post="3h"):
    """Every ASOS precipitation event of the period both radios cover, with each radio's drop.

    An event: 30-min ASOS mean rate (NYC, LGA, JFK) >= `wet` mm/h, wet spells less than `merge` apart joined,
    total >= `min_total` mm. Kept when both radios report in >= `min_cover` of its hours and in the `pre` window.
    Drop = min over [onset, end + post] of the 15-min level minus the median of the `pre` hours before onset.
    5.6 GHz is sublink_2 (received at CCNY), as in the paper's rain panel; the ~66 GHz series is the other direction
    (received at Sugar Hill).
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
    df.drop(columns=["start_utc", "end_utc"]).to_csv(FIG / "one_path_two_frequencies_events.csv", index=False)
    print(f"{len(df)} events with both radios ({BOTH[0]} to {BOTH[1][:10]}): "
          + ", ".join(f"{k} {n}" for k, n in df.phase.value_counts().items()) + "; figures/one_path_two_frequencies_events.csv")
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


def two_frequencies_gallery(df, n_rain=4, n_snow=4, pad="6h"):
    """Small multiples of the picked events, relative to each radio's 6-h pre-event baseline.
    Saves figures/one_path_two_frequencies_gallery.{png,pdf}."""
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
        fig.savefig(FIG / f"one_path_two_frequencies_gallery.{ext}", dpi=170, bbox_inches="tight")
    cols = ["start_et", "phase", "hours", "asos_total_mm", "asos_peak_mmh", "drop_66ghz_db", "drop_5p6ghz_db",
            "ratio_66_over_5p6", "samples_per_h_66ghz", "paper_fig12"]
    return fig, sel[cols]


# ---- A6: Fig 14 (b, c), post-event attenuation, by the paper's method -----------------------------------------------
# A port of the paper's antenna study (classifier code), on public data only:
#   grid     10 min, 2023-11-01 to 2026-03-06 (the paper's study period)
#   classes  METAR / SPECI present weather at LGA and JFK (NYC from July 2024), the most recent report of each station
#            at the end of each step if no older than 70 min, the most severe class (snow > mixed > rain > dry)
#   events   wet steps less than 3 h apart joined, at least 1 h; rain when >= 80 % of the steps are rain; snow when
#            >= 60 % are snow or mixed: cold snow if the event-mean wet-bulb (ASOS NYC / LGA / JFK median, Stull 2011)
#            is <= -2 C, else warm (near-0 C) snow
#   level    per sublink and step: mean of rsl_avg (rsl where rsl_avg is missing)
#   baseline median of the dry steps in the 6 h before the event (the paper's Fig 14 run; wet = class steps +- 1 h)
#   A        baseline - level; a link-event is kept with >= 60 % data during the event and in the first 6 h after
#   (b)      sublink cml 381 sublink_1 (66.96 GHz, 1.82 km; the paper's key 16.1, OpenMesh 2.0.0 cml 18 at 1.30 km, which
#            is the access point's own series, see FILL): the paper's three events, aligned at
#            the paper's event end (the METAR end shifted by the NYS Mesonet end: 0.58, 0.58 and 3.5 h, fixed here)
#   (c)      K and V sublinks that saw at least one rain and one snow event (90th percentile of A during the event >=
#            max(2 dB, 3 x the baseline spread)); share of their link-events with A >= that threshold, 1-h mean, 95 %
#            band by bootstrap over storms (1000); dry weather = 600 pseudo-events in dry spells (seed 0)

STUDY = ("2023-11-01", "2026-03-06")
STEP = pd.Timedelta("10min")
_SKIP = ("BL", "DR", "VC")
SEVERITY = {"dry": 0, "rain": 1, "mixed": 2, "snow": 3}
TO_SEVERITY = {"dry": "dry", "rain": "rain", "snowmix": "mixed", "other": "mixed", "snow": "snow"}
POST_EVENT_PRE = "6h"
POST_EVENT_LINK = ("381", "sublink_1", "66.96 GHz, 1.82 km")
POST_EVENT_EVENTS = {"rain": ("2024-06-30 20:00", 0.5833), "warm snow": ("2024-02-13 04:50", 0.5833),
               "cold snow": ("2024-01-16 01:00", 3.5)}          # start (UTC) and the paper's end shift (h)
POST_EVENT_PAPER = {"Rain": {0: 12.6, 2: 6.5, 6: 5.3, 12: 3.8}, "Snow": {0: 39.3, 2: 32.0, 6: 13.1, 12: 10.2},
              "Dry weather": {0: 1.6, 2: 2.4, 6: 2.9, 12: 2.6}}
ACC_COL = {"rain": "k", "Rain": "k", "warm snow": "#7b3fa0", "cold snow": "#1aa7c6", "Snow": "#CC79A7",
           "Dry weather": "0.6", "Wet snow": "#7b3fa0", "Dry snow": "#1aa7c6"}
_cache = {}


def paper_phase(wx):
    """METAR present weather -> rain / snow / snowmix / other / dry (the paper's Appendix C.1)."""
    import re
    if not isinstance(wx, str) or wx.strip() in ("", "M"):
        return "dry"
    tok = [t.lstrip("+-") for t in wx.split()]
    tok = [t for t in tok if not t.startswith(_SKIP)]
    sn = any("SN" in t or "SG" in t for t in tok)
    fz = any(t.startswith("FZ") and ("RA" in t or "DZ" in t) for t in tok)
    ice = any(re.search("PL|GS|GR|IC|UP", t) for t in tok)
    liq = any(("RA" in t or "DZ" in t) and not t.startswith("FZ") for t in tok)
    if sn and (liq or fz or ice):
        return "snowmix"
    if sn:
        return "snow"
    if fz or ice:
        return "other"
    return "rain" if liq else "dry"


def _grid():
    return pd.date_range(STUDY[0], STUDY[1], freq=STEP, inclusive="left")


def city_phase():
    """The paper's city class on the 10-min grid (Series: dry / rain / mixed / snow)."""
    if "phase" in _cache:
        return _cache["phase"]
    g = _grid()
    m = metar(None, None, ("LGA", "JFK", "NYC"))
    m["cls"] = m.present_weather.map(paper_phase)
    ends = pd.DataFrame({"t": g + STEP})
    sev = {}
    for s, r in m.groupby("station"):
        r = r[["time", "cls"]].rename(columns={"time": "t_rep"}).sort_values("t_rep")
        x = pd.merge_asof(ends, r, left_on="t", right_on="t_rep", direction="backward")
        ok = (x.t - x.t_rep) <= pd.Timedelta("70min")
        sev[s] = x.cls.where(ok).map(TO_SEVERITY).map(SEVERITY).values
    sev = pd.DataFrame(sev, index=g)
    sev.loc[sev.index < pd.Timestamp("2024-07-01"), "NYC"] = np.nan
    inv = {v: k for k, v in SEVERITY.items()}
    _cache["phase"] = sev.max(axis=1).map(inv)
    return _cache["phase"]


def wet_mask(pad="1h"):
    ph = city_phase()
    w = ph.isin(["rain", "snow", "mixed"])
    n = int(pd.Timedelta(pad) / STEP)
    return w.rolling(2 * n + 1, center=True, min_periods=1).max().astype(bool)


def asos_grid():
    """T and wet-bulb per ASOS station (NYC, LGA, JFK) on the grid: 10-min means, RH from the dew point (Magnus)."""
    if "asos" in _cache:
        return _cache["asos"]
    g = _grid()
    out = {}
    for v in ("temperature", "dew_point"):
        f = asos_frame(g[0], g[-1] + STEP, ("NYC", "LGA", "JFK"), v)
        out[v] = f.resample(STEP).mean().reindex(g)
    T, Td = out["temperature"], out["dew_point"]
    rh = 100 * np.exp(17.625 * Td / (243.04 + Td) - 17.625 * T / (243.04 + T))
    Twb = pd.DataFrame(wet_bulb(T.values, np.clip(rh.values, 5, 100)), index=g, columns=T.columns)
    _cache["asos"] = (T, Twb)
    return _cache["asos"]


def kv_levels(min_ghz=20.0):
    """Level (dBm) of every K / V sublink on the grid (DataFrame, columns 'cml/sublink'), and their metadata."""
    if "kv" in _cache:
        return _cache["kv"]
    g = _grid()
    m = sublink_meta(with_additional=False)
    m = m[m.frequency >= min_ghz * 1e3].copy()
    m["key"] = m.cml_id.astype(str) + "/" + m.sublink_id
    ds = om.open_links()
    cols = {}
    for cml, q in m.groupby("cml_id"):
        x = fill(ds[["rsl", "rsl_avg"]].sel(cml_id=[str(cml)], time=slice(g[0], g[-1] + STEP)).load()).isel(cml_id=0)
        for sub in q.sublink_id:
            v = x.rsl_avg.sel(sublink_id=sub).fillna(x.rsl.sel(sublink_id=sub)).to_series()
            cols[f"{cml}/{sub}"] = v.resample(STEP).mean().reindex(g)
    m["band"] = np.select([m.frequency >= 63_000, m.frequency >= 50_000], ["V-high", "V-low"], "K")
    _cache["kv"] = (pd.DataFrame(cols, index=g), m.set_index("key"))
    return _cache["kv"]


def paper_events(max_gap="3h", min_hours=1.0):
    """The paper's event catalogue (start, end, hours, kind, Twb_mean, clean_h) from the city class."""
    if "ev14" in _cache:
        return _cache["ev14"]
    ph = city_phase()
    wetc = ("rain", "snow", "mixed")
    t = ph.index[ph.isin(wetc).values]
    brk = np.r_[True, np.diff(t) > pd.Timedelta(max_gap)]
    eid = np.cumsum(brk) - 1
    rows = []
    for e in np.unique(eid):
        te = t[eid == e]
        c = ph.loc[te].value_counts(normalize=True)
        rows.append(dict(start=te[0], end=te[-1] + STEP, **{f"f_{k}": c.get(k, 0.0) for k in wetc}))
    ev = pd.DataFrame(rows)
    ev["hours"] = (ev.end - ev.start) / pd.Timedelta("1h")
    ev = ev[ev.hours >= min_hours].reset_index(drop=True)
    T, Twb = asos_grid()
    Tm, Tw = T.median(axis=1), Twb.median(axis=1)
    ev["T_mean"] = [Tm.loc[r.start:r.end - STEP].mean() for r in ev.itertuples()]
    ev["Twb_mean"] = [Tw.loc[r.start:r.end - STEP].mean() for r in ev.itertuples()]
    nxt = ev.start.shift(-1)
    ev["clean_h"] = np.where(nxt.notna(), (nxt - ev.end) / pd.Timedelta("1h"), np.inf)
    snow = (ev.f_snow + ev.f_mixed) >= 0.6
    ev["kind"] = np.select([ev.f_rain >= 0.8, snow & (ev.Twb_mean <= -2.0), snow], ["rain", "cold snow", "warm snow"],
                           "mixed")
    ev.index.name = "event"
    _cache["ev14"] = ev
    return ev


def placebo_events(ev, n=600, seed=0, pre=POST_EVENT_PRE, post_max_h=48):
    """Pseudo-events in dry weather (the paper's placebo): random durations from the events, no precipitation from `pre`
    before to post_max_h after."""
    rng = np.random.default_rng(seed)
    idx = _grid()
    wet = wet_mask().values.astype(int)
    cw = np.r_[0, np.cumsum(wet)]
    n_pre, n_post = int(pd.Timedelta(pre) / STEP), int(post_max_h * pd.Timedelta("1h") / STEP)
    rows, tries = [], 0
    while len(rows) < n and tries < 200 * n:
        tries += 1
        d = int(rng.choice(ev.hours.values) * pd.Timedelta("1h") / STEP)
        i0 = int(rng.integers(n_pre, len(idx) - d - n_post))
        if cw[i0 + d + n_post] - cw[i0 - n_pre] == 0:
            rows.append(dict(start=idx[i0], end=idx[i0 + d], hours=d * STEP / pd.Timedelta("1h")))
    pe = pd.DataFrame(rows).sort_values("start").reset_index(drop=True)
    pe["kind"], pe["clean_h"], pe["Twb_mean"] = "placebo", float(post_max_h), np.nan
    pe.index = pe.index + 100000
    pe.index.name = "event"
    return pe


def paper_link_events(keys, ev, pre=POST_EVENT_PRE, lead_h=12, lag_h=36, post_max_h=48, min_cover=0.6, min_pre_valid=0.3):
    """Link x event table and traces (A from the event end), as the paper's antenna study."""
    lv, meta = kv_levels()
    level = lv[keys].values.T
    idx = _grid()
    wet = wet_mask().values
    step_h = STEP / pd.Timedelta("1h")
    n_pre = int(pd.Timedelta(pre) / STEP)
    lead, lag = int(lead_h / step_h), int(lag_h / step_h)
    rows, traces = [], []
    for ei, e in ev.iterrows():
        i0, i1 = idx.searchsorted(e.start), idx.searchsorted(e.end)
        if i0 - n_pre < 0:
            continue
        post_h = min(post_max_h, e.clean_h)
        i2 = min(len(idx), i1 + int(post_h / step_h))
        pre_l = level[:, i0 - n_pre:i0]
        drypre = ~wet[i0 - n_pre:i0]
        for j, k in enumerate(keys):
            x = pre_l[j][drypre]
            if np.isfinite(x).mean() * drypre.mean() < min_pre_valid or np.isfinite(x).sum() < 6:
                continue
            base = np.nanmedian(x)
            a_d = base - level[j, i0:i1]
            a_p = base - level[j, i1:i2]
            n6 = min(len(a_p), int(6 / step_h))
            if np.isfinite(a_d).mean() < min_cover or n6 == 0 or np.isfinite(a_p[:n6]).mean() < min_cover:
                continue
            rows.append(dict(event=ei, key=k, kind=e.kind, pre_sd=np.nanstd(base - x),
                             A_dur_p90=np.nanpercentile(a_d[np.isfinite(a_d)], 90), start=e.start, hours=e.hours,
                             Twb_mean=e.Twb_mean, band=meta.loc[k, "band"]))
            tr = np.full(lead + lag, np.nan, np.float32)
            lo, hi = max(0, i1 - lead), min(len(idx), i1 + lag, i2)
            tr[lo - (i1 - lead): hi - (i1 - lead)] = base - level[j, lo:hi]
            traces.append(tr)
    hours = (np.arange(lead + lag) - lead) * step_h
    return pd.DataFrame(rows), pd.DataFrame(np.vstack(traces) if traces else np.empty((0, lead + lag)), columns=hours)


def persistence(L, tr, classes, smooth_h=1.0, n_boot=1000, seed=0, affected_db=2.0, noise_k=3.0, seen_only=True):
    """Share of link-events with A(t) >= max(affected_db, noise_k x baseline spread), per class (the paper's)."""
    hours = tr.columns.values.astype(float)
    w = max(1, int(round(smooth_h / np.diff(hours[:2])[0])))
    sm = lambda a: pd.DataFrame(a.T).rolling(w, center=True, min_periods=1).mean().values.T
    rng = np.random.default_rng(seed)
    out = {}
    for lab, kinds in classes.items():
        m = L.kind.isin(kinds).to_numpy(copy=True)
        if seen_only:
            seen = L.A_dur_p90.to_numpy() >= np.maximum(affected_db, noise_k * L.pre_sd.fillna(0).to_numpy())
            m = m & (seen | L.kind.str.startswith("placebo").to_numpy())
        Z = tr.values[m]
        thr = np.maximum(affected_db, noise_k * L.pre_sd.fillna(0).values[m])[:, None]
        att = np.where(np.isfinite(Z), (Z >= thr).astype(float), np.nan)
        ue, inv = np.unique(L.event.values[m], return_inverse=True)
        N = np.zeros((len(ue), len(hours))); D = np.zeros_like(N)
        np.add.at(N, inv, np.nan_to_num(att)); np.add.at(D, inv, np.isfinite(att).astype(float))
        share = sm((N.sum(0) / np.where(D.sum(0) > 0, D.sum(0), np.nan))[None])[0]
        b = rng.integers(0, len(ue), (n_boot, len(ue)))
        Nb, Db = N[b].sum(1), D[b].sum(1)
        draws = sm(Nb / np.where(Db > 0, Db, np.nan))
        out[lab] = dict(mean=share, lo=np.nanpercentile(draws, 2.5, axis=0), hi=np.nanpercentile(draws, 97.5, axis=0),
                        events=len(ue), link_events=int(m.sum()), links=len(set(L.key.values[m])))
    return hours, out


def post_event_study():
    """Everything Fig 14 b / c and A6+ need: events, placebo, link-events of all K/V sublinks, the common sublinks."""
    if "post_event_study" in _cache:
        return _cache["post_event_study"]
    ev = paper_events()
    lv, meta = kv_levels()
    keys = list(lv.columns[lv.notna().sum() >= 1000])
    allev = pd.concat([ev, placebo_events(ev)])
    L, tr = paper_link_events(keys, allev)
    seen = L.A_dur_p90 >= np.maximum(2.0, 3.0 * L.pre_sd.fillna(0))
    det = L[seen]
    nr = det[det.kind.eq("rain")].groupby("key").size()
    nsn = det[det.kind.isin(["warm snow", "cold snow"])].groupby("key").size()
    common = sorted(set(nr.index) & set(nsn.index))
    _cache["post_event_study"] = (ev, L, tr, common, keys)
    return _cache["post_event_study"]


def _post_event_link(ax, link=POST_EVENT_LINK, events=POST_EVENT_EVENTS):
    ev, L, tr, common, keys = post_event_study()
    key = f"{link[0]}/{link[1]}"
    hours = tr.columns.values.astype(float)
    names = {"rain": "Rain", "warm snow": "Near-0 °C snow", "cold snow": "Cold snow"}
    curves = {}
    for kind, (start, shift) in events.items():
        sel = L[(L.key == key) & (L.kind == kind) & (L.start == pd.Timestamp(start))]
        if not len(sel):
            print(f"(b) no link-event for {key} {kind} {start}")
            continue
        a = tr.loc[sel.index[0]].values
        x = hours + shift
        y = pd.Series(a).rolling(3, center=True, min_periods=1).median().values
        ax.plot(x, y, color=ACC_COL[kind], lw=1.8, label=f"{names[kind]}, {pd.Timestamp(start):%-d %b %Y}")
        curves[kind] = (x, a)
    ax.axvspan(-12, 0, color="0.93", lw=0, zorder=0)
    ax.axvline(0, color="k", lw=0.6); ax.axhline(0, color="k", lw=0.4)
    ax.set_xlim(-12, 12); ax.set_xticks([-12, -6, 0, 6, 12]); ax.set_ylim(-2.5, 26)
    ax.set_xlabel("Hours since event end"); ax.set_ylabel("Attenuation (dB)")
    ax.set_title(f"(b) cml {link[0]} {link[1]}: {link[2]}", loc="left", fontsize=9.5)
    ax.legend(fontsize=7.5, loc="upper right"); ax.grid(alpha=.3)
    return curves


def _post_event_share(ax, keys=None, classes=None):
    ev, L, tr, common, allkeys = post_event_study()
    keys = common if keys is None else keys
    classes = classes or {"Rain": ["rain"], "Snow": ["warm snow", "cold snow"], "Dry weather": ["placebo"]}
    m = L.key.isin(keys).values
    h, P = persistence(L[m].reset_index(drop=True), tr[m].reset_index(drop=True), classes)
    sel = (h >= -6) & (h <= 12)
    for lab, d in P.items():
        ax.fill_between(h[sel], 100 * d["lo"][sel], 100 * d["hi"][sel], color=ACC_COL[lab], alpha=.18, lw=0)
        ax.plot(h[sel], 100 * d["mean"][sel], color=ACC_COL[lab], lw=1.8,
                label=f"{lab} ({d['events']} {'pseudo-events' if lab == 'Dry weather' else 'storms'})")
    ax.axvline(0, color="k", lw=0.6)
    ax.set_xlim(-6, 12); ax.set_xticks([-6, 0, 6, 12]); ax.set_ylim(0, None)
    ax.set_xlabel("Hours since event end"); ax.set_ylabel("Link-events attenuated (%)")
    ax.set_title(f"(c) {len(set(keys))} K/V sublinks", loc="left", fontsize=9.5)
    ax.legend(fontsize=7.5); ax.grid(alpha=.3)
    return h, P


def post_event(link=POST_EVENT_LINK, events=POST_EVENT_EVENTS, keys=None, classes=None, name="post_event_snow_vs_rain"):
    """Fig 14 b, c. Defaults: the paper's link, events and sublinks. Other choices: link=(cml, sublink, label),
    events={kind: (start UTC, end shift h)} from paper_events(), keys=[...] ('cml/sublink'), classes={label: [kinds]}.
    Saves figures/<name>.{png,pdf}."""
    fig, (axb, axc) = plt.subplots(1, 2, figsize=(10, 3.6))
    curves = _post_event_link(axb, link, events)
    h, P = _post_event_share(axc, keys, classes)
    fig.suptitle("Attenuation after the event: one link (b), share of link-events (c)", x=0.01, ha="left", fontsize=10)
    _save(fig, name)
    if link == POST_EVENT_LINK and events == POST_EVENT_EVENTS and keys is None and classes is None:
        at = lambda x, a, t, w=0.25: float(np.nanmean(a[np.abs(x - t) <= w]))
        if "rain" in curves:
            x_, a_ = curves["rain"]
            below = x_[(x_ >= 0) & (pd.Series(a_).rolling(3, center=True, min_periods=1).median().values <= 1.0)]
            check("A6", "(b) rain: hours from the end until A <= 1 dB (1-dB steps; paper: about 0.5)",
                  round(float(below.min()), 2) if len(below) else float("nan"), ("<=", 1.0), unit="h")
        if "warm snow" in curves:
            check("A6", "(b) near-0 C snow: A at the end (paper ~11)", round(at(*curves["warm snow"], 0.0), 1), unit="dB")
            check("A6", "(b) near-0 C snow: A at +2 h (paper ~3)", round(at(*curves["warm snow"], 2.0), 1), unit="dB")
        if "cold snow" in curves:
            for t in (2, 6, 11.5):
                check("A6", f"(b) cold snow: A at +{t:g} h (paper 7-9)", round(at(*curves["cold snow"], t), 1),
                      unit="dB")
        check("A6", "(c) sublinks (paper: 68)", len(set(keys or post_event_study()[3])))
        for lab, ref in POST_EVENT_PAPER.items():
            for t, v in ref.items():
                check("A6", f"(c) {lab}: % attenuated at +{t} h", round(100 * float(P[lab]["mean"][np.argmin(np.abs(h - t))]), 1),
                      v, 3.0, "%")
        check("A6", "(c) storms, rain (paper: 97)", P["Rain"]["events"], 97, 10)
        check("A6", "(c) storms, snow (paper: 15)", P["Snow"]["events"], 15, 3)
    return pd.DataFrame({lab: {t: round(100 * float(d["mean"][np.argmin(np.abs(h - t))]), 1)
                               for t in (-3, 0, 2, 6, 12)} for lab, d in P.items()})


# ---- A6+: more antenna views (beyond the paper) ------------------------------------------------------------------

def recovery_hours(a, hours, thr=1.0, hold_h=1.0):
    """Hours from the event end until A stays below thr for hold_h (NaN: not within the trace)."""
    post = a[hours >= 0]
    n = max(1, int(round(hold_h / np.diff(hours[:2])[0])))
    ok = np.where(np.isfinite(post), post < thr, False).astype(float)
    run = np.convolve(ok, np.ones(n), "valid") == n if len(ok) >= n else np.array([False])
    return hours[hours >= 0][np.argmax(run)] if run.any() else np.nan


def antenna_recovery(keys=None, name="antenna_recovery_extra"):
    """(a) recovery time (A below 1 dB for 1 h) after rain, near-0 C snow and cold snow, link-events that faded;
    (b) share attenuated, near-0 C vs. cold snow vs. rain (same sublinks as Fig 14c)."""
    ev, L, tr, common, allkeys = post_event_study()
    keys = common if keys is None else keys
    m = L.key.isin(keys).values
    Lk, tk = L[m].reset_index(drop=True), tr[m].reset_index(drop=True)
    hours = tk.columns.values.astype(float)
    seen = (Lk.A_dur_p90 >= np.maximum(2.0, 3.0 * Lk.pre_sd.fillna(0))).values
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
    out = {}
    for k in ("rain", "warm snow", "cold snow"):
        sel = (Lk.kind == k).values & seen
        if not sel.any():
            continue
        r = np.array([recovery_hours(a, hours) for a in tk.values[sel]])
        r = np.where(np.isnan(r), np.inf, r)
        x = np.sort(r); y = np.arange(1, len(x) + 1) / len(x)
        a1.step(np.where(np.isinf(x), 36.5, x), y * 100, where="post", color=ACC_COL[k], lw=2,
                label=f"{k} ({sel.sum()} faded link-events)")
        out[k] = dict(n=int(sel.sum()), median_h=float(np.median(r)), within_1h=float(np.mean(r <= 1) * 100),
                      not_in_12h=float(np.mean(r > 12) * 100))
    a1.set_xlim(0, 24); a1.set_xticks([0, 1, 3, 6, 12, 24]); a1.set_ylim(0, 100)
    a1.set_xlabel("Hours from the event end to recovery (A < 1 dB for 1 h)"); a1.set_ylabel("Link-events recovered (%)")
    a1.set_title("(a) recovery time", loc="left", fontsize=9.5); a1.legend(fontsize=7.5, loc="lower right")
    a1.grid(alpha=.3)
    h, P = persistence(Lk, tk, {"Rain": ["rain"], "Wet snow": ["warm snow"], "Dry snow": ["cold snow"],
                                "Dry weather": ["placebo"]})
    sel = (h >= -6) & (h <= 12)
    for lab, d in P.items():
        a2.fill_between(h[sel], 100 * d["lo"][sel], 100 * d["hi"][sel], color=ACC_COL[lab], alpha=.15, lw=0)
        a2.plot(h[sel], 100 * d["mean"][sel], color=ACC_COL[lab], lw=1.8, label=f"{lab} ({d['events']})")
    a2.axvline(0, color="k", lw=0.6); a2.set_xlim(-6, 12); a2.set_ylim(0, None)
    a2.set_xlabel("Hours since event end"); a2.set_ylabel("Link-events attenuated (%)")
    a2.set_title("(b) near-0 °C (wet) vs. cold (dry) snow", loc="left", fontsize=9.5); a2.legend(fontsize=7.5)
    a2.grid(alpha=.3)
    fig.suptitle("Antenna recovery after rain, near-0 °C snow and cold snow", x=0.01,
                 ha="left", fontsize=10)
    for k, v in out.items():
        check("A6+", f"{k}: median recovery time ({v['n']} faded link-events)", round(v["median_h"], 1), unit="h")
        check("A6+", f"{k}: % recovered within 1 h", round(v["within_1h"], 1), unit="%")
        check("A6+", f"{k}: % not recovered within 12 h", round(v["not_in_12h"], 1), unit="%")
    _save(fig, name)
    return pd.DataFrame(out).T.round(1)


def _save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")


# ---- A5: Fig 14a, upper V-band links after the cold snow of 25-26 January 2026 ---------------------------------------
# As the paper's figure script: the five links of the paper's panel (identified by matching the raw network archive),
# relative RSS = level - 75th percentile of the plotted window, offset by 5 dB; recovery (red diamond) = the first
# time after the snowy interval that the centred 1-h mean of relative RSS is >= -0.5 dB. Three links are in the record
# (cml 279, 12, 386); two come from data/coldsnow_2026-01_vband.csv (B3, a Wave Nano path not in the record, and B4, the
# paper's series: both directions of the record's cml 388, mixed). Precipitation: ASOS mean of the 5 stations; T and
# T_w from ASOS (the paper: NYS Mesonet).

COLD_SNOW_WIN = ("2026-01-24 07:08", "2026-01-27 05:29")        # ET, as the paper
COLD_SNOW_INTERVAL = ("2026-01-25 07:00", "2026-01-26 02:00")       # ET, the paper's snowy interval
COLD_SNOW_LINKS = [  # (source, id, sublink, label)
    ("record", "279", "sublink_3", "67.0 GHz, 2.1 km"), ("record", "12", "sublink_1", "68.0 GHz, 4.4 km"),
    ("record", "386", "sublink_1", "67.0 GHz, 1.6 km"), ("additional", "B3", None, "65.9 GHz, 2.8 km"),
    ("additional", "B4", None, "65.9 GHz, 2.2 km")]
COLD_SNOW_CSV = DATA / "coldsnow_2026-01_vband.csv"


def _cold_snow_series(src, i, sub, a, b):
    if src == "additional":
        d = pd.read_csv(COLD_SNOW_CSV, parse_dates=["time_utc"])
        return d[d.series == i].set_index("time_utc").rsl_dbm.loc[a:b]
    return level(i, sub, a, b)


def _cold_snow_deepest(n, x0, x1, s0, s1, au, bu):
    """The n upper V-band paths of the record with the deepest fade in the snowy interval (one sublink per path)."""
    m = sublink_meta(with_additional=False)
    out = []
    for cml, g in m[m.frequency >= 63_000].groupby("cml_id"):
        best = None
        for sub in g.sublink_id:
            s = to_et(level(cml, sub, au, bu))
            if s.loc[x0:x1].resample("10min").median().notna().mean() < 0.8:
                continue
            r = s - s.loc[x0:x1].quantile(0.75)
            fade = float(r.loc[s0:s1].rolling("2h").median().min())
            if best is None or fade < best[0]:
                row = g[g.sublink_id == sub].iloc[0]
                best = (fade, ("record", str(cml), sub, f"cml {cml} {sub}: {row.frequency / 1e3:.1f} GHz, "
                                                          f"{row.length / 1e3:.1f} km"))
        if best:
            out.append(best)
    return [b for _, b in sorted(out)[:n]]


def cold_snow_recovery(links=None, win=COLD_SNOW_WIN, snow=COLD_SNOW_INTERVAL, pick=None, n=5, name="cold_snow_slow_recovery"):
    """Fig 14a. Default: the paper's five links, window and snowy interval. links: a list like COLD_SNOW_LINKS;
    pick="deepest": the n record paths with the deepest fade instead. Saves figures/<name>.{png,pdf}."""
    OFF = 5                                                   # the paper's offset between traces (dB)
    x0, x1 = pd.Timestamp(win[0]), pd.Timestamp(win[1])
    s0, s1 = pd.Timestamp(snow[0]), pd.Timestamp(snow[1])
    au, bu = et_to_utc(win[0]) - pd.Timedelta("1h"), et_to_utc(win[1]) + pd.Timedelta("1h")
    links = _cold_snow_deepest(n, x0, x1, s0, s1, au, bu) if pick == "deepest" else (links or COLD_SNOW_LINKS)
    ids = ("EWR", "JFK", "LGA", "NYC", "TEB")
    rate = to_et(asos_rate(au, bu, ids).resample("10min").mean())
    T = asos_frame(au, bu, ids, "temperature")
    RH = asos_frame(au, bu, ids, "relative_humidity").clip(0, 100)
    Tw = to_et(pd.DataFrame(wet_bulb(T.values, RH.values), index=T.index).mean(axis=1).resample("10min").mean())
    T = to_et(T.mean(axis=1).resample("10min").mean())
    fig, (axp, axt, ax) = plt.subplots(3, 1, figsize=(8, 6.4), sharex=True, gridspec_kw=dict(height_ratios=[1, 1, 4]))
    for a_ in (axp, axt, ax):
        a_.axvspan(s0, s1, color="#d4e8fb", lw=0, zorder=0)
    axp.plot(rate.index, rate.values, color="0.3", lw=1); axp.set_ylabel("ASOS\nmm/h")
    axt.plot(T.index, T.values, color="k", lw=1); axt.plot(Tw.index, Tw.values, color="k", lw=1, ls=(0, (3, 1.5)))
    axt.axhline(0, color="0.5", lw=0.6, ls=":"); axt.set_ylabel("$T$, $T_w$ (°C)")
    rows = []
    for i, (src, lid, sub, lab) in enumerate(links):
        s = to_et(_cold_snow_series(src, lid, sub, au, bu))
        r = s - s.loc[x0:x1].quantile(0.75)
        y = r.loc[x0:x1]
        ax.axhline(-OFF * i, color="0.6", lw=0.6, ls=(0, (3, 2)))
        br = y.index.to_series().diff() > pd.Timedelta("15min")
        yy = pd.concat([y, pd.Series(np.nan, index=y.index[br.values] - pd.Timedelta("1min"))]).sort_index()
        ax.plot(yy.index, yy.values - OFF * i, color=COLORS[i % len(COLORS)], lw=0.9)
        ax.text(x1 - pd.Timedelta("1h"), -OFF * i - 0.6, lab + (" (additional)" if src == "additional" else ""),
                fontsize=8, ha="right", va="top", color=COLORS[i % len(COLORS)], path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
        sm = r.rolling("1h", center=True).mean().loc[s1:x1]
        ok = sm[sm >= -0.5]
        rec = ok.index[0] if len(ok) else pd.NaT
        if pd.notna(rec):
            ax.plot(rec, float(ok.iloc[0]) - OFF * i, marker="D", color="#d62728", ms=6, zorder=5)
        rows.append(dict(link=lab, source=src if src == "additional" else f"cml {lid} {sub}",
                         fade_db=round(float(r.loc[s0:s1].rolling("2h").median().min()), 1),
                         recovery=rec, recovery_h_after_end=round((rec - s1) / pd.Timedelta("1h"), 1)
                         if pd.notna(rec) else np.nan))
    ax.set_xlim(x0, x1); ax.set_ylabel("Relative RSS (dB), offset 5 dB"); ax.set_xlabel("Time (ET)")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d\n%H:%M"))
    for a_ in (axp, axt, ax):
        a_.grid(axis="x", alpha=.4)
    axp.set_title(f"Upper V-band links after the snow of {s0:%-d %b %Y} (red diamonds: recovery)",
                  loc="left", fontsize=9.5)
    t = pd.DataFrame(rows).set_index("link")
    if links is COLD_SNOW_LINKS or links == COLD_SNOW_LINKS:
        late = int((t.recovery_h_after_end.fillna(99) > 3).sum())
        check("A5", "links recovering > 3 h after the snow ends (paper: hours, most links)", late, (">=", 3))
        check("A5", "links not recovered in the window (paper: the bottom link)",
              int(t.recovery_h_after_end.isna().sum()), 1, 0)
        check("A5", "the link not recovered is the bottom one", "yes" if (t.recovery_h_after_end.isna().iloc[-1]
              and t.recovery_h_after_end.isna().sum() == 1) else "no", "yes")
        check("A5", "air temperature max in the window (paper: below freezing)", round(float(T.loc[x0:x1].max()), 1),
              ("<=", 0.0), unit="°C")
    _save(fig, name)
    return t


# ---- A7: Fig 15, attenuation vs. path length, during and after the event ----------------------------------------------
# As the paper: its storm parts (a storm split into rain / wet snow / dry snow by 30-min labels), the 30-min intervals
# of each part with a city rate >= 1 mm/h, and the post-event windows (rain: the first 30 min after the METAR end;
# snow: the first hour after the all-clear end; only for the class of the storm's last labeled interval). The labels,
# rates and all-clear ends come from NYS Mesonet (not public), so the paper's selected times are kept in
# data/paper_fig15_parts.csv and data/paper_fig15_steps.csv (times only). Everything else is computed here from
# the record: baseline = median of the dry 10-min steps in the 6 h before the storm (>= 3), A = baseline - level,
# "during" = mean A over the selected steps (>= 6 steps), "after" = mean A over the post window. Upper V-band and
# sub-6 GHz sublinks, without the paper's quality-check exclusions (data/paper_fig15_qc_excluded.csv: sublinks whose
# series duplicates another, or V-band links that see none of their rain storms), and only the paper's sublinks
# (data/paper_fig15_points.csv: the sublink x storm-part pairs that passed its link-event checks; ids of OpenMesh 2.0.0;
# 2.0.0 cml 18 is read as cml 381 (FILL), and the ids 2.1.0 removed drop out). Each point: a sublink's mean over
# the storm parts of the class (snow: wet and dry pooled); lines: least-squares fits.

PATHLEN_BANDS = {"V-high": ("Upper V-band", "#C0392B", (63_000, 71_000)), "5 GHz": ("Sub-6 GHz", "#2E6FB0", (0, 6_000))}
def paper_fig15_points():
    """The paper's Fig 15 link x storm-part points (data/paper_fig15_points.csv, OpenMesh 2.0.0 ids) on the record's
    ids: 2.0.0 cml 18 sublink_1 is read as cml 381 sublink_1 (FILL); points on sublinks the record no longer holds
    (removed in 2.1.0 for no rain response) drop out. Returns (points, the dropped points)."""
    pl = pd.read_csv(DATA / "paper_fig15_points.csv", dtype={"cml_id": str, "sublink_id": str}).dropna(subset=["cml_id"])
    pl.loc[(pl.cml_id == "18") & (pl.sublink_id == "sublink_1"), "cml_id"] = "381"
    have = set(zip(*[sublink_meta()[c].astype(str) for c in ("cml_id", "sublink_id")]))
    keep = [(c, s) in have for c, s in zip(pl.cml_id, pl.sublink_id)]
    return pl[keep].reset_index(drop=True), pl[[not k for k in keep]].reset_index(drop=True)


PATHLEN_PAPER = {("Rain", "during", "V-high"): (1.05, 4.56), ("Rain", "during", "5 GHz"): (0.08, 0.88),
            ("Rain", "after", "V-high"): (-0.09, 0.66), ("Rain", "after", "5 GHz"): (0.03, 0.09),
            ("Snow", "during", "V-high"): (0.30, 3.31), ("Snow", "during", "5 GHz"): (0.09, 1.30),
            ("Snow", "after", "V-high"): (0.02, 1.44), ("Snow", "after", "5 GHz"): (0.04, 1.01)}   # slope, mean


def _path_length_points(parts=None, steps=None, min_steps=6, min_cover=0.5, use_paper_links=True, keys=None):
    """Per sublink and storm part: during and after attenuation (the paper's Fig 15 table)."""
    key = "a7" if parts is None and use_paper_links and keys is None else None
    if key and key in _cache:
        return _cache[key]
    parts = parts if parts is not None else pd.read_csv(DATA / "paper_fig15_parts.csv",
                                                         parse_dates=["event_start", "event_end", "post_start", "post_end"])
    steps = steps if steps is not None else pd.read_csv(DATA / "paper_fig15_steps.csv", parse_dates=["step_utc"])
    excl = pd.read_csv(DATA / "paper_fig15_qc_excluded.csv", dtype=str).dropna()
    excl = set(excl.cml_id + "/" + excl.sublink_id)
    meta = sublink_meta(with_additional=False)
    meta["grp"] = None
    for g, (_, _, (lo, hi)) in PATHLEN_BANDS.items():
        meta.loc[(meta.frequency >= lo) & (meta.frequency < hi), "grp"] = g
    meta = meta.dropna(subset=["grp"])
    meta["key"] = meta.cml_id.astype(str) + "/" + meta.sublink_id
    meta = meta[~meta.key.isin(excl)]
    pts = None
    if keys is not None:                       # your own sublinks ('cml/sublink'), with the coverage rule
        meta = meta[meta.key.isin(set(keys))]
        use_paper_links = False
    if use_paper_links:                        # the paper's link x storm-part points (its link-event checks)
        pl, _ = paper_fig15_points()
        pts = set(zip(pl.event, pl.cls, pl.cml_id + "/" + pl.sublink_id))
        meta = meta[meta.key.isin({p_[2] for p_ in pts})]
    ph = city_phase()
    wetp = ph.isin(["rain", "snow", "mixed"]).rolling(6, min_periods=1).max().astype(bool)
    ds = om.open_links()
    ci = {str(c): k for k, c in enumerate(ds.cml_id.values)}
    si = {str(x): k for k, x in enumerate(ds.sublink_id.values)}
    idx = [(ci[str(r.cml_id)], si[r.sublink_id]) for r in meta.itertuples()]
    rows = []
    for (eid, s0, e1), grp in parts.groupby(["event", "event_start", "event_end"]):
        w0, w1 = s0 - pd.Timedelta("6h"), max(e1, grp.post_end.max() if grp.post_end.notna().any() else e1) + STEP
        x = fill(ds[["rsl", "rsl_avg"]].sel(time=slice(w0, w1)).load())
        lv = x.rsl_avg.fillna(x.rsl).resample(time="10min").mean()
        t = pd.DatetimeIndex(lv.time.values)
        v = lv.values
        pre = (t >= w0) & (t < s0) & ~wetp.reindex(t).fillna(True).values
        with np.errstate(all="ignore"):
            npre = np.isfinite(v[:, :, pre]).sum(axis=2)
            base = np.where(npre >= 3, np.nanmedian(v[:, :, pre], axis=2), np.nan)
            A = base[:, :, None] - v
        for part in grp.itertuples():
            st = pd.DatetimeIndex(steps[(steps.event == eid) & (steps.cls == part.cls)].step_utc)
            sel = t.isin(st)
            if sel.sum() < min_steps:
                continue
            with np.errstate(all="ignore"):
                dur = np.nanmean(A[:, :, sel], axis=2)
                cov = np.isfinite(A[:, :, sel]).mean(axis=2)
                pw = (t >= part.post_start) & (t <= part.post_end) if part.last_class and pd.notna(part.post_start) \
                    else np.zeros(len(t), bool)
                aft = np.nanmean(A[:, :, pw], axis=2) if pw.any() else np.full(A.shape[:2], np.nan)
            for r, (c, k) in zip(meta.itertuples(), idx):
                if pts is not None and (eid, part.cls, r.key) not in pts:
                    continue
                if (pts is not None or cov[c, k] >= min_cover) and np.isfinite(base[c, k]):
                    rows.append(dict(event=eid, cls=part.cls, key=r.key, grp=r.grp, L=r.length / 1e3,
                                     during=dur[c, k], after=aft[c, k]))
    P = pd.DataFrame(rows)
    if key:
        _cache[key] = P
    return P


def path_length(name="attenuation_vs_path_length", parts=None, steps=None, bands=("V-high", "5 GHz"), use_paper_links=True,
                keys=None):
    """Fig 15 as a 2 x 2 grid (rows rain / snow, columns during / after). Defaults: the paper's storm parts and steps;
    parts / steps: tables in the layout of data/paper_fig15_*.csv to use other storms. Saves figures/<name>.{png,pdf}."""
    P = _path_length_points(parts, steps, use_paper_links=use_paper_links, keys=keys)
    fig, axs = plt.subplots(2, 2, figsize=(9, 6.2), sharex=True, sharey="col")
    res = {}
    for i, (lab, cs) in enumerate((("Rain", ["rain"]), ("Snow", ["wet snow", "dry snow"]))):
        for j, (h, q) in enumerate((("during", "during"), ("after", "after"))):
            ax = axs[i, j]
            for g in bands[::-1]:
                nm, col, _ = PATHLEN_BANDS[g]
                d = P[P.grp.eq(g) & P.cls.isin(cs)].groupby("key").agg(L=("L", "first"), v=(q, "mean")).dropna()
                if len(d) < 3:
                    continue
                big = g == "V-high"
                ax.scatter(d.L, d.v, s=14 if big else 4, c=col, alpha=0.9 if big else 0.35, lw=0, zorder=3 if big else 1)
                sl, ic = np.polyfit(d.L, d.v, 1)
                xx = np.linspace(0, d.L.max() * 1.02, 20)
                ax.plot(xx, ic + sl * xx, color=col, lw=1.6, label=f"{nm}: {sl:+.2f} dB/km, n={len(d)}", zorder=4)
                res[(lab, h, g)] = (sl, float(d.v.mean()), len(d))
            ax.axhline(0, color="0.6", lw=0.6)
            ax.set_title(f"{lab}, {'during the event' if h == 'during' else 'after the event'}", loc="left", fontsize=9.5)
            ax.legend(fontsize=7.5); ax.grid(alpha=.3)
            if j == 0:
                ax.set_ylabel("Attenuation (dB)")
            if i == 1:
                ax.set_xlabel("Path length (km)")
    fig.suptitle("Attenuation vs. path length; each point a sublink's storm average", x=0.01, ha="left",
                 fontsize=10)
    _save(fig, name)
    if parts is None and steps is None and use_paper_links and keys is None:
        for k, (sl, mean, n) in res.items():
            p_sl, p_mean = PATHLEN_PAPER[k]
            nm = f"{k[2]}, {k[0].lower()}, {k[1]}"
            check("A7", f"{nm}: slope", round(sl, 2), p_sl, 0.15, "dB/km")
            check("A7", f"{nm}: mean (n={n})", round(mean, 2), p_mean, 0.3, "dB")
    return pd.DataFrame({f"{k[0]} {k[1]} {k[2]}": dict(slope=round(v[0], 2), mean=round(v[1], 2), n=v[2])
                         for k, v in res.items()}).T


# ---- Links used by a figure: table and map; your own choice as a link list ---------------------------------------------

def _additional_meta():
    """Metadata of the series in data/ (one row each): source 'additional', id, coordinates, frequency, length."""
    rows = []
    for f in ("storm_2026-02_vband_meta.csv", "coldsnow_2026-01_vband_meta.csv"):
        m = pd.read_csv(DATA / f)
        for r in m.itertuples():
            rows.append(dict(source="additional", id=r.series, sublink=None, frequency=r.frequency, length=r.length,
                             site_0_lat=r.site_0_lat, site_0_lon=r.site_0_lon, site_1_lat=r.site_1_lat,
                             site_1_lon=r.site_1_lon))
    return pd.DataFrame(rows).set_index("id")


def link_table(links, start=None, end=None):
    """The links of a figure as a table: source (record = OpenMesh v2.1.0, v1 = OpenMesh v1, additional = data/), id,
    sublink, label, band, frequency (GHz), length (km), coordinates; with start / end (UTC) also the share of 10-min
    steps with data in that window. links: tuples (source, id, sublink, label, ...)."""
    meta = sublink_meta(with_additional=True).astype({"cml_id": str})
    meta = meta.set_index(["cml_id", "sublink_id"])
    add = _additional_meta()
    rows = []
    for ln in links:
        src, i, sub, lab = ln[:4]
        src = "record" if src == "v2" else src
        if src == "additional":
            r = add.loc[i]
        elif src == "v1":
            v = _V1.get("ds")
            if v is None:
                v1_level(i, sub, "2024-01-01", "2024-01-01 00:01")
                v = _V1["ds"]
            q = v.sel(cml_id=str(i))
            r = dict(frequency=float(q.frequency.sel(sublink_id=sub)), length=float(q.length),
                     site_0_lat=float(q.site_0_lat), site_0_lon=float(q.site_0_lon), site_1_lat=float(q.site_1_lat),
                     site_1_lon=float(q.site_1_lon))
        else:
            r = meta.loc[(str(i), sub)]
        row = dict(source=src, id=str(i), sublink=sub, label=lab, frequency_GHz=round(float(r["frequency"]) / 1e3, 2),
                   length_km=round(float(r["length"]) / 1e3, 2), site_0_lat=float(r["site_0_lat"]),
                   site_0_lon=float(r["site_0_lon"]), site_1_lat=float(r["site_1_lat"]),
                   site_1_lon=float(r["site_1_lon"]))
        row["band"] = str(band(pd.Series([row["frequency_GHz"] * 1e3]))[0])
        if start is not None:
            if src == "additional":
                s = (storm_additional(i) if i.startswith("A") else _cold_snow_series("additional", i, None,
                                                                                         start, end)).loc[start:end]
            elif src == "v1":
                s = v1_level(i, sub, start, end)
            else:
                s = level(i, sub, start, end)
            n = len(pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="10min"))
            row["coverage"] = round(min(1.0, s.resample("10min").count().gt(0).sum() / max(n, 1)), 2)
        rows.append(row)
    return pd.DataFrame(rows)


def draw_link_table(t, title=None, ax=None):
    """Map of a link table: every record path in light gray, the table's links on top by band, labelled."""
    from openmesh_tools import io as oio, plots
    col = {"sub-6 GHz": "#2E6FB0", "K-band": "#2ca02c", "lower V-band": "#ff7f0e", "upper V-band": "#C0392B"}
    lat = pd.concat([t.site_0_lat, t.site_1_lat]); lon = pd.concat([t.site_0_lon, t.site_1_lon])
    pad = 0.02
    ext = (lon.min() - pad, lon.max() + pad, lat.min() - pad, lat.max() + pad)
    ax = plots.map_axes(ax, figsize=(6, 6), extent=ext)
    plots.draw_links(ax, oio.link_meta().assign(band="C5"), lw=0.5, label=False)
    for r in t.itertuples():
        c = col.get(r.band, "k")
        ax.plot([r.site_0_lon, r.site_1_lon], [r.site_0_lat, r.site_1_lat], color=c, lw=2.5, zorder=4,
                ls="--" if r.source != "record" else "-")
        ax.text((r.site_0_lon + r.site_1_lon) / 2, (r.site_0_lat + r.site_1_lat) / 2, r.label.split(" (")[0],
                fontsize=7, color=c, zorder=5, path_effects=[pe.withStroke(linewidth=2, foreground="white")])
    for b, c in col.items():
        if (t.band == b).any():
            ax.plot([], [], color=c, lw=2.5, label=b)
    if (t.source != "record").any():
        ax.plot([], [], color="0.3", lw=2.5, ls="--", label="not in the record (v1 or data/)")
    ax.legend(loc="lower right", fontsize=7)
    if title:
        ax.set_title(title, fontsize=10, loc="left")
    return ax


def links_from_table(df, label=None):
    """Your own pick (rows of pipeline.select() or sublink_meta(): cml_id, sublink_id, frequency, length) as the link
    list the figure functions take: [("record", cml_id, sublink, label), ...]."""
    out = []
    for r in df.itertuples():
        lab = label(r) if label else f"cml {r.cml_id}/{r.sublink_id[-1]}: {r.frequency / 1e3:.1f} GHz, {r.length / 1e3:.1f} km"
        out.append(("record", str(r.cml_id), r.sublink_id, lab))
    return out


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
    table. Saves figures/network_map and link_features_{1,2}. Uses the record's openmesh_tools.plots."""
    from openmesh_tools import io as oio, plots
    lm = oio.link_meta()
    _capture(plots.network_map, "network_map", lm, pws_metadata=str(PWS_META))
    _capture(plots.link_features, "link_features", lm, fontsize=11)
    return plots.network_table(lm)


def weather_overview():
    """D2: the three winters at JFK (GHCN daily snowfall, snow depth, max / min temperature), with the ASOS events of
    Fig 14 (the paper's METAR events) marked by type and the record's ten radar days. Saves figures/three_winters_weather.{png,pdf}."""
    g = ghcn()
    j = g[g.ghcn_id == "USW00094789"].copy()               # JFK, NWS first-order station
    j["date"] = pd.to_datetime(j.date)
    ev = paper_events().copy()
    ev["kind"] = ev.kind.replace({"cold snow": "snow", "warm snow": "snow"})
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
    a1.set_title("D2: JFK (GHCN-Daily): snowfall, snow depth and temperature; ticks on top: the paper's METAR events (blue snow, gray "
                 "rain); dashed: the record's radar days (purple snow, brown rain)", loc="left", fontsize=9)
    a2.fill_between(j.date, j.tmin_c, j.tmax_c, color="#f5b7b1", lw=0)
    a2.axhline(0, color="0.4", lw=0.8); a2.set_ylabel("T min-max (°C)")
    for a_ in (a1, a2):
        a_.grid(alpha=.3)
    _save(fig, "three_winters_weather")
    w = j[j.date.dt.month.isin([11, 12, 1, 2, 3])]
    season = (w.date - pd.offsets.MonthBegin(11)).dt.year.where(w.date.dt.month >= 11, w.date.dt.year - 1)
    tab = w.groupby(season).agg(snowfall_cm=("snowfall_mm", lambda s: s.sum() / 10),
                                snow_days=("snowfall_mm", lambda s: int((s >= 10).sum())),
                                max_depth_cm=("snow_depth_mm", lambda s: s.max() / 10))
    tab.index = [f"{y}-{str(y + 1)[2:]}" for y in tab.index]
    tab["snow events (METAR)"] = [int(((ev.kind == "snow") & (ev.start.dt.year + (ev.start.dt.month >= 11) - 1
                                                                 == int(s[:4]))).sum()) for s in tab.index]
    tab["rain events (METAR)"] = [int(((ev.kind == "rain") & (ev.start.dt.year + (ev.start.dt.month >= 11) - 1
                                                                 == int(s[:4]))).sum()) for s in tab.index]
    return tab.round(1)


def sampling():
    """D3: the record's sampling over time (1-min aggregates to Apr 2025, the network's polling interval after it),
    from the record's openmesh_tools.plots.windows. Saves figures/sampling_over_time."""
    from openmesh_tools import plots
    return _capture(plots.windows, "sampling_over_time")


# ---- X: additional analyses with the record's own tools (end of the notebook) -----------------------------------------

X_DAYS = ["2023-11-22", "2023-12-18", "2024-03-10", "2024-03-23", "2024-02-13"]   # radar days with minute data


def accumulation(days=X_DAYS):
    """X2: rain from the links (ITU-R P.838-3 power law, the record's analysis.rain_accumulation) against the radar along
    the same paths, the ASOS gauges and GHCN, on the record's radar days with minute data: four rain days and the
    wet-snow day 13 Feb 2024 (the Fig 11b event). The power law is a rain retrieval: on the snow day its result is
    attenuation-equivalent rain. Saves figures/link_rain_vs_radar_and_gauges."""
    from openmesh_tools import analysis, plots, io as oio
    kinds = dict(zip(oio.radar_events().day.dt.strftime("%Y-%m-%d"), oio.radar_events().kind))
    orig = analysis.radar_on_paths                 # the record's helper reads the "rain" radar file; snow days have
    analysis.radar_on_paths = lambda day, ids, kind=None: orig(day, ids, kinds.get(pd.Timestamp(day).strftime(
        "%Y-%m-%d"), "rain"))                      # their own file, so pick it by the day's kind
    try:
        tab, res = analysis.rain_accumulation(days)
    finally:
        analysis.radar_on_paths = orig
    _capture(plots.accumulation, "link_rain_vs_radar_and_gauges", res)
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


# ---- progress: the slow steps say what they are doing and how long they took (common.timed) --------------------------
from common import timed as _timed

for _name, _label in {
        "dataset_numbers": "counting the dataset (A1)", "snowstorm_links": "snowstorm across links (A2, Fig 10e)",
        "dry_vs_wet_snow": "dry vs. wet snow, four bands (A3, Fig 11)", "two_frequencies": "one path, two frequencies (A4, Fig 12)",
        "two_frequencies_events": "every event both radios saw (A4)", "two_frequencies_gallery": "gallery of dual-band events (A4)",
        "kv_levels": "reading the K / V levels of the whole record", "post_event_study": "post-event study: events and link-events (A6)",
        "post_event": "attenuation after the event (A6, Fig 14b, c)", "antenna_recovery": "antenna recovery times (A6+)",
        "cold_snow_recovery": "links after a cold snow (A5, Fig 14a)", "path_length": "attenuation vs. path length (A7, Fig 15)",
        "weather_overview": "three winters of weather (GHCN, events, radar days)", "sampling": "the record's sampling over time",
        "accumulation": "link rain vs. radar and gauges on the radar days", "outages": "outages per band on the radar days"}.items():
    globals()[_name] = _timed(_label)(globals()[_name])
