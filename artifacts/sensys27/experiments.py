"""Sec 4, controlled experiments in the COSMOS testbed, from the COSMOS record (Zenodo, by DOI).

First version, following the record's load_dataset.ipynb (file reading, plot layout); to be reviewed or replaced by
the experiment team's pull request.

    E1  Fig 5b   sub-6 GHz, Sandbox-1: RSS vs distance, clear vs snow-covered radome     Datasets/sub6_control.csv
    E2  Fig 7    5.87 GHz, NYC, storm of 22-23 Feb 2026: RSS by storm phase + a normal day
                                                     Datasets/COSMOS_sub6_storm_02-22-2026.csv, ..._baseline_04-06-2026.csv
    E3  Fig 8    28 GHz PAAM, Sandbox-1: snow and water in a bin in front of the Tx    Datasets/paam_control.csv
    E4  Fig 9b   60 GHz Terragraph, NYC, 22-23 Feb 2026: peak RSS as snow builds up     Datasets/terragraph_storm.csv

Fig 7b of the paper draws the snowfall rate derived from NYS Mesonet snow depth, which is not public. E2 draws the
ASOS precipitation rate and the METAR precipitation type instead, from the OpenMesh record (the second Zenodo record).
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from scipy.stats import ks_2samp

from common import DATA, FIG, check, fetch

D = None                      # the unpacked COSMOS_Dataset folder, set by setup()
TZ = "America/New_York"


def setup():
    global D
    D = fetch("cosmos")
    return D


def _csv(name, **kw):
    if D is None:
        setup()
    return pd.read_csv(D / "Datasets" / name, **kw)


def _save(fig, name):
    FIG.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=200, bbox_inches="tight")


def photos(names, titles, width=12):
    """Setup photos from the record's Images/ folder, side by side (downsampled for display)."""
    if D is None:
        setup()
    fig, axs = plt.subplots(1, len(names), figsize=(width, width / len(names) * 0.8))
    for ax, n, t in zip(np.atleast_1d(axs), names, titles):
        im = plt.imread(D / "Images" / n)
        step = max(1, im.shape[1] // 900)
        ax.imshow(im[::step, ::step])
        ax.set_title(t, fontsize=9)
        ax.axis("off")
    return fig


# ------------------------------------------------------------------------------------------------- E1, Fig 5b

def e1_sub6_sandbox():
    """Fig 5b: RSS over distance, clear vs snow-covered radome (5.2 GHz CW). Paper: 1.6 dB on average, up to 2.5 dB."""
    s = _csv("sub6_control.csv")
    d = s["Distance (m)"]
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for k, c in (("Clear", "tab:blue"), ("Snow", "tab:orange")):
        lo, hi = s[f"{k} Avg (dBm)"] - s[f"{k} Min (dBm)"], s[f"{k} Max (dBm)"] - s[f"{k} Avg (dBm)"]
        ax.errorbar(d, s[f"{k} Avg (dBm)"], yerr=[lo, hi], color=c, lw=2, marker="o", ms=4, capsize=3,
                    label=f"{k.lower()} radome" if k == "Clear" else "snow-covered radome")
    ax.set_xlabel("Distance (m)"); ax.set_ylabel("RSS (dBm)"); ax.grid(alpha=.4); ax.legend()
    ax.set_title("E1 (Fig 5b): sub-6 GHz, Sandbox-1", loc="left", fontsize=10)
    att = s["Clear Avg (dBm)"] - s["Snow Avg (dBm)"]
    check("E1", "mean snow attenuation over the 6 distances", round(float(att.mean()), 2), 1.6, 0.05, "dB")
    check("E1", "max snow attenuation", float(att.max()), 2.5, 0, "dB")
    check("E1", "distances with lower RSS under snow", int((att > 0).sum()), 6, 0)
    _save(fig, "sub6_radome_snow")
    return s


# -------------------------------------------------------------------------------------------------- E2, Fig 7

# Phases as in the paper: pre-storm = before the first nonzero snowfall rate, post-storm = after the last one (the paper
# takes both from NYS Mesonet snow depth). These two instants reproduce the paper's sample counts exactly.
STORM = ("2026-02-22 16:00:00", "2026-02-23 21:00:00")      # UTC
PAPER_E2 = dict(n_pre=480, n_storm=3473, n_post=179, n_base=1921,
                base_mean=-62.25, base_var=1.22, base_range=5.5, storm_mean=-62.81, storm_var=4.28, storm_range=9.3,
                pre_range=2.6, post_minus_base=-2.6, ks=0.18)        # camera-ready text, Sec 4 (Fig 7a)


def e2_phases():
    """The four series of Fig 7a: pre-storm, storm, post-storm (22-23 Feb 2026) and the normal day (6 Apr 2026)."""
    a = _csv("COSMOS_sub6_storm_02-22-2026.csv", index_col="Time (UTC)", parse_dates=True)["RSS (dB)"]
    b = _csv("COSMOS_sub6_baseline_04-06-2026.csv", index_col="Time (UTC)", parse_dates=True)["RSS (dB)"]
    s0, s1 = pd.Timestamp(STORM[0]), pd.Timestamp(STORM[1])
    return dict(pre=a[a.index < s0], storm=a[(a.index >= s0) & (a.index <= s1)], post=a[a.index > s1], baseline=b)


def _p_range(x):
    return float(x.quantile(0.99) - x.quantile(0.01))


def e2_cdf():
    """Fig 7a: CDF of RSS per phase, the phase statistics and the KS test baseline vs storm."""
    ph = e2_phases()
    P = PAPER_E2
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    col = dict(pre="tab:blue", storm="tab:orange", post="tab:green", baseline="k")
    for k, x in ph.items():
        ax.ecdf(x, color=col[k], lw=2, label={"pre": "pre-storm", "post": "post-storm", "baseline": "normal day"}.get(k, k))
    ax.set_xlabel("RSS (dBm)"); ax.set_ylabel("CDF"); ax.grid(alpha=.4); ax.legend(loc="upper left")
    ax.set_title("E2 (Fig 7a): 5.87 GHz, COSMOS NYC", loc="left", fontsize=10)
    for k in ("pre", "storm", "post", "baseline"):
        check("E2", f"samples, {k}", int(len(ph[k])), P[f"n_{'base' if k == 'baseline' else k}"], 0)
    b, s = ph["baseline"], ph["storm"]
    check("E2", "normal day: mean", round(float(b.mean()), 2), P["base_mean"], 0.05, "dBm")
    check("E2", "normal day: variance", round(float(b.var()), 2), P["base_var"], 0.05, "dB^2")
    check("E2", "normal day: 1st-99th percentile range", round(_p_range(b), 2), P["base_range"], 0.1, "dB")
    check("E2", "storm: mean", round(float(s.mean()), 2), P["storm_mean"], 0.05, "dBm")
    check("E2", "storm: variance", round(float(s.var()), 2), P["storm_var"], 0.05, "dB^2")
    check("E2", "storm: 1st-99th percentile range", round(_p_range(s), 2), P["storm_range"], 0.1, "dB")
    check("E2", "pre-storm: 1st-99th percentile range", round(_p_range(ph["pre"]), 2), P["pre_range"], 0.1, "dB")
    check("E2", "post-storm mean minus normal-day mean", round(float(ph["post"].mean() - b.mean()), 2),
          P["post_minus_base"], 0.05, "dB")
    ks = ks_2samp(b, s)
    check("E2", "KS statistic, normal day vs storm", round(float(ks.statistic), 3), P["ks"], 0.005)
    check("E2", "KS p-value < 1e-4", bool(ks.pvalue < 1e-4), True)
    _save(fig, "sub6_snowstorm_cdf")
    tab = pd.DataFrame({k: dict(samples=len(x), hours=(x.index[-1] - x.index[0]) / pd.Timedelta("1h"), mean=x.mean(),
                                var=x.var(), p1_p99=_p_range(x)) for k, x in ph.items()}).T
    return tab.round(2)


def _to_et(s):
    """UTC-naive index -> ET-naive index (America/New_York)."""
    s = s.copy()
    s.index = pd.DatetimeIndex(s.index).tz_localize("UTC").tz_convert("America/New_York").tz_localize(None)
    return s


def e2_timeseries():
    """Fig 7b (substitute): RSS over the storm with the ASOS precipitation rate and METAR precipitation type.

    The ASOS 1-min precipitation (NYC, LGA, JFK) and the METAR reports of the storm window come from two small extracts of
    the OpenMesh v2.1.0 record in data/ (no download). The paper's snowfall rate comes from NYS Mesonet snow depth (not
    public); the ASOS rate here is liquid equivalent from heated gauges, so it is a different quantity."""
    from openmesh import metar_type
    a = _csv("COSMOS_sub6_storm_02-22-2026.csv", index_col="Time (UTC)", parse_dates=True)["RSS (dB)"]
    g = pd.read_csv(DATA / "weather" / "asos_1min_2026-02-22.csv", index_col="time", parse_dates=True)
    r = (g * 60.0).mean(axis=1).resample("30min").mean()
    m = pd.read_csv(DATA / "weather" / "metar_2026-02-22.csv", parse_dates=["time"])
    m["kind"] = m.present_weather.map(metar_type)
    hourly = m.dropna(subset=["kind"]).groupby(m.time.dt.floor("h")).kind.agg(lambda k: k.value_counts().index[0])
    et = _to_et
    rss = et(a.resample("10min").median())
    fig, (axp, ax) = plt.subplots(2, 1, figsize=(9, 4.2), sharex=True, gridspec_kw=dict(height_ratios=[1, 2]))
    shade = {"snow": "#d4e8fb", "mixed": "#e2e2e2", "rain": "#eadff3"}
    for t, k in et(hourly).items():
        for axx in (axp, ax):
            axx.axvspan(t, t + pd.Timedelta("1h"), color=shade[k], lw=0, zorder=0)
    rp = et(r)
    axp.plot(rp.index, rp.values, color="0.3", lw=1.2)
    axp.set_ylabel("ASOS\nmm/h")
    ax.plot(rss.index, rss.values, color="tab:blue", lw=1)
    for t in STORM:
        ax.axvline(_to_et(pd.Series(0, index=[pd.Timestamp(t)])).index[0], color="k", ls="--", lw=1)
    ax.set_ylabel("RSS (dB), 10-min median"); ax.set_xlabel("Time (ET)")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 6)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d\n%H:%M"))
    for axx in (axp, ax):
        axx.grid(alpha=.4)
    axp.set_title("E2 (Fig 7b, substitute): RSS, ASOS rate, METAR type (blue snow, gray mixed, purple rain); "
                  "dashed = storm phase", loc="left", fontsize=9)
    j = pd.concat([a.resample("30min").mean(), r], axis=1, join="inner").dropna()
    j = j[(j.index >= pd.Timestamp(STORM[0])) & (j.index <= pd.Timestamp(STORM[1]))]
    check("E2", "corr(RSS, ASOS rate), storm, 30-min (paper: -0.32 vs Mesonet)", round(float(j.corr().iloc[0, 1]), 2))
    n_snow = int((hourly == "snow").sum())
    check("E2", "hours with METAR snow during the record", n_snow, unit="h")
    _save(fig, "sub6_snowstorm_timeseries")
    return fig


# -------------------------------------------------------------------------------------------------- E3, Fig 8

PAAM = [("Clear", "clear", "tab:blue", "-"), ("Bin", "empty bin", "k", "-"),
        ("Snow Light", "light snow", "tab:orange", "-"), ("Snow Heavy", "heavy snow", "tab:red", "-"),
        ("Rain Light", "light water", "tab:orange", "--"), ("Rain Heavy", "heavy water", "tab:red", "--")]
NOISE_FLOOR = -71.0


def e3_paam():
    """Fig 8a, 8c: 28 GHz RSS over distance per obstruction, and the mean attenuation of each obstruction.
    Paper: light snow 0.125 dB, light water 5.5 dB, heavy snow and heavy water at the noise floor (at least 10 dB)."""
    p = _csv("paam_control.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.5, 3.3), gridspec_kw=dict(width_ratios=[1.6, 1]))
    for k, lab, c, ls in PAAM:
        a.plot(p["Distance (m)"], p[f"{k} Avg (dBm)"], color=c, ls=ls, lw=2, marker="o", ms=3, label=lab)
    a.axhline(NOISE_FLOOR, color="0.5", ls=":", lw=1.5, label="noise floor")
    a.set_xlabel("Distance (m)"); a.set_ylabel("RSS (dBm)"); a.grid(alpha=.4); a.legend(fontsize=7.5, ncol=2)
    a.set_title("E3 (Fig 8a): 28 GHz PAAM, Sandbox-1", loc="left", fontsize=10)
    att = {lab: float(p[f"{k} Att (dB)"].mean()) for k, lab, _, _ in PAAM[1:]}
    b.bar(range(len(att)), list(att.values()), color=[c for _, _, c, _ in PAAM[1:]],
          hatch=[None, None, None, "//", "//"][:len(att)], edgecolor="w")
    b.set_xticks(range(len(att)), list(att), rotation=30, ha="right")
    b.set_ylabel("Mean attenuation (dB)"); b.grid(axis="y", alpha=.4)
    b.set_title("E3 (Fig 8c)", loc="left", fontsize=10)
    check("E3", "light snow: mean attenuation", round(att["light snow"], 3), 0.125, 0.01, "dB")
    check("E3", "light water: mean attenuation", round(att["light water"], 3), 5.5, 0.01, "dB")
    check("E3", "heavy snow: mean attenuation", round(att["heavy snow"], 3), (">=", 10.0), unit="dB")
    check("E3", "heavy water: mean attenuation", round(att["heavy water"], 3), (">=", 10.0), unit="dB")
    near = lambda k: float((p[f"{k} Avg (dBm)"] - NOISE_FLOOR).max())
    check("E3", "heavy snow: max RSS above the noise floor", near("Snow Heavy"), unit="dB")
    check("E3", "heavy water: max RSS above the noise floor", near("Rain Heavy"), unit="dB")
    _save(fig, "ka28_snow_and_water")
    return pd.Series(att).round(3).rename("mean attenuation (dB)")


# ------------------------------------------------------------------------------------------------- E4, Fig 9b

def e4_terragraph():
    """Fig 9b: peak RSS of the 60 GHz link per measurement; snow cleared from Node 2 before measurement 18.
    Paper: from measurement 0 to 17 a loss of 4.87 dB with Node 1 Tx and 7.35 dB with Node 2 Tx; 18-20 back to start."""
    t = _csv("terragraph_storm.csv")
    n1tx, n2tx = t["Node2 Rx Power (dBm)"], t["Node1 Rx Power (dBm)"]       # Node 2 receives what Node 1 sends
    fig, ax = plt.subplots(figsize=(4.8, 3.2))
    ax.plot(n1tx.index, n1tx, marker="o", ms=4, lw=2, label=r"Node 1 $\rightarrow$ Node 2")
    ax.plot(n2tx.index, n2tx, marker="o", ms=4, lw=2, label=r"Node 2 $\rightarrow$ Node 1")
    ax.axvline(17.5, color="k", ls="--", lw=1.5)
    ax.text(17.6, -67.5, "housing\ncleared", fontsize=8, va="top")
    ax.set_xlabel("Measurement index"); ax.set_ylabel("Peak RSS (dBm)"); ax.set_ylim(-90, -66)
    ax.grid(alpha=.4); ax.legend(loc="lower left", fontsize=8)
    ax.set_title("E4 (Fig 9b): 60 GHz Terragraph, COSMOS NYC", loc="left", fontsize=10)
    check("E4", "loss 0 -> 17, Node 1 Tx", round(float(n1tx[0] - n1tx[17]), 2), 4.87, 0.01, "dB")
    check("E4", "loss 0 -> 17, Node 2 Tx", round(float(n2tx[0] - n2tx[17]), 2), 7.35, 0.01, "dB")
    for lab, x in (("Node 1 Tx", n1tx), ("Node 2 Tx", n2tx)):
        check("E4", f"mean of 18-20 minus measurement 0, {lab}", round(float(x[18:21].mean() - x[0]), 2), unit="dB")
    _save(fig, "v60_snow_accretion")
    return t
