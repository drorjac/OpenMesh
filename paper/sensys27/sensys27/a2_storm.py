"""A2: Fig 10e, five upper V-band links in Brooklyn through the snowstorm of 22-24 February 2026.

Relative RSS = level - a constant reference per link (dBm, as the paper), traces offset by 10 dB. The paper's panels
(a)-(d) are NYS Mesonet camera frames (not public); only their times are marked here.

Links (top to bottom, as the paper):
  64.8 GHz 2.9 km   data/additional/ series A1 (not in 2.0.0: airFiber 60 LR, whose 60 GHz level the export lacks)
  69.1 GHz 3.6 km   record cml 6,  sublink_1
  69.1 GHz 3.3 km   record cml 5,  sublink_1
  68.0 GHz 1.4 km   data/additional/ series A2 (as A1)
  68.0 GHz 1.1 km   record cml 17, sublink_1
Precipitation: ASOS rate (NYC, LGA, JFK) and the METAR snow hours, from the record.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patheffects as pe

from . import ADDITIONAL, FIG, load
from .results import check

LINKS = [  # (source, id, sublink, label, reference dBm)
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


def additional(series):
    """One of the two Feb 2026 V-band series of data/additional/ (dBm, UTC, the network's 6-min polling)."""
    a = pd.read_csv(ADDITIONAL / "storm_2026-02_vband.csv", parse_dates=["time_utc"])
    return a[a.series == series].set_index("time_utc").rsl_dbm.rename(series)


def series():
    """Relative RSS of the five links, ET, one column each (labels as the figure)."""
    a, b = load.et_to_utc(WIN[0]) - pd.Timedelta("1h"), load.et_to_utc(WIN[1]) + pd.Timedelta("1h")
    out = {}
    for src, i, sub, lab, ref in LINKS:
        s = additional(i).loc[a:b] if src == "additional" else load.level(i, sub, a, b)
        out[lab] = load.to_et(s - ref)
    return out


def fig10e():
    """Saves figures/fig10e_storm_vband.{png,pdf}; checks that the traces fade during the snowfall and recover."""
    d = series()
    x0, x1 = pd.Timestamp(WIN[0]), pd.Timestamp(WIN[1])
    au, bu = load.et_to_utc(WIN[0]), load.et_to_utc(WIN[1])
    rate = load.to_et(load.asos_rate(au, bu).resample("30min").mean())
    from .a3_multiband import metar_type
    m = load.metar(au, bu)
    m["kind"] = m.present_weather.map(metar_type)
    snow_h = load.to_et(m[m.kind == "snow"].groupby(m.time.dt.floor("h")).size()).index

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
