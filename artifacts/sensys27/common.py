"""Shared by all notebooks: the downloads, the results table, and the processing chain of 02 and 03.

Data
    fetch("openmesh")   # -> <cache>/openmesh-2.1.0   OpenMesh v2.1.0 (NYC Mesh links + weather), 605 MB
    fetch("cosmos")     # -> <cache>/COSMOS_Dataset   COSMOS testbed experiments under snow, 28 MB
    fetch("openmesh_v1")  # -> <cache>/openmesh-v1    OpenMesh v1 (ESSD record), 14 MB zip: 4 traces of Fig 11

Cache folder: $SENSYS27_CACHE, else ./cache/ (git-ignored). Have the zip already? Set OPENMESH_ZIP / COSMOS_ZIP / OPENMESH_V1_ZIP to it
(md5-checked, unpacked, not downloaded). Unpacked already? Set OPENMESH_DATA / COSMOS_DATA to the folder (used as is).
A record not yet published (draft) is read with ZENODO_TOKEN.

check() records one value next to the paper's value (no grading); save() writes figures/results_<notebook>.csv.

The processing chain (02_openmesh_explorer, 03_storm_workflow)
    sublinks(), select(), coverage()      choose: band, frequency, area, length, data coverage, one per path
    levels()                              read the chosen sublinks' levels (dBm) for a window
    window_checks()                       simple quality checks per link (coverage, dry noise, stuck values, steps)
    wet_gauges(), wet_metar(), wet_rolling_std(), nearby_wet()      wet / dry
    baseline_*()                          rolling median, dry median, pycomlink constant, fixed pre-event
    waa(), rain_rate(), k_R()             wet-antenna models and the k-R power law (pycomlink)
    run()                                 the whole chain in one call: level -> wet -> baseline -> A -> WAA -> R
    radar_on_path(), asos_rate(), pws_record(), pws_qc(), align()   the reference sensors, on the links' time grid
    idw_map()                             a rain field from points (links, gauges, PWS) on the radar grid
    metar_reports(), label_grid(), operational(), label_intervals()   labels from METAR (wet / dry snow by wet-bulb)

The OpenSense packages do the method work: pycomlink (baseline, wet antenna, k-R, IDW, nearby-link wet / dry),
poligrain (distances, metrics) and pypwsqc (PWS checks). Times are UTC.
"""
import functools
import hashlib
import json
import math
import os
import re
import shutil
import time
import urllib.error
import urllib.request
import warnings
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parent             # the artifact folder
FIG = ROOT / "figures"                             # every figure and results table goes here
DATA = ROOT / "data"                               # the borough outlines of the maps (all data come by DOI)

# ------------------------------------------------------------------------------------------- progress

_DEPTH = [0]


def timed(label, announce=True, min_s=2.0):
    """Decorator for the slow steps: prints '<label> ...' when it starts (announce) and '[ n s] <label>' when it ends,
    only for the outermost timed call and only when it took at least min_s seconds, so a long cell shows what it is
    doing."""
    def deco(fn):
        @functools.wraps(fn)
        def wrap(*a, **k):
            top = _DEPTH[0] == 0
            if top and announce:
                print(f"{label} ...", flush=True)
            t = time.time()
            _DEPTH[0] += 1
            try:
                return fn(*a, **k)
            finally:
                _DEPTH[0] -= 1
                dt = time.time() - t
                if top and dt >= min_s:
                    print(f"  [{dt:4.0f} s] {label}", flush=True)
        return wrap
    return deco


def _bar(done, total, t0, start=0, width=24):
    """'[######----]  60%  363 / 605 MB  12.0 MB/s  ETA  20 s' (rate and ETA from the bytes of this attempt)."""
    f = min(done / total, 1.0)
    rate = (done - start) / max(time.time() - t0, 1e-6) / 1e6
    eta = (total - done) / 1e6 / rate if rate > 0 else float("nan")
    return (f"  [{'#' * int(f * width)}{'-' * (width - int(f * width))}] {f:4.0%}  {done / 1e6:4.0f} / {total / 1e6:.0f} MB  "
            f"{rate:4.1f} MB/s  ETA {eta:4.0f} s")


# ------------------------------------------------------------------------------------------- Zenodo download

UA = {"User-Agent": "sensys27-artifact/1.0"}

RECORDS = {
    "openmesh": dict(
        title="OpenMesh v2.1.0", doi="10.5281/zenodo.24364841", file="openmesh-2.1.0.zip",
        md5="74be142d6702bc65a91e6099db9d3fe4", size=604_549_792, folder="openmesh-2.1.0",
        probe="data/links/openmesh_links.nc", env_zip="OPENMESH_ZIP", env_dir="OPENMESH_DATA"),
    "cosmos": dict(
        title="COSMOS testbed links under snowfall and snow accretion", doi="10.5281/zenodo.24318736",
        file="COSMOS_Snow_Data.zip", md5="bb7377ce3497343d35d3d32ee434351d", size=27_909_420,
        folder="COSMOS_Dataset", probe="Datasets/sub6_control.csv", env_zip="COSMOS_ZIP", env_dir="COSMOS_DATA"),
    "openmesh_v1": dict(
        title="OpenMesh v1 (ESSD record)", doi="10.5281/zenodo.15287692", file="OpenMesh.zip",
        md5="ce73e7867ed2fa84e2754ac05c9fc50e", size=13_740_767, folder="openmesh-v1",
        probe="dataset/links/ds_openmesh.nc", env_zip="OPENMESH_V1_ZIP", env_dir="OPENMESH_V1_DATA", own_folder=True),
    "pws": dict(
        title="OpenMesh PWS (NYC personal weather stations, 2023-10 to 2024-07)", doi="10.5281/zenodo.17508286",
        file="PWS_NYC_WU.zip", md5="d5fd0f147c643d92daaadaa30402ce74", size=14_721_759, folder="PWS_NYC_WU",
        probe="pws_wu_os.nc", env_zip="PWS_ZIP", env_dir="PWS_DATA", own_folder=True),
}


def cache_dir():
    return Path(os.environ.get("SENSYS27_CACHE", ROOT / "cache")).expanduser().resolve()


def md5(path, chunk=1 << 24):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def _get_json(url, token=None):
    hdr = dict(UA, **({"Authorization": f"Bearer {token}"} if token else {}))
    with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=30) as r:
        return json.load(r)


def file_url(key):
    """(download URL, auth token or None) of the record's file, read from the Zenodo API.

    Checks that the record carries the expected DOI and that Zenodo lists the pinned md5. A published record is read
    anonymously; a draft only with ZENODO_TOKEN. If the API does not answer, falls back to the fixed file URL
    (fetch() still checks the md5)."""
    r = RECORDS[key]
    rid = re.fullmatch(r"10\.5281/zenodo\.(\d+)", r["doi"]).group(1)
    token = os.environ.get("ZENODO_TOKEN")
    rec, draft = None, False
    for attempt in range(3):
        try:
            rec = _get_json(f"https://zenodo.org/api/records/{rid}")
            break
        except urllib.error.HTTPError as e:
            if e.code in (404, 410) and token:          # reserved DOI, record not published yet: read the draft
                rec, draft = _get_json(f"https://zenodo.org/api/records/{rid}/draft", token), True
                break
            if e.code in (404, 410):
                raise RuntimeError(
                    f"{r['title']} ({r['doi']}) is not published on Zenodo yet. Set ZENODO_TOKEN to a token that can "
                    f"read the draft, or {r['env_zip']}=/path/to/{r['file']}") from None
            print(f"Zenodo API error {e.code}, attempt {attempt + 1}/3")
        except Exception as e:                          # the API is down at times
            print(f"Zenodo API not answering ({e.__class__.__name__}), attempt {attempt + 1}/3")
    if rec is None:
        return f"https://zenodo.org/records/{rid}/files/{r['file']}?download=1", None
    if not draft and rec.get("doi", "").lower() != r["doi"].lower():
        raise RuntimeError(f"Zenodo record {rid} carries DOI {rec.get('doi')}, expected {r['doi']}")
    files = rec["files"]
    files = files.get("entries", files) if isinstance(files, dict) else files
    files = list(files.values()) if isinstance(files, dict) else files
    for f in files:
        if f.get("key") == r["file"]:
            if f.get("checksum", "").split(":")[-1] != r["md5"]:
                raise RuntimeError(f"Zenodo lists {r['file']} with checksum {f.get('checksum')}, expected md5:{r['md5']}")
            if draft:
                return f"https://zenodo.org/api/records/{rid}/draft/files/{r['file']}/content", token
            return f["links"].get("self") or f["links"]["content"], None
    raise FileNotFoundError(f"{r['file']} is not in Zenodo record {rid} ({r['doi']})")


def download(key, dest, attempts=6):
    """Stream the record's zip to `dest`. Zenodo sometimes closes a long stream early without an error, so the
    download resumes (HTTP Range) from the size already on disk until the file has the record's size; only then is
    the .part file renamed. Raises after `attempts` tries."""
    r = RECORDS[key]
    dest = Path(dest)
    part = dest.with_suffix(dest.suffix + ".part")
    url, token = file_url(key)
    for attempt in range(1, attempts + 1):
        have = part.stat().st_size if part.exists() else 0
        if have > r["size"]:                              # a corrupt leftover: start again
            part.unlink()
            have = 0
        if have == r["size"]:
            break
        hdr = dict(UA, **({"Range": f"bytes={have}-"} if have else {}),
                   **({"Authorization": f"Bearer {token}"} if token else {}))
        print(f"downloading {r['file']} ({r['size'] / 1e6:.0f} MB) from https://doi.org/{r['doi']}"
              + (f", resuming at {have / 1e6:.0f} MB" if have else "") + (f" (attempt {attempt})" if attempt > 1 else ""),
              flush=True)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as resp:
                mode = "ab" if have and resp.status == 206 else "wb"
                with open(part, mode) as f:
                    done = have if mode == "ab" else 0
                    t0, start = time.time(), done
                    step = r["size"] / 10
                    nxt = (done // step + 1) * step
                    while True:
                        b = resp.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                        done += len(b)
                        if done >= nxt:
                            print(_bar(done, r["size"], t0, start), flush=True)
                            nxt += step
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            print(f"  the connection broke ({e.__class__.__name__}); resuming", flush=True)
        got = part.stat().st_size if part.exists() else 0
        if got == r["size"]:
            break
        print(f"  stream ended at {got / 1e6:.0f} of {r['size'] / 1e6:.0f} MB; resuming", flush=True)
    else:
        raise RuntimeError(f"{r['file']}: incomplete after {attempts} attempts ({part.stat().st_size if part.exists() else 0} "
                           f"of {r['size']} bytes). Run again to resume, or download it from https://doi.org/{r['doi']} and "
                           f"set {r['env_zip']}=/path/to/{r['file']}")
    part.rename(dest)
    return dest


_SEEN = set()


def fetch(key):
    """The unpacked record folder; downloads and checks the record when needed. In sample mode the OpenMesh and PWS
    records are read from the bundled samples (data/links, data/weather), with the record's layout."""
    r = RECORDS[key]
    if key in ("openmesh", "pws", "openmesh_v1") and data_mode() == "sample":
        if key == "openmesh_v1":
            raise RuntimeError(FULL_MSG.format(what="OpenMesh v1"))
        return SAMPLE_DIRS[key]
    if os.environ.get(r["env_dir"]):
        d = Path(os.environ[r["env_dir"]]).expanduser().resolve()
        if not (d / r["probe"]).is_file():
            raise FileNotFoundError(f"{r['env_dir']}={d} has no {r['probe']}")
        print(f"{r['title']}: {r['env_dir']} (an unpacked {r['folder']} folder)")
        return d
    cache = cache_dir()
    d = cache / r["folder"]
    if (d / r["probe"]).is_file() and (d / ".md5_ok").is_file() and (d / ".md5_ok").read_text().strip() == r["md5"]:
        if key not in _SEEN:
            print(f"{r['title']}: {r['file']} already unpacked in the cache ({r['doi']})")
            _SEEN.add(key)
        return d
    cache.mkdir(parents=True, exist_ok=True)
    z = Path(os.environ[r["env_zip"]]).expanduser() if os.environ.get(r["env_zip"]) else cache / r["file"]
    if not z.is_file():
        download(key, z)
    print(f"checking the md5 of {r['file']} ...", flush=True)
    t = time.time()
    got = md5(z)
    if got != r["md5"] and not os.environ.get(r["env_zip"]):    # a broken file in the cache: download it once more
        print(f"md5 of {z.name} is {got}, expected {r['md5']}: deleting it and downloading again", flush=True)
        z.unlink()
        download(key, z)
        got = md5(z)
    if got != r["md5"]:
        raise RuntimeError(f"md5 of {z.name} is {got}, expected {r['md5']}: delete it and run again"
                           f" (in Docker: docker volume rm sensys27-cache)")
    print(f"  [{time.time() - t:4.0f} s] md5 ok ({r['md5']}); unpacking ...", flush=True)
    t = time.time()
    if d.exists():
        shutil.rmtree(d)
    with zipfile.ZipFile(z) as zf:
        names = [m for m in zf.namelist() if not m.startswith("__MACOSX/") and not m.endswith(".DS_Store")]
        for m in names:                                   # no absolute paths or '..' in the archive
            if m.startswith("/") or ".." in Path(m).parts:
                raise RuntimeError(f"unsafe path in {r['file']}: {m}")
        zf.extractall(d if r.get("own_folder") else cache, members=names)   # zips without a top folder of their own
    (d / ".md5_ok").write_text(r["md5"] + "\n")
    print(f"  [{time.time() - t:4.0f} s] unpacked into {d.name}/", flush=True)
    return d


# ------------------------------------------------------------------------------------------- results table

ROWS = []


def check(item, name, value, paper=None, tol=None, unit=""):
    """Record one computed value for figures/results_<notebook>.csv (quietly; `paper` and `tol` are ignored)."""
    ROWS[:] = [r for r in ROWS if (r["item"], r["name"]) != (item, name)]     # a re-run replaces the row
    ROWS.append(dict(item=item, name=name, value=value, unit=unit, data=data_mode()))


def table(item=None):
    df = pd.DataFrame(ROWS)
    return df if item is None or df.empty else df[df["item"] == item]


def save(name, t0=None):
    """Write figures/results_<name>.csv (the computed values) and print one line."""
    FIG.mkdir(exist_ok=True)
    df = table()
    path = FIG / f"results_{name}.csv"
    took = "" if t0 is None else f"run time {time.time() - t0:.0f} s"
    if df.empty:                                    # sample mode of 02: nothing to save
        path.unlink(missing_ok=True)
        print(took)
        return
    df.to_csv(path, index=False)
    print(f"{len(df)} values saved to {path.relative_to(FIG.parent)} ({took})" if took else
          f"{len(df)} values saved to {path.relative_to(FIG.parent)}")


# ------------------------------------------------------------------------------------------- sample or full data

FULL_MSG = ("{what}: not in the bundled samples. To run it, go back to the first cell of 02_openmesh_explorer, set "
            'DATA = "full" and run it again (downloads about 635 MB, 4-7 min the first time).')


def _mode_file():
    return cache_dir() / "data_mode.txt"


def use_data(mode):
    """'sample' (default: the bundled samples in data/, no download) or 'full' (the complete Zenodo records by DOI).
    Remembered for 03_storm_workflow; SENSYS27_DATA=full|sample overrides it."""
    if mode not in ("sample", "full"):
        raise ValueError('DATA must be "sample" or "full"')
    try:
        cache_dir().mkdir(parents=True, exist_ok=True)
        _mode_file().write_text(mode)
    except OSError:
        pass
    _MODE[0] = mode
    return data_mode()


_MODE = [None]


def data_mode():
    m = os.environ.get("SENSYS27_DATA")             # run_all.sh / docker run -e SENSYS27_DATA=full
    if m in ("sample", "full"):
        return m
    if _MODE[0]:
        return _MODE[0]
    try:
        m = _mode_file().read_text().strip()
    except OSError:
        m = ""
    return m if m in ("sample", "full") else "sample"


def full_only(what):
    """True (and one friendly line) when `what` needs the full records and the samples are in use."""
    if data_mode() == "full":
        return False
    if what not in _SAID:                           # once per section
        print(FULL_MSG.format(what=what))
        _SAID.add(what)
    return True


_SAID = set()


def needs_full(what):
    """Decorator: in sample mode the function prints the friendly line and returns None."""
    def deco(fn):
        @functools.wraps(fn)
        def wrap(*a, **k):
            if full_only(what):
                return None
            return fn(*a, **k)
        return wrap
    return deco


SAMPLE_DIRS = {"openmesh": ROOT, "pws": ROOT / "data" / "weather" / "pws"}


def _register_full_magic():
    """%%full at the top of a notebook cell: the cell runs only with DATA = "full" (else one friendly line)."""
    try:
        from IPython import get_ipython
        ip = get_ipython()
    except ImportError:
        return
    if ip is None:
        return

    def full(line, cell):
        if not full_only(line.strip() or "This cell"):
            ip.run_cell(cell).raise_error()          # an error in full mode still fails the cell
    ip.register_magic_function(full, "cell", "full")


_register_full_magic()


# =====================================================================================================================
# The processing chain of 02 and 03: choose, read, wet / dry, baselines, wet antenna, k-R, reference sensors, maps,
# labels from METAR
# =====================================================================================================================
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TQDM_DISABLE", "1")              # pycomlink progress bars
warnings.filterwarnings("ignore")

import openmesh as om_             # the record's reader and the paper's city class (openmesh imports this module's
                                   # download helpers, defined above, so this import sits here)

# ------------------------------------------------------------------------------------------------- bands and areas

BANDS = {  # name: (low MHz, high MHz, label, colour), as the paper (V-band split at 63 GHz, as the record's tools)
    "sub6": (0, 6_000, "Sub-6 GHz", "#4C86C6"),
    "K": (20_000, 30_000, "K-band (24 GHz)", "#2CA02C"),
    "V-low": (57_000, 63_000, "Lower V-band", "#F28E2B"),
    "V-high": (63_000, 71_000, "Upper V-band", "#C0392B"),
}
COLOR = {b: v[3] for b, v in BANDS.items()}
LABEL = {b: v[2] for b, v in BANDS.items()}
AREAS = {  # (lat0, lat1, lon0, lon1)
    "NYC": (40.49, 40.92, -74.27, -73.69),
    "Brooklyn": (40.625, 40.728, -74.025, -73.885),
    "Manhattan": (40.70, 40.88, -74.03, -73.90),
    "Queens": (40.54, 40.80, -73.96, -73.70),
    "Bronx": (40.78, 40.92, -73.94, -73.75),
}
LAT0 = 40.7                                            # metres per degree for small NYC distances
M_LON, M_LAT = 111_320 * np.cos(np.deg2rad(LAT0)), 110_540


def band(freq_mhz):
    for b, (lo, hi, *_rest) in BANDS.items():
        if lo <= freq_mhz < hi:
            return b
    return None


def _boroughs():
    import json
    from matplotlib.path import Path as MPath
    g = json.load(open(DATA / "nyc_boroughs.geojson"))
    return {f["properties"]["name"]: [MPath(np.array(p[0])) for p in f["geometry"]["coordinates"]] for f in g["features"]}


def borough_of(lat, lon):
    """Borough name of each point (None outside NYC), from data/nyc_boroughs.geojson."""
    pts = np.c_[np.asarray(lon), np.asarray(lat)]
    out = np.full(len(pts), None, dtype=object)
    for name, polys in _boroughs().items():
        hit = np.zeros(len(pts), bool)
        for p in polys:
            hit |= p.contains_points(pts)
        out[hit & (out == None)] = name                              # noqa: E711
    return out


# ------------------------------------------------------------------------------------------------- choose

_META = {}


def sublinks():
    """One row per sublink (one direction of one path at one frequency): the record's links_metadata.csv with band,
    length in km, mid point, borough of the mid point and a key 'cml:sublink'."""
    if "m" not in _META:
        m = om_.sublink_meta().copy()
        m["cml_id"] = m.cml_id.astype(str)
        m["band"] = m.frequency.map(band)
        m["freq_ghz"] = m.frequency / 1e3
        m["length_km"] = m.length / 1e3
        m["lat"] = (m.site_0_lat + m.site_1_lat) / 2
        m["lon"] = (m.site_0_lon + m.site_1_lon) / 2
        m["borough"] = borough_of(m.lat, m.lon)
        m["key"] = m.cml_id + ":" + m.sublink_id.astype(str)
        _META["m"] = m.set_index("key", drop=False)
    return _META["m"].copy()


@dataclass
class Selection:
    """What to look at. Every field is a filter on sublinks(); change any of them and call select().

    bands      any of "sub6", "K", "V-low", "V-high"
    freq_ghz   (low, high) carrier frequency
    area       "NYC", a borough ("Brooklyn", "Manhattan", "Queens", "Bronx", "Staten Island") or (lat0, lat1, lon0, lon1)
    length_km  (low, high) path length
    period     (start, end) UTC: needed for min_coverage
    min_coverage  share of 10-min steps with a value in `period`
    one_per_path  keep one sublink per path (the one with the most data, then the highest frequency)
    cml_ids    only these paths, e.g. ["173", "381"] (None: every path that passes the other filters)
    sublinks   only these sublink ids, e.g. ["sublink_1"] (None: any); with one_per_path=False every sublink of a
               path is kept (both directions, every radio)
    """
    bands: tuple = ("sub6", "K", "V-low", "V-high")
    freq_ghz: tuple = (0.0, 100.0)
    area: object = "NYC"
    length_km: tuple = (0.0, 20.0)
    period: tuple = None
    min_coverage: float = 0.0
    one_per_path: bool = True
    cml_ids: tuple = None
    sublinks: tuple = None

    def box(self):
        if isinstance(self.area, (tuple, list)):
            return tuple(self.area)
        if self.area in AREAS:
            return AREAS[self.area]
        m = sublinks()
        q = m[m.borough == self.area]
        return (q.lat.min() - 0.01, q.lat.max() + 0.01, q.lon.min() - 0.01, q.lon.max() + 0.01)


def select(sel: Selection):
    """The sublinks that pass the selection (DataFrame, index 'cml:sublink'), with a coverage column if a period is set."""
    m = sublinks()
    q = m[m.band.isin(sel.bands) & m.freq_ghz.between(*sel.freq_ghz) & m.length_km.between(*sel.length_km)]
    if isinstance(sel.area, str) and sel.area not in ("NYC",) and sel.area not in AREAS:
        q = q[q.borough == sel.area]
    elif sel.area != "NYC":
        lat0, lat1, lon0, lon1 = sel.box()
        q = q[q.lat.between(lat0, lat1) & q.lon.between(lon0, lon1)]
    if sel.cml_ids is not None:
        q = q[q.cml_id.isin([str(c) for c in sel.cml_ids])]
    if sel.sublinks is not None:
        q = q[q.sublink_id.isin(list(sel.sublinks))]
    q = q.copy()
    if sel.period is not None:
        q["coverage"] = coverage(q, *sel.period)
        q = q[q.coverage >= sel.min_coverage]
    if sel.one_per_path:
        by = ["coverage", "frequency"] if "coverage" in q else ["frequency"]
        q = q.sort_values(by, ascending=False).drop_duplicates("cml_id")
    return q.sort_values(["band", "cml_id"])


def coverage(meta, start, end):
    """Share of 10-min steps with a value (rsl, else rsl_avg), per sublink of `meta`, in [start, end) UTC."""
    ds = om_.om.open_links()
    x = (ds[["rsl", "rsl_avg"]].sel(cml_id=sorted(set(meta.cml_id)), time=slice(start, end)).load())
    if x.sizes["time"] == 0:                                  # no stamps at all in the window
        return pd.Series(0.0, index=meta.index)
    lv = x.rsl.fillna(x.rsl_avg).resample(time="10min").mean()
    share = lv.notnull().mean("time").to_pandas()            # cml_id x sublink_id
    share.index = share.index.astype(str)
    return pd.Series([float(share.loc[c, s]) for c, s in zip(meta.cml_id, meta.sublink_id)], index=meta.index)


# ------------------------------------------------------------------------------------------------- read

_LEVEL = {}


def levels(chosen, start, end):
    """The level (dBm) of every chosen sublink in [start, end): rsl in the 1-min era, else rsl_avg (the network's
    polling interval). DataFrame time x key. Cached per (window, sublinks)."""
    keys = tuple(chosen.index)
    k = (str(start), str(end), keys)
    if k not in _LEVEL:
        ds = om_.om.open_links()
        cml = sorted(set(chosen.cml_id))
        x = (ds[["rsl", "rsl_avg"]].sel(cml_id=cml, time=slice(start, pd.Timestamp(end) - pd.Timedelta("1s")))
                     .load())
        lv = x.rsl.fillna(x.rsl_avg)
        lv = lv.assign_coords(cml_id=lv.cml_id.astype(str))
        out = {key: lv.sel(cml_id=c, sublink_id=s).to_series() for key, c, s in zip(keys, chosen.cml_id, chosen.sublink_id)}
        df = pd.DataFrame(out)
        _LEVEL[k] = df.dropna(how="all")
    return _LEVEL[k]


def raw(cml, sub, start, end):
    """The record's three level variables of one sublink (DataFrame, UTC): rsl, rsl_avg, rsl_max."""
    ds = om_.om.open_links()
    x = ds[["rsl", "rsl_avg", "rsl_max"]].sel(cml_id=[str(cml)], sublink_id=[sub], time=slice(start, end)).load()
    x = (x).isel(cml_id=0, sublink_id=0)
    return x.to_dataframe()[["rsl", "rsl_avg", "rsl_max"]]


def step_of(index):
    """The typical time step of an index (1 min in the 1-min era, about 6 min when polled)."""
    d = pd.Series(index).diff().dropna()
    return d.median() if len(d) else pd.Timedelta("1min")


# ------------------------------------------------------------------------------------------------- checks

def window_checks(lv, wet, min_cover=0.9, max_dry_std=1.5, stuck_hours=6, max_step=6.0):
    """Simple checks of every link in a window (lv: time x key; wet: boolean Series on lv.index).
    coverage: share of stamps with a value; dry_std: scatter (dB) of the dry stamps around their 1-h median;
    stuck_h: longest run (h) of one unchanged value; step_db: jump of the dry median between the first and the last
    third of the window (e.g. an antenna re-aligned). One row per link, a column per failed check, and 'kept'."""
    step = step_of(lv.index)
    dry = lv[~wet.reindex(lv.index).fillna(True).values]
    noise = (dry - dry.rolling("1h", min_periods=3).median()).std()
    same = lv.diff().eq(0) & lv.notna()
    runs = {}
    for c in lv:
        g = (~same[c]).cumsum()
        runs[c] = same[c].groupby(g).sum().max() * step / pd.Timedelta("1h")
    third = max(len(dry) // 3, 1)
    jump = (dry.iloc[-third:].median() - dry.iloc[:third].median()).abs()
    t = pd.DataFrame({"coverage": lv.notna().mean(), "dry_std": noise, "stuck_h": pd.Series(runs), "step_db": jump})
    t["low coverage"] = t.coverage < min_cover
    t["noisy when dry"] = t.dry_std > max_dry_std
    t["stuck value"] = t.stuck_h >= stuck_hours
    t["level step"] = t.step_db > max_step
    t["kept"] = ~t[["low coverage", "noisy when dry", "stuck value", "level step"]].any(axis=1)
    return t


# ------------------------------------------------------------------------------------------------- reference sensors

GAUGES = ("NYC", "LGA", "JFK", "EWR", "TEB")
_GAUGE = {}


def gauge_minutes(start, end, ids=GAUGES, factor=2.0, slack=3.0):
    """ASOS 1-min precipitation (mm), checked per day against the same station's GHCN daily total.

    The record flags a station's rain for a whole month when its monthly total disagrees with the radar (flag 2).
    After the big snow of 25 Jan 2026 the heated gauges of NYC, LGA and EWR report precipitation on dry days (snow
    melting in the funnel: NYC 275 mm on 28 Jan while GHCN has 0; the same in the IEM source), so January and February
    2026 are flagged at these stations, and their real storms with them. Here a day is dropped only when the
    station's day total exceeds factor x GHCN + slack (mm); minutes above 5 mm (flag 1) are dropped too. The paper's
    analyses (openmesh.py) keep the record's own flag."""
    key = "all"
    if key not in _GAUGE:
        ds = om_.om.io.asos(only_ok=False)
        r = ds.rainfall_amount.to_pandas().T
        f = ds.rainfall_flag.to_pandas().T
        r = r.where(f != 1)
        g = pd.read_csv(fetch("openmesh") / "data" / "weather" / "ghcn" / "ghcn_daily.csv", parse_dates=["date"])
        g = g.pivot_table(index="date", columns="asos_id", values="precipitation_mm")
        day = r.resample("1D").sum(min_count=60)
        bad = pd.DataFrame(False, index=day.index, columns=day.columns)
        for s in day.columns:
            if s in g:
                ref = g[s].reindex(day.index)
                bad[s] = (day[s] > factor * ref + slack) & ref.notna()
        mask = bad.reindex(r.index, method="ffill").fillna(False)
        _GAUGE[key] = r.mask(mask)
    r = _GAUGE[key]
    return r.loc[pd.Timestamp(start):pd.Timestamp(end), [i for i in ids if i in r.columns]]


def asos_rate(start, end, ids=GAUGES, freq="15min"):
    """ASOS 1-min precipitation summed to `freq`, in mm/h (DataFrame time x station; liquid equivalent in snow)."""
    g = gauge_minutes(start, end, ids)
    return g.resample(freq, label="right", closed="right").sum(min_count=1) * (pd.Timedelta("1h") / pd.Timedelta(freq))


def nearest(points, lat, lon):
    """The nearest row of `points` (lat / lon columns) to a point, with its distance in km."""
    d = np.hypot((points.lat - lat) * M_LAT, (points.lon - lon) * M_LON) / 1e3
    i = d.idxmin()
    return i, float(d[i])


def metar_class(start, end):
    """The paper's precipitation class from METAR (dry / rain / mixed / snow), 10-min steps."""
    return om_.city_phase().loc[start:end]


def radar_days():
    """The record's ten radar days: (kind, day) pairs."""
    d = fetch("openmesh") / "data" / "weather" / "radar"
    out = []
    for f in sorted(d.glob("openmesh_radar_*.nc")):
        parts = f.stem.split("_")
        if parts[2] in ("rain", "snow"):
            out.append((parts[2], parts[3]))
    return out


def radar_day(kind, day):
    return om_.om.io.radar(kind, day)


def radar_on_path(r, row, var="rainfall_amount_15min"):
    """A radar field averaged over the grid cells the path crosses (the record's analysis.radar_along_link), mm/h."""
    from openmesh_tools import analysis
    da = r[var].rename({[d for d in r[var].dims if d.startswith("time")][0]: "time"})
    s = analysis.radar_along_link(da, row.site_0_lat, row.site_0_lon, row.site_1_lat, row.site_1_lon)
    per_h = {"rainfall_amount_15min": 4.0, "rainfall_amount_1h": 1.0}.get(var, 1.0)
    return s * per_h


def kokx_class_on_path(day, kind, row):
    """KOKX hydrometeor class (NOAA HHC codes) along the path: the most frequent code per stamp."""
    k = om_.om.io.radar_kokx(kind, day).hydrometeor_class
    tdim = [d for d in k.dims if d.startswith("time")][0]
    lats = np.linspace(row.site_0_lat, row.site_1_lat, 15)
    lons = np.linspace(row.site_0_lon, row.site_1_lon, 15)
    v = np.stack([k.sel(lat=a, lon=b, method="nearest").values for a, b in zip(lats, lons)], axis=1)
    mode = [pd.Series(r[(r != 255) & np.isfinite(r)]).mode().iloc[0] if ((r != 255) & np.isfinite(r)).any() else np.nan
            for r in v]
    return pd.Series(mode, index=pd.DatetimeIndex(k[tdim].values))


HHC = {10: "biological", 20: "ground clutter", 30: "ice crystals", 40: "dry snow", 50: "wet snow",
       60: "light/moderate rain", 70: "heavy rain", 80: "big drops", 90: "graupel", 100: "hail/rain", 110: "large hail",
       120: "giant hail", 140: "unknown", 150: "range folded"}


# ------------------------------------------------------------------------------------------------- wet / dry

def wet_gauges(index, start, end, ids=("NYC", "LGA", "JFK"), pad="1h"):
    """Wet where any ASOS gauge reports precipitation, widened by `pad` on both sides."""
    r = gauge_minutes(start, end, ids).max(axis=1)
    w = (r > 0).astype(float).rolling(pad, center=True, min_periods=1).max() > 0
    return w.reindex(index, method="nearest", tolerance=pd.Timedelta("10min")).fillna(False).astype(bool)


def wet_metar(index):
    """The paper's wet steps: the METAR / SPECI class at LGA, JFK (and NYC from July 2024) is rain, mixed or snow,
    widened by 1 h."""
    return om_.wet_mask().reindex(index, method="ffill").fillna(False).astype(bool)


def rolling_std(level, window="60min"):
    return level.rolling(window, center=True, min_periods=5).std()


def wet_rolling_std(level, window="60min", threshold=0.8):
    """Schleiss and Berne (2010): wet where the rolling standard deviation of the level exceeds `threshold` (dB)."""
    return rolling_std(level, window) > threshold


def nearby_wet(start, end, radius=15, min_links=3, min_cover=0.8):
    """pycomlink's nearby-link wet / dry (Overeem et al. 2016) on every path's top radio with 1-min data (to Apr
    2025): 15-min minimum level, gaps of up to 1 h filled. Returns (wet DataFrame time x cml_id, number of paths)."""
    from pycomlink.processing.wet_dry.nearby_wetdry import nearby_wetdry, calc_distance_between_cml_endpoints
    ds = om_.om.open_links()
    x = (om_.om.io.select_top(ds.rsl.sel(time=slice(start, end))).load())
    pmin = x.resample(time="15min").min()
    pmin = pmin.where(pmin.notnull().mean("time") > min_cover, drop=True).interpolate_na("time", limit=4)
    pmin = pmin.assign_coords(length=pmin.length / 1000)                  # the method expects km
    c = pmin.cml_id
    dist = calc_distance_between_cml_endpoints(cml_ids=c.values, site_a_latitude=ds.site_0_lat.sel(cml_id=c),
                                               site_a_longitude=ds.site_0_lon.sel(cml_id=c),
                                               site_b_latitude=ds.site_1_lat.sel(cml_id=c),
                                               site_b_longitude=ds.site_1_lon.sel(cml_id=c))
    wet, _ = nearby_wetdry(pmin.transpose("cml_id", "time"), dist, radius=radius, min_links=min_links)
    return (wet.to_pandas().T > 0), int(c.size)


def scores(flag, ref):
    """Hit rate, false-alarm ratio and accuracy of a wet flag against a reference wet flag (aligned on time)."""
    j = pd.concat([flag.astype(bool), ref.astype(bool)], axis=1, join="inner").dropna()
    f, r = j.iloc[:, 0], j.iloc[:, 1]
    tp, fp, fn, tn = (f & r).sum(), (f & ~r).sum(), (~f & r).sum(), (~f & ~r).sum()
    return dict(hit_rate=tp / max(tp + fn, 1), false_alarm_ratio=fp / max(tp + fp, 1),
                accuracy=(tp + tn) / max(len(j), 1), wet_share_ref=r.mean(), wet_share_flag=f.mean())


# ------------------------------------------------------------------------------------------------- baselines

def baseline_rolling(level, window="24h"):
    """Centred rolling median of all stamps (the record's simple proxy): needs no wet / dry, but a long event pulls
    it down."""
    return level.rolling(window, center=True, min_periods=10).median()


def baseline_dry_median(level, wet, window="6h", hold="72h"):
    """Median of the dry stamps of the past `window`, held through wet spells (at most `hold`)."""
    ok = (~wet.reindex(level.index).fillna(False)) & level.notna()
    med = level.where(ok).rolling(window, min_periods=3).median().where(ok)
    return med.ffill(limit=max(1, int(pd.Timedelta(hold) / step_of(level.index))))


def baseline_constant(level, wet, n_last=30):
    """pycomlink's baseline_constant: the mean of the last `n_last` dry values, held through each wet spell."""
    from pycomlink.processing.baseline import baseline_constant as bc
    w = wet.reindex(level.index).fillna(False).values
    return pd.Series(bc(level.ffill().bfill().values.astype(float), w, n_average_last_dry=n_last), index=level.index)


def baseline_pre_event(level, t0, pre="12h"):
    """One number: the median level of the `pre` hours before the event starts (the paper's Fig 14). Unlike a
    moving baseline it does not follow a link that stays low after the event."""
    return level.loc[pd.Timestamp(t0) - pd.Timedelta(pre):pd.Timestamp(t0)].median()


BASELINES = {"rolling": baseline_rolling, "dry_median": baseline_dry_median, "constant": baseline_constant}


def recovery_hours(A, end, within=1.0, hold="30min"):
    """Hours after `end` until the attenuation A stays below `within` dB for `hold`; NaN if it never does."""
    a = A.loc[pd.Timestamp(end):]
    if a.empty:
        return np.nan
    n = max(1, int(pd.Timedelta(hold) / step_of(a.index)))
    good = (a < within).astype(float).rolling(n, min_periods=n).min() == 1
    if not good.any():
        return np.nan
    t = good.idxmax() - pd.Timedelta(hold)
    return max(0.0, (t - pd.Timestamp(end)) / pd.Timedelta("1h"))


# ------------------------------------------------------------------------------------------------- wet antenna, k-R

def _pol(row):
    return "V" if str(row.polarization).lower().startswith("v") else "H"


def k_R(f_ghz, pol="V"):
    """The ITU-R P.838 coefficients (a, b) of A = a R^b L at f_ghz (pycomlink)."""
    from pycomlink.processing.k_R_relation import a_b
    a, b = a_b(f_GHz=f_ghz, pol=pol, approx_type="ITU_2005")
    return float(np.ravel(a)[0]), float(np.ravel(b)[0])


def waa(A, row, model, level=None, baseline=None, wet=None, waa_max=2.0, tau="15min"):
    """The wet-antenna attenuation (dB) to remove from A, by a pycomlink model:
    'leijnse'  Leijnse et al. (2008): a water film on the radome, from A itself, frequency and length;
    'pastorek' Pastorek et al. (2021): an empirical saturating curve of A (A_max 14 dB, zeta 0.55, d 0.1);
    'schleiss' Schleiss et al. (2013): grows during each wet spell up to waa_max, time constant tau (needs level,
    baseline and wet)."""
    from pycomlink.processing import wet_antenna as w
    a = np.clip(np.asarray(A, float), 0, None)
    f, L, pol = row.frequency * 1e6, row.length / 1e3, _pol(row)
    if model == "leijnse":
        out = w.waa_leijnse_2008_from_A_obs(a, f, pol, L)
    elif model == "pastorek":
        out = w.waa_pastorek_2021_from_A_obs(a, f, pol, L)
    elif model == "schleiss":
        dt = step_of(A.index) / pd.Timedelta("1min")
        # pycomlink works on the loss (tx - rx), so the received level and its baseline enter with a minus sign
        out = w.waa_schleiss_2013(-level.ffill().bfill().values.astype(float), -baseline.ffill().bfill().values.astype(float),
                                  wet.reindex(A.index).fillna(False).values, waa_max=waa_max, delta_t=dt,
                                  tau=pd.Timedelta(tau) / pd.Timedelta("1min"))
    else:
        raise ValueError(model)
    return pd.Series(np.clip(np.nan_to_num(out), 0, None), index=A.index)


def rain_rate(A, row):
    """Rain rate (mm/h) from attenuation A (dB, wet antenna already removed): R = (A / (a L))^(1/b), the ITU-R
    power law (pycomlink calc_R_from_A); below 0.1 mm/h counts as 0."""
    from pycomlink.processing import k_R_relation
    a = np.clip(np.asarray(A, float), 0, None)
    r = k_R_relation.calc_R_from_A(np.nan_to_num(a), row.length / 1e3, f_GHz=row.frequency / 1e3, pol=_pol(row),
                                   R_min=0.1)
    return pd.Series(r, index=A.index).where(pd.Series(np.isfinite(np.asarray(A, float)), index=A.index))


@dataclass
class Result:
    """The steps of run(), each a DataFrame time x key."""
    level: pd.DataFrame
    wet: pd.DataFrame
    baseline: pd.DataFrame
    A: pd.DataFrame
    waa: pd.DataFrame
    R: pd.DataFrame
    settings: dict = field(default_factory=dict)

    def totals(self, start=None, end=None):
        """Rain total (mm) per link in [start, end)."""
        r = self.R.loc[start:end]
        return r.sum() * step_of(r.index) / pd.Timedelta("1h")


def run(chosen, start, end, wet="gauges", baseline="dry_median", waa_model=None, step=None, rain_only_wet=True, **kw):
    """The chain on every chosen sublink in [start, end):
    level -> wet / dry (gauges | metar | rolling_std) -> baseline (rolling | dry_median | constant)
    -> attenuation A = baseline - level (>= 0) -> wet-antenna term (None | leijnse | pastorek | schleiss)
    -> rain rate R by the k-R power law. step: resample the level first (e.g. "10min"), else the native step."""
    lv = levels(chosen, start, end)
    if step:
        lv = lv.resample(step).mean()
    out = {k: {} for k in ("wet", "baseline", "A", "waa", "R")}
    flag_g = wet_gauges(lv.index, start, end) if wet == "gauges" else None
    flag_m = wet_metar(lv.index) if wet == "metar" else None
    for key in lv:
        x = lv[key]
        w = flag_g if wet == "gauges" else flag_m if wet == "metar" else wet_rolling_std(x, threshold=kw.get("std_threshold", 0.8))
        b = BASELINES[baseline](x, w) if baseline != "rolling" else baseline_rolling(x)
        A = (b - x).clip(lower=0)
        row = chosen.loc[key]
        term = waa(A, row, waa_model, level=x, baseline=b, wet=w) if waa_model else A * 0
        Ac = (A - term).clip(lower=0)
        if rain_only_wet:
            Ac = Ac.where(w.reindex(Ac.index).fillna(False), 0.0).where(x.notna())
        out["wet"][key], out["baseline"][key], out["A"][key], out["waa"][key] = w, b, A, term
        out["R"][key] = rain_rate(Ac, row)
    df = {k: pd.DataFrame(v) for k, v in out.items()}
    return Result(level=lv, **df, settings=dict(wet=wet, baseline=baseline, waa=waa_model, step=step))


# ------------------------------------------------------------------------------------------------- PWS

def pws_record():
    """The OpenMesh PWS record (Zenodo, by DOI, md5-checked): every station's 5-min rain (mm) as one Dataset
    (id x time) with lon / lat and metre coordinates x / y."""
    import netCDF4
    f = fetch("pws") / "pws_wu_os.nc"
    with netCDF4.Dataset(f) as n:                       # closed before xarray opens the groups (HDF5 handles)
        groups = list(n.groups)
    parts = []
    for g in groups:
        with xr.open_dataset(f, group=g) as q:
            q = q[["rainfall_amount"]].load()
        s = q.rainfall_amount.isel(id=0).to_series().resample("5min").sum(min_count=1)
        parts.append(xr.DataArray(s.values[None, :], dims=("id", "time"),
                                  coords=dict(id=[g], time=s.index.values, lon=("id", q.lon.values),
                                              lat=("id", q.lat.values))))
    ds = xr.concat(parts, "id", join="outer").to_dataset(name="rainfall")
    return ds.assign_coords(x=("id", ds.lon.values * M_LON), y=("id", ds.lat.values * M_LAT))


def pws_qc(ds, max_distance=10e3):
    """The OpenSense PWS checks (pypwsqc, after de Vos et al. 2019): faulty zeros (FZ), high influx (HI) and station
    outlier (SO), each against the stations within `max_distance`. Flag 1 = failed, 0 = passed, -1 = not evaluated."""
    import poligrain as plg
    import pypwsqc.flagging as fl
    dm = plg.spatial.calc_point_to_point_distances(ds, ds)
    q = fl.fz_filter(ds.copy(), nint=6, n_stat=5, distance_matrix=dm, max_distance=max_distance)
    q = fl.hi_filter(q, hi_thres_a=0.4, hi_thres_b=10, nint=6, n_stat=5, distance_matrix=dm, max_distance=max_distance)
    q = fl.so_filter(q, evaluation_period=8064, mmatch=200, gamma=0.15, n_stat=5, distance_matrix=dm,
                     max_distance=max_distance)
    return q


def pws_points(ds):
    return pd.DataFrame({"lat": ds.lat.values, "lon": ds.lon.values}, index=ds.id.values)


# ------------------------------------------------------------------------------------------------- alignment, maps

def align(series, freq="15min"):
    """Put several rain series (mm/h, any step) on one time grid: the mean rate over each `freq` interval, labelled
    by its end (as the radar's and the gauges' accumulations). dict name -> Series; returns a DataFrame."""
    return pd.DataFrame({k: s.resample(freq, label="right", closed="right").mean() for k, s in series.items()})


def idw_map(lat, lon, values, grid_lat, grid_lon, nnear=8, p=2, max_km=5.0):
    """Inverse-distance-weighted field (pycomlink IdwKdtreeInterpolator) from point values onto a lat / lon grid,
    in metres; cells farther than max_km from every point stay empty."""
    from pycomlink.spatial.interpolator import IdwKdtreeInterpolator
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    x, y = np.asarray(lon)[ok] * M_LON, np.asarray(lat)[ok] * M_LAT
    gx, gy = np.meshgrid(np.asarray(grid_lon) * M_LON, np.asarray(grid_lat) * M_LAT)
    f = IdwKdtreeInterpolator(nnear=min(nnear, ok.sum()), p=p, exclude_nan=True, max_distance=max_km * 1e3)
    z = f(x=x, y=y, z=v[ok], xgrid=gx, ygrid=gy)
    return xr.DataArray(np.asarray(z).reshape(gx.shape), dims=("lat", "lon"), coords=dict(lat=grid_lat, lon=grid_lon))


def path_points(chosen, values, n=5):
    """Spread each path's value over n points along the path (for maps from path averages)."""
    rows = []
    for key, r in chosen.iterrows():
        if key not in values.index or not np.isfinite(values[key]):
            continue
        for t in np.linspace(0, 1, n):
            rows.append((r.site_0_lat + t * (r.site_1_lat - r.site_0_lat), r.site_0_lon + t * (r.site_1_lon - r.site_0_lon),
                         float(values[key])))
    return pd.DataFrame(rows, columns=["lat", "lon", "value"])


# ------------------------------------------------------------------------------------------------- labels from METAR

METAR_STATIONS = ("NYC", "LGA", "JFK")
SEVERITY = {"dry": 0, "unknown": 1, "drizzle": 1.5, "rain": 2, "freezing": 3, "ice pellets": 4, "mixed": 5, "wet snow": 6, "dry snow": 7}


def decode_weather(wx):
    """One METAR present-weather group (e.g. '-RA BR', '+SN', 'RASN', 'FZRA', 'PL') -> (phase, intensity).
    phase: dry, drizzle, rain, freezing (FZRA / FZDZ), ice pellets (PL, GS, GR, IC), mixed (snow with rain or ice),
    snow, unknown (UP, the sensor saw precipitation it could not type); intensity: light (-), moderate, heavy (+). Obscurations (BR, FG, HZ) and vicinity / blowing groups
    (VC, BL, DR) are not precipitation."""
    import re
    if not isinstance(wx, str) or wx.strip() in ("", "M"):
        return "dry", ""
    tok = [t for t in wx.split() if not t.lstrip("+-").startswith(("VC", "BL", "DR"))]
    pre = [t for t in tok if re.search("RA|DZ|SN|SG|PL|GS|GR|IC|UP", t)]
    if not pre:
        return "dry", ""
    if all(x.lstrip("+-") == "UP" for x in pre):
        return "unknown", ""
    inten = "heavy" if pre[0].startswith("+") else "light" if pre[0].startswith("-") else "moderate"
    t = " ".join(x.lstrip("+-") for x in pre)
    sn, fz = bool(re.search("SN|SG", t)), bool(re.search("FZ(RA|DZ)", t))
    ice = bool(re.search("PL|GS|GR|IC", t))
    liq = bool(re.search("(?<!FZ)(RA|DZ)", t.replace("FZRA", "").replace("FZDZ", "")))
    if sn and (liq or fz or ice):
        return "mixed", inten
    if sn:
        return "snow", inten
    if fz:
        return "freezing", inten
    if ice:
        return "ice pellets", inten
    if "RA" in t:
        return "rain", inten
    return ("drizzle", inten) if "DZ" in t else ("dry", "")


def wet_bulb(t, td):
    """Wet-bulb temperature (deg C) from temperature and dew point (deg C): relative humidity by the Magnus formula,
    then Stull (2011), the same as the paper."""
    rh = 100 * np.exp(17.625 * td / (243.04 + td) - 17.625 * t / (243.04 + t))
    return om_.wet_bulb(t, np.clip(rh, 5, 100))


def metar_reports(start, end, stations=METAR_STATIONS):
    """Every METAR / SPECI report of the stations in [start, end): time, station, the raw present weather, phase,
    intensity, T, dew point, wet-bulb (deg C), and the snow kind by the wet-bulb (wet snow above `TWB_DRY`)."""
    f = fetch("openmesh") / "data" / "weather" / "metar" / "openmesh_metar.csv"
    m = pd.read_csv(f, usecols=["station", "time", "report_type", "temperature", "dew_point", "present_weather",
                                "ice_accretion_1h"], parse_dates=["time"])
    m = m[m.station.isin(stations) & (m.time >= pd.Timestamp(start)) & (m.time < pd.Timestamp(end))].copy()
    d = m.present_weather.map(decode_weather)
    m["phase"], m["intensity"] = d.str[0], d.str[1]
    m["T_wb"] = wet_bulb(m.temperature, m.dew_point)
    snow = m.phase == "snow"
    m["phase"] = np.where(snow, np.where(m.T_wb <= TWB_DRY, "dry snow", "wet snow"), m.phase.astype(object))
    return m.sort_values("time").reset_index(drop=True)


TWB_DRY = -2.0      # deg C: snow at or below this wet-bulb is called dry (the paper's cold-snow threshold, Sec 5.3)


OPERATIONAL = {"dry": "dry", "drizzle": "rain", "rain": "rain", "unknown": "mixed", "freezing": "mixed",
               "ice pellets": "mixed", "mixed": "mixed", "wet snow": "wet snow", "dry snow": "dry snow"}
NYC_FROM = pd.Timestamp("2024-07-01")   # the paper's airport set: LGA, JFK; NYC (Central Park) from July 2024


def operational(labels):
    """The paper's operational classes (Sec 3): dry, rain, mixed (rain-snow mixtures, freezing precipitation, ice
    pellets), and snow split at T_w = -2 deg C into wet and dry snow."""
    return labels.map(OPERATIONAL)


def label_grid(reports, step="10min", valid="70min", paper_stations=True):
    """Labels on a regular grid: for each station the latest report within `valid` before the end of each step
    (as the paper: 10-min steps, 70 min), then the city label = the most severe of the stations (SEVERITY: snow >
    mixed > ice > freezing > rain > drizzle > dry). paper_stations: NYC only from July 2024, as the paper.
    Returns (per-station DataFrame, city Series)."""
    t0, t1 = reports.time.min().floor(step), reports.time.max().ceil(step)
    ends = pd.DataFrame({"t": pd.date_range(t0, t1, freq=step) + pd.Timedelta(step)})
    per = {}
    for s, r in reports.groupby("station"):
        x = pd.merge_asof(ends, r[["time", "phase"]].rename(columns={"time": "t_rep"}).sort_values("t_rep"),
                          left_on="t", right_on="t_rep", direction="backward")
        per[s] = x.phase.where((x.t - x.t_rep) <= pd.Timedelta(valid)).values
    per = pd.DataFrame(per, index=ends.t - pd.Timedelta(step))
    if paper_stations and "NYC" in per:
        per["NYC"] = per["NYC"].mask(per.index < NYC_FROM)   # (no in-place .loc on string columns: pandas 3)
    sev = per.apply(lambda c: c.map(SEVERITY))
    inv = {v: k for k, v in SEVERITY.items()}
    return per, sev.max(axis=1).map(inv)


def label_intervals(labels, min_minutes=0):
    """Runs of one label -> intervals: start, end, label, hours (UTC). Drop runs shorter than `min_minutes`."""
    s = labels.dropna()
    run = (s != s.shift()).cumsum()
    step = s.index.to_series().diff().median()
    out = pd.DataFrame({"start": s.index.to_series().groupby(run).first(),
                        "end": s.index.to_series().groupby(run).last() + step,
                        "label": s.groupby(run).first()}).reset_index(drop=True)
    out["hours"] = (out.end - out.start) / pd.Timedelta("1h")
    return out[out.hours * 60 >= min_minutes].reset_index(drop=True)


def distance_to_stations(chosen, stations=METAR_STATIONS):
    """Distance (km) from each chosen path's mid point to each METAR station, and the nearest one."""
    st = om_.om.io.asos_stations().loc[list(stations)]
    d = pd.DataFrame({s: np.hypot((chosen.lat - r.lat) * M_LAT, (chosen.lon - r.lon) * M_LON) / 1e3
                      for s, r in st.iterrows()}, index=chosen.index)
    d["nearest"] = d[list(stations)].idxmin(axis=1)
    d["km"] = d[list(stations)].min(axis=1)
    return d


# ------------------------------------------------------------------------------------------------- progress

for _name, _label in {
        "sublinks": "reading the link metadata (bands, boroughs)", "coverage": "data coverage of the chosen sublinks",
        "levels": "reading the levels of the chosen sublinks", "nearby_wet": "nearby-link wet / dry (pycomlink)",
        "pws_record": "reading the PWS record", "pws_qc": "PWS checks (pypwsqc: FZ, HI, SO)",
        "gauge_minutes": "ASOS 1-min gauges, checked per day against GHCN", "metar_reports": "decoding the METAR reports",
        "run": "the chain: wet / dry, baseline, wet antenna, k-R", "select": "choosing the sublinks"}.items():
    globals()[_name] = timed(_label)(globals()[_name])
