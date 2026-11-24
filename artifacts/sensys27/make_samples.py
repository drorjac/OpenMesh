"""Build the bundled samples in data/ from the full public records (downloaded by DOI, md5 checked).

    python make_samples.py

data/links/     links_metadata.csv (all links) and openmesh_links.nc (every link, the sample windows only)
data/weather/   asos/, metar/, ghcn/ (the sample windows), radar/ (the radar day of the wet-snow storm), pws/
data/openmesh_tools/   the record's own reader (tools/openmesh_tools of OpenMesh v2.1.0)

The layout is the record's (data/links, data/weather), so its reader reads the samples unchanged.
OpenMesh v2.1.0: 10.5281/zenodo.24364841, CC BY 4.0. OpenMesh PWS: 10.5281/zenodo.17508286, CC BY-NC 4.0.
"""
import os
import shutil
from pathlib import Path

import netCDF4
import pandas as pd
import xarray as xr

os.environ["SENSYS27_DATA"] = "full"            # read the full records, never the samples themselves
from common import ROOT, fetch

# The sample windows (UTC): four snowstorms, each with half a day or more before and after
WINDOWS = {
    "dry snow, 16 Jan 2024": ("2024-01-15 12:00", "2024-01-17 12:00"),
    "wet snow, 13 Feb 2024 (radar day)": ("2024-02-12 12:00", "2024-02-14 12:00"),
    "cold snow, 25-26 Jan 2026": ("2026-01-24 12:00", "2026-01-27 12:00"),
    "snowstorm, 22-23 Feb 2026": ("2026-02-22 00:00", "2026-02-24 12:00"),
}
RADAR_DAYS = ("2024-02-13",)
STATIONS = ["NYC", "LGA", "JFK"]
OUT = ROOT / "data"


def _cut(ds):
    return xr.concat([ds.sel(time=slice(a, b)) for a, b in WINDOWS.values()], "time")


KEEP_ATTRS = ("title", "version", "Conventions", "naming_convention", "licence", "license")


def _plain(ds):
    """Keep the neutral global attributes only (provenance: the DOI in data/README.md)."""
    ds.attrs = {k: v for k, v in ds.attrs.items() if k in KEEP_ATTRS}
    return ds


def _nc(ds, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    ds = _plain(ds)
    for v in ds.data_vars:
        if ds[v].dtype == "float64":
            ds[v] = ds[v].astype("float32")
    enc = {v: dict(zlib=True, complevel=6, shuffle=True) for v in ds.data_vars if ds[v].dtype.kind in "fiu"}
    ds.to_netcdf(path, encoding=enc)
    print(f"{path.relative_to(ROOT)}: {path.stat().st_size / 1e6:.1f} MB")


def _csv(df, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    print(f"{path.relative_to(ROOT)}: {path.stat().st_size / 1e6:.2f} MB")


def _in_windows(t):
    t = pd.to_datetime(t)
    m = pd.Series(False, index=range(len(t)))
    for a, b in WINDOWS.values():
        m |= ((t >= pd.Timestamp(a)) & (t < pd.Timestamp(b))).values
    return m.values


def main():
    rec = fetch("openmesh")
    src = rec / "data"
    # links
    (OUT / "links").mkdir(parents=True, exist_ok=True)
    shutil.copy(src / "links" / "links_metadata.csv", OUT / "links" / "links_metadata.csv")
    with xr.open_dataset(src / "links" / "openmesh_links.nc") as ds:
        _nc(_cut(ds).load(), OUT / "links" / "openmesh_links.nc")
    # weather: ASOS (three stations), METAR, GHCN
    with xr.open_dataset(src / "weather" / "asos" / "openmesh_asos.nc") as ds:
        _nc(_cut(ds.sel(id=STATIONS)).load(), OUT / "weather" / "asos" / "openmesh_asos.nc")
    a = pd.read_csv(src / "weather" / "asos" / "asos_stations.csv")
    _csv(a[a["Station ID"].isin(STATIONS)], OUT / "weather" / "asos" / "asos_stations.csv")
    m = pd.read_csv(src / "weather" / "metar" / "openmesh_metar.csv")
    _csv(m[_in_windows(m.time)], OUT / "weather" / "metar" / "openmesh_metar.csv")
    g = pd.read_csv(src / "weather" / "ghcn" / "ghcn_daily.csv")
    _csv(g[_in_windows(g.date)], OUT / "weather" / "ghcn" / "ghcn_daily.csv")
    shutil.copy(src / "weather" / "ghcn" / "ghcn_stations.csv", OUT / "weather" / "ghcn" / "ghcn_stations.csv")
    # radar: the wet-snow day
    (OUT / "weather" / "radar").mkdir(parents=True, exist_ok=True)
    r = pd.read_csv(src / "weather" / "radar" / "radar_events.csv")
    _csv(r[pd.to_datetime(r.day).dt.strftime("%Y-%m-%d").isin(RADAR_DAYS)], OUT / "weather" / "radar" / "radar_events.csv")
    for f in (src / "weather" / "radar").glob("*.nc"):
        if any(d in f.name for d in RADAR_DAYS):
            with xr.open_dataset(f) as q:
                _nc(q.load(), OUT / "weather" / "radar" / f.name)
    # PWS: the windows of the PWS record's period (one group per station, as the record)
    p = fetch("pws") / "pws_wu_os.nc"
    out = OUT / "weather" / "pws" / "pws_wu_os.nc"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    with netCDF4.Dataset(p) as n:
        groups = list(n.groups)
    for grp in groups:
        with xr.open_dataset(p, group=grp) as q:
            q = q.load()
        _cutq = xr.concat([q.sel(time=slice(a, b)) for a, b in WINDOWS.values()], "time")
        _cutq = _plain(_cutq)
        _cutq.to_netcdf(out, group=grp, mode="a" if out.exists() else "w",
                        encoding={v: dict(zlib=True, complevel=6) for v in _cutq.data_vars if _cutq[v].dtype.kind in "fiu"})
    print(f"{out.relative_to(ROOT)}: {out.stat().st_size / 1e6:.1f} MB")
    # the record's reader
    shutil.rmtree(OUT / "openmesh_tools", ignore_errors=True)
    shutil.copytree(rec / "tools" / "openmesh_tools", OUT / "openmesh_tools",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(rec / "tools" / "LICENSE", OUT / "openmesh_tools" / "LICENSE")


if __name__ == "__main__":
    main()
