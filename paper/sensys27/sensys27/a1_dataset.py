"""A1: dataset numbers (paper: abstract, Sec 3, Table 2).

Band edges as in the paper (Sec 3 and Table 2): sub-6 GHz (NYC Mesh 5.29-5.83 GHz), K-band (24 GHz),
lower V-band (V-low, 58 to 63 GHz), upper V-band (V-high, 64 to 70 GHz). The record has nothing between 6 and 24 GHz,
between 24.2 and 58 GHz, or between 62.64 and 64.80 GHz (the empty gap between 802.11ad channel groups).
"""
import pandas as pd

from . import load
from .results import check

EDGES_MHZ = [0, 6_000, 30_000, 63_000, 71_000]
BANDS = ["sub-6 GHz", "K-band", "lower V-band", "upper V-band"]
PAPER = {"links": 372, "sublinks": 758, "sub-6 GHz": 678, "K-band": 14, "lower V-band": 8, "upper V-band": 58,
         "first month": "2023-10", "last month": "2026-11"}


def band(freq_mhz):
    return pd.cut(freq_mhz, EDGES_MHZ, labels=BANDS, right=False)


def run():
    m = load.sublink_meta(with_additional=False)           # the record only: the paper counts 2.0.0 as published
    m["band"] = band(m.frequency)
    check("A1", "links (cml_id)", int(m.cml_id.nunique()), PAPER["links"], 0)
    check("A1", "sublinks", int(len(m)), PAPER["sublinks"], 0)
    counts = m.band.value_counts()
    for b in BANDS:
        check("A1", f"sublinks {b}", int(counts.get(b, 0)), PAPER[b], 0)
    t = load.om.open_links().time.values
    check("A1", "first month", str(pd.Timestamp(t[0]).to_period("M")), PAPER["first month"])
    check("A1", "last month", str(pd.Timestamp(t[-1]).to_period("M")), PAPER["last month"])
    tab = (m.groupby("band", observed=False)
             .agg(sublinks=("sublink_id", "size"), paths=("cml_id", "nunique"),
                  f_min_ghz=("frequency", lambda f: f.min() / 1e3), f_max_ghz=("frequency", lambda f: f.max() / 1e3),
                  median_length_m=("length", "median")))
    tab["paper_sublinks"] = [PAPER[b] for b in tab.index]
    dual = m.groupby("cml_id").frequency.apply(lambda f: f.round(-3).nunique() > 1).sum()
    print(f"\ntime axis {pd.Timestamp(t[0])} to {pd.Timestamp(t[-1])} UTC; {dual} dual-frequency paths in 2.0.0. "
          "With the cml 173 V-band radio (data/additional/) the upper V-band would hold 59 sublinks; the paper counts "
          "the record as published (58).")
    return tab.round(2)
