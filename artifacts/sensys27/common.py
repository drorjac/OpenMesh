"""Shared by all notebooks: paths, the Zenodo download (by DOI, md5 checked) and the results table.

    fetch("openmesh")   # -> <cache>/openmesh-2.1.0   OpenMesh v2.1.0 (NYC Mesh links + weather), 605 MB
    fetch("cosmos")     # -> <cache>/COSMOS_Dataset   COSMOS testbed experiments under snow, 28 MB
    fetch("openmesh_v1")  # -> <cache>/openmesh-v1    OpenMesh v1 (ESSD record), 14 MB zip: 4 traces of Fig 11

Cache folder: $SENSYS27_CACHE, else ./cache/ (git-ignored). Have the zip already? Set OPENMESH_ZIP / COSMOS_ZIP / OPENMESH_V1_ZIP to it
(md5-checked, unpacked, not downloaded). Unpacked already? Set OPENMESH_DATA / COSMOS_DATA to the folder (used as is).
A record not yet published (draft) is read with ZENODO_TOKEN.

check() records one value next to the paper's value (no grading); save() writes figures/results_<notebook>.csv.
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
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent             # the artifact folder
FIG = ROOT / "figures"                             # every figure and results table goes here
DATA = ROOT / "data"                               # the series OpenMesh 2.1.0 lacks, and the paper's Fig 15 selection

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
    """The unpacked record folder; downloads and checks the record when needed."""
    r = RECORDS[key]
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
    """Record one value next to the paper's (paper=None: no paper value; paper=(">=", x): the paper states a bound).
    `tol` is accepted for older calls and not used: the artifact shows values, it does not grade them."""
    if isinstance(paper, tuple):
        paper = f"{paper[0]} {paper[1]:g}"
    ROWS[:] = [r for r in ROWS if (r["item"], r["name"]) != (item, name)]     # a re-run replaces the row
    ROWS.append(dict(item=item, name=name, value=value, paper=paper, unit=unit))
    fmt = lambda v: "" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
    print(f"{item:4s} {name:50s} {fmt(value):>12s} {unit:5s}" + ("" if paper is None else f"  (paper: {fmt(paper)})"))


def table(item=None):
    df = pd.DataFrame(ROWS)
    return df if item is None or df.empty else df[df["item"] == item]


def save(name):
    """Write figures/results_<name>.csv: every value with the paper's value next to it."""
    FIG.mkdir(exist_ok=True)
    df = table()
    path = FIG / f"results_{name}.csv"
    df.to_csv(path, index=False)
    print(f"{path.relative_to(FIG.parent)}: {len(df)} values, {int(df.paper.notna().sum())} with a paper value")
    return df
