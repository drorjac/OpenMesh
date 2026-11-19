"""A5: post-event attenuation (accretion), the result of Fig 14 (b) and (c), from public data only.

The paper's Fig 14 comes from the classifier pipeline, which uses NYS Mesonet gauges (not public) to time the event
ends. This module rebuilds the same two views from the OpenMesh record alone, with every rule stated here:

Events  ASOS 30-min mean rate (NYC, LGA, JFK) >= 0.2 mm/h, wet spells less than 3 h apart joined, total >= 2 mm,
        at least 1 h long. Type from the ASOS present-weather minutes: rain when >= 80 % of the precipitating minutes
        are rain; snow when >= 60 % are snow, mixed or ice and some are snow (the paper's rule: snow or mixed).
        Wet snow / dry snow split by the event-mean wet-bulb temperature T_w (ASOS, Stull 2011): dry at <= -2 C,
        wet at -2 to 2 C (the paper's split); a "snow" event with T_w above 2 C is dropped.
        t = 0 is the end of the last wet 30-min interval. A link-event is followed until the next event starts
        (at least 6 h later, else the event is dropped) or for 12 h.
Links   every K-band and V-band sublink of 2.0.0 (80) at 10-min medians; kept: the sublinks that faded (90th
        percentile of A during the event >= 2 dB) in at least one rain and one snow event, as the paper's 68.
A       attenuation = median level over the 24 h before the event (>= 30 % valid) minus the level.
        Attenuated: A >= max(2 dB, 3 x the standard deviation of the 24-h baseline) (the paper's rule).
Dry     reference: days whose 12:00 UTC has no ASOS precipitation from 30 h before to 12 h after.

(b) one upper V-band link, record cml 18 sublink_1 (66.96 GHz, 1.3 km, the paper's link): a rain event and the two snow
    events of Fig 11 (15-17 Jan 2024, dry; 12-14 Feb 2024, wet), aligned at the event end.
(c) share of link-events attenuated from 6 h before to 12 h after the end, rain vs snow vs dry (95 % Wilson CI).
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from . import FIG, load
from .results import check

PERIOD = ("2023-10-29", "2026-11-01 23:59")
LINK_B = ("18", "sublink_1", "66.96 GHz, 1.3 km")
SNOW_B = {"dry snow, 15-17 Jan 2024": "2024-01-16 06:00", "wet snow, 12-14 Feb 2024": "2024-02-13 08:00"}  # UTC
STEPS = np.arange(-6 * 6, 12 * 6 + 1)             # 10-min steps from the event end
H = STEPS / 6.0                                    # the same in hours
OFFS = pd.to_timedelta(STEPS * 10, unit="min")
AFFECTED_DB, NOISE_K, RESP_DB = 2.0, 3.0, 2.0
COL = {"rain": "k", "snow": "#1aa7c6", "wet snow": "#7b3fa0", "dry snow": "#1aa7c6", "dry weather": "0.6"}
_cache = {}


def _wilson(k, n, z=1.96):
    n = np.asarray(n, dtype=float)
    p = np.where(n > 0, k / np.maximum(n, 1), np.nan)
    n = np.where(n > 0, n, np.nan)
    d = 1 + z ** 2 / n
    c = (p + z ** 2 / (2 * n)) / d
    w = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / d
    return p, c - w, c + w


def events(wet=0.2, merge="3h", min_total=2.0, min_hours=1.0, clean="6h"):
    """The ASOS precipitation events of the record period with type, wet-bulb and the start of the next event (UTC)."""
    if "events" in _cache:
        return _cache["events"]
    a, b = PERIOD
    r = load.asos_rate(a, b).resample("30min").mean()
    cat = load.asos_frame(a, b, ("NYC", "LGA", "JFK"), "precip_category")
    t_air = load.asos_frame(a, b, ("NYC", "LGA", "JFK"), "temperature")
    rh = load.asos_frame(a, b, ("NYC", "LGA", "JFK"), "relative_humidity").clip(0, 100)
    twb = pd.Series(np.nanmean(load.wet_bulb(t_air.values, rh.values), axis=1), index=t_air.index)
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
        _cache[k] = load.level(cml, sub).resample("10min").median()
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
    ev, dw = events()
    m = load.sublink_meta(with_additional=False)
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
    ev, _ = events()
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
        c = COL["rain"] if name.startswith("rain") else COL[name.split(",")[0]]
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
        axc.fill_between(d.index, d.lo * 100, d.hi * 100, color=COL[k], alpha=.15, lw=0)
        n_ev = int((T.kind == k).sum())
        axc.plot(d.index, d.share * 100, color=COL[k], lw=2, label=f"{k} ({n_ev} link-events)")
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
