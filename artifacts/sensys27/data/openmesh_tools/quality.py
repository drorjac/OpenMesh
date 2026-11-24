"""Data quality of the links, from the hourly summary (`om.hourly()`): coverage, outages, levels, anomalies, and the
signatures of rain and of the day."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from . import io
from .plots import _order
from .style import BAND_COLOR, BANDS

ERA_END = io.ERA_END


def _band(meta):
    return meta.set_index("cml_id").band


def _level(H, sub="sublink_1"):
    """time x cml_id: hourly median of each path's highest-frequency radio; "sublink_1" = site_0 -> site_1,
    "sublink_2" = the other way (io.top_sublink: sublink_3 / 4 on the 8 paths where 2.1 added a 60 GHz radio)."""
    return io.select_top(H["median"], reverse=sub == "sublink_2").to_pandas().T


def _rain_hourly():
    return io.asos().rainfall_amount.resample(time="1h").sum(min_count=50).to_pandas().T


def _dry(rain, near, cols, index, hours=3):
    """True where the nearest airport gauge has a value and no precipitation within +- `hours` of the hour."""
    out = {}
    for c in cols:
        r = rain[near[c]].reindex(index)
        out[c] = r.rolling(2 * hours + 1, center=True, min_periods=1).max().eq(0) & r.notna()
    return pd.DataFrame(out)

def _startup(has, gap=6, hours=3):
    """True in the first `hours` hours after a path starts reporting or comes back after `gap` hours or more without
    a value: the first reports after a (re)start can be far off the path's level."""
    start = has & (has.shift(1, fill_value=False).astype(int).rolling(gap, min_periods=1).sum() == 0)
    return start.astype(int).rolling(hours, min_periods=1).max().astype(bool)


def _nearest(meta):
    st = io.asos_stations()
    from .analysis import nearest
    return {r.cml_id: nearest(st, (r.site_0_lat + r.site_1_lat) / 2, (r.site_0_lon + r.site_1_lon) / 2).index[0]
            for r in meta.itertuples()}


def coverage(H, meta):
    """Share of hours with a value, per path and day (V60 on top)."""
    band = _band(meta)
    D = (io.select_top(H["n"]) > 0).to_pandas().T.resample("1D").mean()[_order(meta)]
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.imshow(D.T.values, aspect="auto", cmap="Blues", vmin=0, vmax=1, interpolation="nearest")
    ticks = np.arange(0, len(D), 60)
    ax.set_xticks(ticks); ax.set_xticklabels([f"{D.index[i]:%Y-%m}" for i in ticks], rotation=90)
    pos = np.cumsum([0] + [int((band == b).sum()) for b in ["V60", "K24", "C5"]])
    ax.set_yticks((pos[:-1] + pos[1:]) / 2); ax.set_yticklabels(["V60", "K24", "C5"])
    for y in pos[1:-1]:
        ax.axhline(y - 0.5, color="k", lw=1)
    ax.set_title("Share of hours with a value, per path and day"); ax.grid(False)
    plt.tight_layout(); plt.show()


def outages(H, top=8):
    """Network-wide outages: runs of days on which fewer than 10 % of the paths report."""
    n = io.select_top(H["n"]) > 0
    rep = int(n.any("time").sum())
    day = n.to_pandas().T.resample("1D").max().sum(axis=1)
    low = day < 0.1 * rep
    runs = (low != low.shift()).cumsum()[low]
    out = pd.DataFrame([dict(start=g.index[0].date(), end=g.index[-1].date(), days=len(g))
                        for _, g in low[low].groupby(runs)])
    return out.sort_values("days", ascending=False).head(top).reset_index(drop=True)


def levels(H, meta):
    """Hourly median level per band: histogram and a summary row per band."""
    band, L1, L2 = _band(meta), _level(H, "sublink_1"), _level(H, "sublink_2")
    fig, axes = plt.subplots(1, 3, figsize=(15, 3.2))
    rows = []
    for ax, b in zip(axes, ["V60", "K24", "C5"]):
        c = list(band[band == b].index)
        v = pd.concat([L1[c], L2[c]]).values.ravel(); v = v[np.isfinite(v)]
        ax.hist(v, bins=np.arange(-100, -15, 1), color=BAND_COLOR[b])
        ax.set_title(f"{b}: hourly median level"); ax.set_xlabel("dBm")
        rows.append(dict(band=b, hours=len(v), p01=np.percentile(v, 1), median=np.median(v), p99=np.percentile(v, 99)))
    plt.tight_layout(); plt.show()
    return pd.DataFrame(rows).set_index("band").round(1)


SPARSE = (pd.Timestamp("2024-07-15"), ERA_END.normalize())               # about one hour a day kept by the network


def _steps(L1, band, db=6):
    """The largest step per path between the 7-day medians before and after a day, at least `db`. The windows stay
    inside one sampling period, so a change of sampling or of variable (rsl -> rsl_avg) is not taken for a step.
    The 7-day medians give the same size on several days around a step; of these, `day` is the first day of the new
    level: the next day with data after the largest change of the daily median within a week of these days."""
    dm = L1.resample("1D").median()
    edges = [dm.index[0], *SPARSE, dm.index[-1] + pd.Timedelta("1D")]
    step = []
    for a, b in zip(edges[:-1], edges[1:]):
        d = dm[(dm.index >= a) & (dm.index < b)]
        before = d.rolling(7, min_periods=4).median()
        after = d[::-1].rolling(7, min_periods=4).median()[::-1].shift(-1)
        step.append(after - before)
    step = pd.concat(step)
    rows = []
    for c in step.columns:
        s_ = step[c].abs()
        top = s_.max()
        if not top >= db:
            continue
        tied = s_.index[s_ >= top - 0.01]                 # the plateau of equal size
        v = dm[c].dropna()                                # days with data; a gap is skipped
        nxt = pd.Series(v.index, index=v.index).shift(-1)
        jump = (v.shift(-1) - v).abs()
        jump = jump[(jump.index >= tied[0] - pd.Timedelta("7D")) & (jump.index <= tied[-1] + pd.Timedelta("7D"))]
        jump = jump.dropna()
        d0 = jump.idxmax() if len(jump) else tied[0]      # the largest change from a day to the next day with data
        rows.append(dict(day=nxt.get(d0, d0 + pd.Timedelta("1D")), cml_id=c, db=float(top), band=band.get(c),
                         signed_db=float(step.at[tied[0], c])))
    ev = pd.DataFrame(rows, columns=["day", "cml_id", "db", "band", "signed_db"])
    return ev.sort_values(["db", "cml_id"], ascending=[False, True], kind="stable").reset_index(drop=True)


def frozen_runs(H, meta, hours=48):
    """Runs of `hours` or more in which the level (highest-frequency radio, site_0 -> site_1) repeats one value: the
    hourly min equals the max and the hourly median does not change. One row per run, longest first; `hours` counts
    hours with a value, `other_direction_reporting_h` those of the other direction in the same span;
    `other_direction_in_file` is False where that direction is left out of the record (no response to rain, or under
    30 days of data), so it reports nothing."""
    band, L1, L2 = _band(meta), _level(H, "sublink_1"), _level(H, "sublink_2")
    mn, mx = io.select_top(H["min"]).to_pandas().T, io.select_top(H["max"]).to_pandas().T
    sm = io.sublink_meta()
    present = set(zip(sm.cml_id.astype(str), sm.sublink_id.astype(str)))
    rev = io.top_sublink(reverse=True)
    rows = []
    for c in L1.columns:
        s = L1[c].dropna()
        flat = (mn[c].reindex(s.index) == mx[c].reindex(s.index)) & (s.diff() == 0)
        g = (flat != flat.shift()).cumsum()[flat]
        for _, r in flat[flat].groupby(g):
            if len(r) >= hours:
                rows.append(dict(cml_id=c, band=band.get(c), start=r.index[0], end=r.index[-1], hours=len(r),
                                 level_dbm=float(s.loc[r.index[0]]),
                                 other_direction_reporting_h=int(L2[c].loc[r.index[0]:r.index[-1]].notna().sum()),
                                 other_direction_in_file=(c, str(rev.sel(cml_id=c).values)) in present))
    cols = ["cml_id", "band", "start", "end", "hours", "level_dbm", "other_direction_reporting_h",
            "other_direction_in_file"]
    return pd.DataFrame(rows, columns=cols).sort_values("hours", ascending=False).reset_index(drop=True)


def frozen_example(H, meta, runs, days=4):
    """The longest frozen run: hourly median of both directions, `days` before and after, the run shaded."""
    r = runs.iloc[0]
    L1, L2 = _level(H, "sublink_1"), _level(H, "sublink_2")
    w = slice(r.start - pd.Timedelta(days=days), r.end + pd.Timedelta(days=days))
    fig, ax = plt.subplots(figsize=(15, 3.5))
    ax.plot(L1[r.cml_id].loc[w], lw=0.8, label="site_0 -> site_1")
    ax.plot(L2[r.cml_id].loc[w], lw=0.8, label="site_1 -> site_0")
    ax.axvspan(r.start, r.end, color="0.85", lw=0, zorder=0, label="frozen")
    ax.set_ylabel("level (dBm)"); ax.legend(fontsize=8)
    ax.set_title(f"cml {r.cml_id} ({r.band}): {r.level_dbm:.0f} dBm for {r.hours} h, "
                 f"{r.start:%Y-%m-%d} to {r.end:%Y-%m-%d}", fontsize=9)
    plt.tight_layout(); plt.show()

def anomalies(H, meta):
    """One row per check: what is checked and how much of it the record has (paths and count).
    Also returns the level steps, one row per path."""
    band, L1, L2 = _band(meta), _level(H, "sublink_1"), _level(H, "sublink_2")
    rain, near = _rain_hourly(), _nearest(meta)
    mn, mx = io.select_top(H["min"]).to_pandas().T, io.select_top(H["max"]).to_pandas().T
    runs = frozen_runs(H, meta)
    stuck, stuck_paths = len(runs), set(runs.cml_id)
    steps = _steps(L1, band)
    rng = (mx - mn).loc[:ERA_END]
    big = rng >= 20
    dry0 = _dry(rain, near, rng.columns, rng.index)
    dry = dry0 & ~_startup(mn.notna()).loc[rng.index]
    big_dry = big & dry
    n_big = int(big_dry.values.sum())
    asym = (L1.median() - L2.median()).abs()
    below = int(H["n_max_below"].sum()); nmax = int(H["n_max"].sum())
    rows = [
        ("frozen value", "the level repeats one value for 48 h or more",
         len(stuck_paths), f"{stuck} runs", f"other direction silent in {int(((runs.other_direction_reporting_h == 0) & runs.other_direction_in_file).sum())}, "
         f"left out of the record in {int((~runs.other_direction_in_file).sum())}; runs proven stuck are already NaN"),
        ("level step", "the 7-day median changes by 6 dB or more",
         len(steps), f"{len(steps)} steps", "one per path: its largest"),
        ("fast swing", "20 dB or more between min and max within one dry hour (not in the first 3 h after a start "
         "or a gap of 6 h)",
         int(big_dry.any().sum()), f"{n_big} hours", ", ".join(
             f"{b} {int(big_dry[ids].values.sum())} h" for b in BANDS
             for ids in [[c for c in big.columns if band.get(c) == b]])
         + f"; {int((big & ~dry0).values.sum())} h near rain not counted"),
        ("directions differ", "the medians of the two directions differ by 10 dB or more",
         int((asym >= 10).sum()), "-", "-"),
        ("rsl_max below level", "the maximum is lower than the level at the same stamp",
         "-", f"{below:,} minutes", f"{below / max(1, nmax):.4%} of all rsl_max"),
    ]
    out = pd.DataFrame(rows, columns=["check", "what is checked", "paths", "count", "note"])
    return out.set_index("check"), steps


def step_examples(H, meta, steps, n=4):
    """The largest level steps: daily median of both directions, the step marked; grey: about one hour a day kept."""
    L1, L2 = _level(H, "sublink_1"), _level(H, "sublink_2")
    fig, axes = plt.subplots(2, 2, figsize=(15, 5.5), sharex=True)
    for ax, r in zip(axes.ravel(), steps.head(n).itertuples()):
        ax.plot(L1[r.cml_id].resample("1D").median(), lw=0.8, label="sublink_1")
        ax.plot(L2[r.cml_id].resample("1D").median(), lw=0.8, label="sublink_2")
        ax.axvspan(*SPARSE, color="0.85", lw=0, zorder=0, label="about one hour a day kept")
        ax.axvline(r.day, color="r", ls="--", lw=1)
        ax.set_title(f"cml {r.cml_id} ({r.band}): {r.signed_db:+.0f} dB on {r.day:%Y-%m-%d}", fontsize=9)
    axes[0, 0].legend(fontsize=8); plt.tight_layout(); plt.show()


def swing_examples(H, meta, hours=18):
    """The largest one-hour swing (max - min) on a dry hour, at 60 GHz and at 5 GHz: the hourly range (shaded) and
    median, and the rain at the nearest airport gauge (none near the swing, by the definition of dry)."""
    band, rain, near = _band(meta), _rain_hourly(), _nearest(meta)
    mn, mx = io.select_top(H["min"]).to_pandas().T, io.select_top(H["max"]).to_pandas().T
    md = _level(H, "sublink_1")
    rng = (mx - mn).loc[:ERA_END]
    dry = _dry(rain, near, rng.columns, rng.index) & ~_startup(mn.notna()).loc[rng.index]
    x = rng.where(dry)
    fig, axes = plt.subplots(1, 2, figsize=(15, 3.8))
    for ax, b in zip(axes, ["V60", "C5"]):
        cols = [c for c in x.columns if band.get(c) == b]
        c = x[cols].max().idxmax(); t = x[c].idxmax(); db = x[c].max()
        w = slice(t - pd.Timedelta(hours=hours), t + pd.Timedelta(hours=hours))
        ax.fill_between(mn.loc[w].index, mn[c].loc[w], mx[c].loc[w], color=BAND_COLOR[b], alpha=0.3, lw=0,
                        label="hourly min to max")
        ax.plot(md[c].loc[w], color=BAND_COLOR[b], lw=1, label="hourly median")
        ax.set_ylabel("level (dBm)")
        a2 = ax.twinx(); g = rain[near[c]].loc[w]
        a2.bar(g.index, g.values, width=1 / 24, color="0.6", alpha=0.5, zorder=0)
        a2.set_ylabel(f"rain at {near[c]} (mm/h)"); a2.set_ylim(0, max(5, float(g.max() or 0) * 1.2))
        ax.set_zorder(a2.get_zorder() + 1); ax.patch.set_visible(False)
        ax.set_title(f"{b} · cml {c}: {db:.0f} dB within one dry hour, {t:%Y-%m-%d %H}h", fontsize=9)
        ax.legend(fontsize=8, loc="lower left")
    plt.tight_layout(); plt.show()

def rain_signature(H, meta):
    """Median attenuation (7-day running median minus the hourly level) against the hourly rain at the nearest gauge,
    per band; and one storm in the three bands."""
    band, L1 = _band(meta), _level(H, "sublink_1")
    rain, near = _rain_hourly(), _nearest(meta)
    att = L1.rolling(24 * 7, center=True, min_periods=48).median() - L1
    bins, labels = [-0.01, 0.0, 0.5, 2, 5, 10, 100], ["0", "0–0.5", "0.5–2", "2–5", "5–10", ">10"]
    rows = []
    for c in att.columns:
        k = pd.cut(rain[near[c]].reindex(att.index), bins, labels=labels)
        rows.append(att[c].groupby(k, observed=True).median().rename(c))
    A = pd.DataFrame(rows)
    curve = A.groupby(A.index.map(band))[labels].median().reindex(["V60", "K24", "C5"])
    lga = rain["LGA"].loc[:ERA_END]
    t = lga.idxmax(); w = slice(t - pd.Timedelta("18h"), t + pd.Timedelta("18h"))
    fig, (a0, a1) = plt.subplots(1, 2, figsize=(16, 4), gridspec_kw=dict(width_ratios=[1, 2]))
    for b, r in curve.iterrows():
        a0.plot(labels, r.values, marker="o", color=BAND_COLOR[b], label=b)
    a0.set_xlabel("rain in the hour at the nearest gauge (mm)"); a0.set_ylabel("median attenuation (dB)")
    a0.legend(); a0.set_title("Rain signature by band")
    order = _order(meta)
    for b in ["V60", "K24", "C5"]:
        c = [x for x in order if band[x] == b and near[x] == "LGA"] or [x for x in order if band[x] == b]
        best = max(c, key=lambda x: L1[x].loc[w].notna().sum())
        a1.plot(att[best].loc[w], color=BAND_COLOR[b], label=f"{b} · cml {best}")
    a2 = a1.twinx(); a2.bar(lga.loc[w].index, lga.loc[w].values, width=1 / 24, color="0.8", zorder=0)
    a2.set_ylabel("LaGuardia rain (mm/h)"); a1.set_zorder(a2.get_zorder() + 1); a1.patch.set_visible(False)
    a1.set_ylabel("attenuation (dB)"); a1.legend(fontsize=8); a1.set_title(f"The storm of {t:%Y-%m-%d} in three bands")
    plt.tight_layout(); plt.show()
    return curve.round(2)


def daily_cycle(H, meta):
    """Mean level by hour of day on dry days, relative to the day's mean, per band."""
    band, L1 = _band(meta), _level(H, "sublink_1")
    rain, near = _rain_hourly(), _nearest(meta)
    rows = []
    for c in L1.columns:
        s = L1[c].loc[:ERA_END].dropna()
        if len(s) < 24 * 30:
            continue
        dry = rain[near[c]].reindex(s.index).fillna(0).groupby(s.index.date).transform("sum") == 0
        s = s[dry.values]
        a = s - s.groupby(s.index.date).transform("mean")
        rows.append(a.groupby(a.index.hour).mean().rename(c))
    DC = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(8, 3.5))
    for b, r in DC.groupby(DC.index.map(band)).median().reindex(["V60", "K24", "C5"]).iterrows():
        ax.plot(r.index, r.values, marker="o", ms=3, color=BAND_COLOR[b], label=b)
    ax.set_xlabel("hour of day (UTC)"); ax.set_ylabel("dB"); ax.legend(); ax.set_title("Daily cycle on dry days")
    plt.tight_layout(); plt.show()
