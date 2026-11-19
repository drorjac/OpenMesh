"""A4: Fig 12, the dual-band path cml 173 (CCNY <-> Sugar Hill, 1855.8 m), and more dual-band events.

5.6 GHz: the record (cml 173, 5.56 GHz). ~66 GHz: data/additional/ (65.88 GHz; missing from 2.0.0).
Relative RSS = 15-min mean level - constant reference (dBm), as in the paper. Precipitation: mean of the ASOS 1-min
rates at NYC (Central Park), LGA and JFK, 30-min mean. The paper's Fig 12 also draws NYS Mesonet and PWS rates;
neither is in the record, so they are left out here.

Beyond the paper: events() scans every ASOS precipitation event of the period both radios cover (Oct 2023 to Apr 2026)
and measures each radio's drop against its own 6-h pre-event baseline; gallery() draws the strongest rain and
snow / mixed events in the layout of Fig 12.
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.lines import Line2D

from . import OUT, load
from .results import check

COLS = dict(c="#5dabe2", v="#9e3637", asos="#6e6e6e")      # as the paper: 5.6 GHz, ~66 GHz, ASOS
CML = "173"
# 5.6 GHz direction per event: the record's sublink whose values equal the internal main_1to0 (rain) / main_0to1
# (snow) series used for the paper (checked value by value: 100 % equal). sublink_1 = A (CCNY -> Sugar Hill).
EV = {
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
    s = load.level(cml, sub, a, b)
    return s if sub == "sublink_4" else s.resample("15min").mean()   # the additional series is already 15-min


def data(ev):
    """The event's series in ET: c, v (relative RSS, dB) and asos (mm/h, 30-min mean)."""
    e = EV[ev]
    a = load.et_to_utc(e["x0"]) - pd.Timedelta("2h")
    b = load.et_to_utc(e["x1"]) + pd.Timedelta("2h")
    c = _l15(CML, e["c_sub"], a, b) - e["ref_c"]
    v = load.vband(a, b) - e["ref_v"]
    p = load.asos_rate(a, b).resample("30min").mean()
    return {k: load.to_et(s) for k, s in dict(c=c, v=v, asos=p).items()}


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
            Line2D([], [], color=COLS["v"], lw=1.4, label="~66 GHz RSS (data/additional)"),
            Line2D([], [], color=COLS["asos"], lw=1.4, label="ASOS (NYC, LGA, JFK)")]


def fig12():
    """Fig 12 (b) rain and (c) snow, with the paper's minima checked. Saves figures/fig12_dualband.{png,pdf}."""
    OUT.mkdir(exist_ok=True)
    fig = plt.figure(figsize=(10, 3.4))
    for j, ev in enumerate(("rain", "snow")):
        e, d = EV[ev], data(ev)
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
        fig.savefig(OUT / f"fig12_dualband.{ext}", dpi=200, bbox_inches="tight")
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


def events(wet=0.2, merge="3h", min_total=4.0, min_cover=0.6, pre="6h", post="3h"):
    """Every ASOS precipitation event of the period both radios cover, with each radio's drop.

    An event: 30-min ASOS mean rate (NYC, LGA, JFK) >= `wet` mm/h, wet spells less than `merge` apart joined,
    total >= `min_total` mm. Kept when both radios report in >= `min_cover` of its hours and in the `pre` window.
    Drop = min over [onset, end + post] of the 15-min level minus the median of the `pre` hours before onset.
    5.6 GHz is sublink_2, the same direction as the ~66 GHz radio (Sugar Hill -> CCNY).
    Phase: share of rain / snow / mix+ice among the precipitating ASOS present-weather minutes (>= 60 % names it).
    """
    a, b = BOTH
    r = load.asos_rate(a, b).resample("30min").mean()
    cat = load.asos_frame(a, b, ("NYC", "LGA", "JFK"), "precip_category")
    c = load.level(CML, "sublink_2", a, b).resample("15min").mean()
    v = load.vband(a, b)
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
        rows.append(dict(start_et=load.to_et(pd.Series(0, index=[s0])).index[0],
                         end_et=load.to_et(pd.Series(0, index=[s1])).index[0], start_utc=s0, end_utc=s1,
                         phase=ph, phase_share=round(share, 2), hours=(s1 - s0) / pd.Timedelta("1h"),
                         asos_total_mm=round(total, 1), asos_peak_mmh=round(float(r.loc[s0:s1].max()), 2),
                         drop_66ghz_db=round(float(dv.min()), 1), drop_5p6ghz_db=round(float(dc.min()), 1),
                         cover_66ghz=round(cv, 2), cover_5p6ghz=round(cc, 2),
                         samples_per_h_66ghz=round(load.vband(s0, s1).count() / max((s1 - s0) / pd.Timedelta("1h"), 1), 1)))
    df = pd.DataFrame(rows)
    df["ratio_66_over_5p6"] = (df.drop_66ghz_db / df.drop_5p6ghz_db.where(df.drop_5p6ghz_db < -0.5)).round(1)
    for ev, e in EV.items():                    # flag the paper's two events
        x0, x1 = load.et_to_utc(e["x0"]), load.et_to_utc(e["x1"])
        df.loc[(df.start_utc < x1) & (df.end_utc > x0), "paper_fig12"] = ev
    OUT.mkdir(exist_ok=True)
    df.drop(columns=["start_utc", "end_utc"]).to_csv(OUT / "dualband_events.csv", index=False)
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
        c = load.level(CML, "sublink_2", base0 - pd.Timedelta("1h"), b).resample("15min").mean()
        v = load.vband(base0 - pd.Timedelta("1h"), b)
        d = dict(c=load.to_et(c - c.loc[base0:e.start_utc].median()),
                 v=load.to_et(v - v.loc[base0:e.start_utc].median()),
                 asos=load.to_et(load.asos_rate(a, b).resample("30min").mean()))
        x0, x1 = load.to_et(pd.Series(0, index=[a, b])).index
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
        fig.savefig(OUT / f"dualband_gallery.{ext}", dpi=170, bbox_inches="tight")
    cols = ["start_et", "phase", "hours", "asos_total_mm", "asos_peak_mmh", "drop_66ghz_db", "drop_5p6ghz_db",
            "ratio_66_over_5p6", "samples_per_h_66ghz", "paper_fig12"]
    return fig, sel[cols]
