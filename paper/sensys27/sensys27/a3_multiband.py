"""A3: Fig 11, multi-band response. (a) cold, dry snow 15-17 Jan 2024; (b) near-0 C wet / mixed 12-14 Feb 2024.

Rows: precipitation (ASOS, mean of the 5 stations), temperature T and wet-bulb T_w (ASOS mean; Stull 2011), snow depth
(GHCN daily, NWS stations), and relative RSS in four bands (10-min median of the level minus its 90th percentile in the
window, offset per band). Shading: precipitation type from the METAR present weather at NYC, LGA and JFK (hourly).

The paper's links, in the 2.0.0 numbering (its script used the numbering before the 2026-11-09 renumbering):
  upper V  cml 173 V-band 65.88 GHz 1.9 km (data/additional/)   cml 19  66.96 GHz 2.8 km
  lower V  -- (not in 2.0.0, see MISSING)                        cml 32  60.48 GHz 1.1 km
  K        cml 35  24.2 GHz 1.4 km                               cml 36  24.2 GHz 1.5 km
  sub-6    cml 173 5.56 GHz 1.9 km                               cml 354 5.33 GHz 3.0 km
"""
import colorsys

import numpy as np
import pandas as pd
import matplotlib.colors as mc
import matplotlib.dates as md
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from . import OUT, load
from .results import check

EV = {
    "jan": dict(title="(a) cold, dry snow, 15-17 Jan 2024", win=("2024-01-15 15:00", "2024-01-17 02:00"),
                paper_spans=[("2024-01-15 21:50", "2024-01-16 01:00", "snow"), ("2024-01-16 02:00", "2024-01-16 10:00", "snow"),
                             ("2024-01-16 10:00", "2024-01-16 16:40", "mixed"), ("2024-01-16 16:40", "2024-01-16 18:20", "snow")]),
    "feb": dict(title="(b) near-0 °C wet / mixed, 12-14 Feb 2024", win=("2024-02-12 20:00", "2024-02-14 01:00"),
                paper_spans=[("2024-02-13 01:20", "2024-02-13 02:00", "rain"), ("2024-02-13 02:20", "2024-02-13 02:40", "mixed"),
                             ("2024-02-13 02:40", "2024-02-13 03:10", "rain"), ("2024-02-13 03:10", "2024-02-13 03:40", "mixed"),
                             ("2024-02-13 03:40", "2024-02-13 13:50", "snow")]),
}
# (band, 1 = dark / 0 = light): (cml_id, sublink, label). sublink_2 as the paper's script; None = not in 2.0.0.
LINKS = {("V-high", 1): ("173", "sublink_4", "65.9 GHz, 1.9 km (additional)"),
         ("V-high", 0): ("19", "sublink_2", "67.0 GHz, 2.8 km"),
         ("V-low", 1): None,
         ("V-low", 0): ("32", "sublink_2", "60.5 GHz, 1.1 km"),
         ("K", 1): ("35", "sublink_2", "24.2 GHz, 1.4 km"), ("K", 0): ("36", "sublink_2", "24.2 GHz, 1.5 km"),
         ("sub6", 1): ("173", "sublink_2", "5.6 GHz, 1.9 km"), ("sub6", 0): ("354", "sublink_2", "5.3 GHz, 3.0 km")}
MISSING = [
    "lower V-band, dark trace: Jan 62.6 GHz 770 m, Feb 60.5 GHz and 58.3 GHz 230 m (OpenMesh v1 links): no 2.0.0 path "
    "has lower V-band data in these windows other than cml 32, so the band shows one trace",
    "upper V-band, dark trace (65.9 GHz, 1.9 km): the cml 173 V-band radio, missing from 2.0.0; provided in data/additional/ "
    "(15-min means, so its 10-min median is that 15-min series)",
    "NYS Mesonet precipitation, temperature and snow depth (the paper's snow depth is Mesonet's): not in the record; snow "
    "depth here is the GHCN daily value of the NWS stations (one value per day)",
    "PWS precipitation, temperature and humidity: not in the record; T and T_w here are ASOS only",
    "METAR shading: the paper's spans were set by hand from the METAR reports; here they are derived hourly from the "
    "present-weather codes of NYC, LGA and JFK (one station reporting precipitation is enough), so edges differ by up to ~2 h",
]
BANDS = ["V-high", "V-low", "K", "sub6"]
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


def spans(a_utc, b_utc):
    """Hourly precipitation type (majority of the NYC / LGA / JFK reports with precipitation), as ET spans."""
    m = load.metar(a_utc, b_utc)
    m["kind"] = m.present_weather.map(metar_type)
    m = m.dropna(subset=["kind"])
    if m.empty:
        return []
    h = m.groupby(m.time.dt.floor("h")).kind.agg(lambda k: k.value_counts().index[0])
    h.index = load.to_et(pd.Series(0, index=h.index)).index
    out = []
    for t, k in h.items():
        if out and out[-1][2] == k and out[-1][1] == t:
            out[-1][1] = t + pd.Timedelta("1h")
        else:
            out.append([t, t + pd.Timedelta("1h"), k])
    return [tuple(x) for x in out]


def data(ev):
    E = EV[ev]
    a, b = (load.et_to_utc(t) for t in E["win"])
    L = {}
    for key, ln in LINKS.items():
        if ln is None:
            continue
        s = load.level(ln[0], ln[1], a, b)
        L[key] = load.to_et(s.resample("15min").mean() if ln[1] == "sublink_4" else s.resample("10min").median())  # NaN in gaps: lines break
    ids = ("EWR", "JFK", "LGA", "NYC", "TEB")
    P = load.to_et(load.asos_rate(a, b, ids).resample("10min").mean())
    T = load.asos_frame(a, b, ids, "temperature")
    RH = load.asos_frame(a, b, ids, "relative_humidity").clip(0, 100)
    Tw = pd.DataFrame(load.wet_bulb(T.values, RH.values), index=T.index, columns=T.columns)
    T = load.to_et(T.mean(axis=1).resample("10min").mean())
    Tw = load.to_et(Tw.mean(axis=1).resample("10min").mean())
    g = load.ghcn(a, b)
    g = g[g.network == "NWS first-order"].groupby("day_end_utc").snow_depth_mm.mean() / 10.0     # cm
    g.index = load.to_et(pd.Series(0, index=g.index)).index
    return dict(L=L, P=P, T=T, Tw=Tw, SD=g, spans=spans(a, b))


def draw(ev, fig, x0f, w, left=True):
    E, d = EV[ev], data(ev)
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
    axP.set_ylim(0, max(1.0, float(d["P"].loc[t0:t1].max()) * 1.15))
    axT.axhline(0, color="0.45", lw=0.5, ls=":")
    axT.plot(d["T"].index, d["T"].values, color="k", lw=0.9)
    axT.plot(d["Tw"].index, d["Tw"].values, color="k", lw=0.9, ls=(0, (3, 1.5)))
    axS.step(d["SD"].index, d["SD"].values, where="pre", color=SNOW, lw=1.1)
    axS.set_ylim(0, max(3.0, float(d["SD"].max() if len(d["SD"]) else 0) * 1.3))
    axS.spines["right"].set_visible(True)
    axS.set_ylabel("Depth (cm)", color=SNOW)
    traces = {}
    for b in BANDS:
        for i in (1, 0):
            key, ln = (b, i), LINKS[(b, i)]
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
        check("A3", f"{ev}: min relative RSS {b} {LINKS[(b, i)][0]}/{LINKS[(b, i)][1][-1]}", round(float(r.min()), 1), unit="dB")
    # the paper (abstract, Sec 5.2): V-band fades of 10 to over 20 dB in wet / mixed snow, minimal in cold dry snow.
    # Checked per precipitation type with the METAR-derived spans (d["spans"], ET). The paper's hand-set spans start
    # the Jan mixed phase at 10:00 ET; METAR reports freezing rain and ice pellets from 13:10 UTC = 08:10 ET.
    # Dry snow = the snow before the first mixed span (the snow after it falls on antennas still wet).
    vh = [r for (b, i), r in traces.items() if b == "V-high"]
    sp_all = [(a, b, k) for a, b, k in d["spans"] if b > t0 and a < t1]
    for kind in ("snow", "mixed"):
        sp = [(a, b) for a, b, k in sp_all if k == kind]
        if ev == "jan" and kind == "snow":      # clip at the first METAR report of mixed precipitation (exact time)
            m_ = load.metar(load.et_to_utc(t0), load.et_to_utc(t1))
            mx = m_[m_.present_weather.map(metar_type) == "mixed"].time
            mix0 = load.to_et(pd.Series(0, index=[mx.min()])).index[0] if len(mx) else t1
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
    check("A3", f"{ev}: ASOS mean T range", f"{d['T'].loc[t0:t1].min():.1f} to {d['T'].loc[t0:t1].max():.1f}", unit="°C")
    return d


def fig11():
    """Saves figures/fig11_multiband.{png,pdf}; prints METAR spans next to the paper's and the series the record lacks."""
    OUT.mkdir(exist_ok=True)
    fig = plt.figure(figsize=(14, 6.0))
    D = {}
    for j, ev in enumerate(("jan", "feb")):
        D[ev] = draw(ev, fig, 0.06 + j * 0.47, 0.38, left=(j == 0))
    h = ([Line2D([], [], color="#555555", label="ASOS precip."), Line2D([], [], color="k", label="$T$"),
          Line2D([], [], color="k", ls=(0, (3, 1.5)), label="$T_w$"), Line2D([], [], color=SNOW, label="Snow depth (GHCN)")]
         + [Patch(facecolor=SHADE[k], label=f"{k.capitalize()} (METAR)") for k in ("snow", "mixed", "rain")])
    fig.legend(handles=h, loc="upper center", ncol=7, bbox_to_anchor=(0.5, 1.0))
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"fig11_multiband.{ext}", dpi=200, bbox_inches="tight")
    print("\nPrecipitation-type spans (ET): derived from METAR here | read off the paper figure")
    for ev in EV:
        print(f"  {ev}:")
        here = [f"{a:%d %H:%M}-{b:%H:%M} {k}" for a, b, k in D[ev]["spans"]
                if b > pd.Timestamp(EV[ev]["win"][0]) and a < pd.Timestamp(EV[ev]["win"][1])]
        paper = [f"{pd.Timestamp(a):%d %H:%M}-{pd.Timestamp(b):%H:%M} {k}" for a, b, k in EV[ev]["paper_spans"]]
        for k in range(max(len(here), len(paper))):
            print(f"    {here[k] if k < len(here) else '':28s} | {paper[k] if k < len(paper) else ''}")
    print("\nSeries the paper's Fig 11 uses that the record lacks:")
    for m in MISSING:
        print("  -", m)
    return fig
