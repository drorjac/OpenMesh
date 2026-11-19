"""Every reproduced number: value, paper value, tolerance, status. Saved to figures/results_<notebook>.csv.

status: pass = within the tolerance of the paper value; DIFF = outside it (explained in the notebook and README);
info = no paper value to compare with (extra numbers, or a value the paper reports only qualitatively).
"""
import math

import pandas as pd

from . import FIG

ROWS = []


def check(item, name, value, paper=None, tol=None, unit=""):
    """Record one result. tol=0 or None means exact; paper=None means informational;
    paper=(">=", x) or ("<=", x) checks a bound (the paper states "at least" / "at most")."""
    if paper is None:
        status = "info"
    elif isinstance(paper, tuple):
        op, x = paper
        status = "pass" if (value >= x if op == ">=" else value <= x) else "DIFF"
        paper = f"{op} {x:g}"
    elif isinstance(paper, str) or isinstance(value, str):
        status = "pass" if str(value) == str(paper) else "DIFF"
    else:
        status = "pass" if math.isfinite(value) and abs(value - paper) <= (tol or 0) + 1e-9 else "DIFF"
    ROWS[:] = [r for r in ROWS if (r["item"], r["name"]) != (item, name)]     # a re-run replaces the row
    ROWS.append(dict(item=item, name=name, value=value, paper=paper, tolerance=tol, unit=unit, status=status))
    fmt = lambda v: "" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
    tol_s = "" if paper is None else ("bound" if str(paper)[:1] in "<>" else "exact" if not tol else f"±{tol:g}")
    print(f"{item:4s} {name:50s} {fmt(value):>12s} {unit:5s} paper {fmt(paper):>12s} {tol_s:7s} {status}")


def table(item=None):
    df = pd.DataFrame(ROWS)
    return df if item is None or df.empty else df[df["item"] == item]


def save(name):
    """Write figures/results_<name>.csv and print the count per status."""
    FIG.mkdir(exist_ok=True)
    df = table()
    path = FIG / f"results_{name}.csv"
    df.to_csv(path, index=False)
    n = df.status.value_counts().to_dict()
    print(f"{path.relative_to(FIG.parent)}: {len(df)} rows, {n.get('pass', 0)} pass, {n.get('DIFF', 0)} differ, "
          f"{n.get('info', 0)} info")
    return df
