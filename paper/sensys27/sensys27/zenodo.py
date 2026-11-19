"""Fetch a Zenodo record by DOI, check its md5 and unpack it into the cache folder.

The artifact reads two records; nothing of either is ever written into the repository.

    zenodo.fetch("openmesh")   # -> <cache>/openmesh-2.0.0   OpenMesh v2.0.0 (NYC Mesh links + weather), 606 MB
    zenodo.fetch("cosmos")     # -> <cache>/COSMOS_Dataset   COSMOS testbed experiments under snow, 28 MB

Cache folder: $SENSYS27_CACHE, else paper/sensys27/cache/ (git-ignored).
Have the zip already? Set OPENMESH_ZIP / COSMOS_ZIP to its path: it is md5-checked and unpacked, not downloaded.
Unpacked already? Set OPENMESH_DATA / COSMOS_DATA to the folder: used as is (not re-checked).
Record still a draft (not yet published)? Set ZENODO_TOKEN to a token that can read it.
"""
import hashlib
import json
import os
import re
import shutil
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import ROOT

UA = {"User-Agent": "sensys27-artifact/1.0"}

RECORDS = {
    "openmesh": dict(
        title="OpenMesh v2.0.0", doi="10.5281/zenodo.23283445", file="openmesh-2.0.0.zip",
        md5="0ea526b7d48ced4d59e2adbf12cb92cd", size=605_661_743, folder="openmesh-2.0.0",
        probe="data/links/openmesh_links.nc", env_zip="OPENMESH_ZIP", env_dir="OPENMESH_DATA"),
    "cosmos": dict(
        title="COSMOS testbed links under snowfall and snow accretion", doi="10.5281/zenodo.24318736",
        file="COSMOS_Snow_Data.zip", md5="bb7377ce3497343d35d3d32ee434351d", size=27_909_420,
        folder="COSMOS_Dataset", probe="Datasets/sub6_control.csv", env_zip="COSMOS_ZIP", env_dir="COSMOS_DATA"),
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


def download(key, dest):
    """Stream the record's zip to `dest`, resuming a partial download (.part)."""
    r = RECORDS[key]
    dest = Path(dest)
    part = dest.with_suffix(dest.suffix + ".part")
    url, token = file_url(key)
    have = part.stat().st_size if part.exists() else 0
    hdr = dict(UA, **({"Range": f"bytes={have}-"} if have else {}), **({"Authorization": f"Bearer {token}"} if token else {}))
    print(f"downloading {r['file']} ({r['size'] / 1e6:.0f} MB) from https://doi.org/{r['doi']}"
          + (f", resuming at {have / 1e6:.0f} MB" if have else ""), flush=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as resp:
        mode = "ab" if have and resp.status == 206 else "wb"
        with open(part, mode) as f:
            done = have if mode == "ab" else 0
            nxt = done + 50e6
            while True:
                b = resp.read(1 << 20)
                if not b:
                    break
                f.write(b)
                done += len(b)
                if done >= nxt:
                    print(f"  {done / 1e6:.0f} / {r['size'] / 1e6:.0f} MB", flush=True)
                    nxt += 50e6
    part.rename(dest)
    return dest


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
        print(f"{r['title']}: {r['file']} already unpacked in the cache ({r['doi']})")
        return d
    cache.mkdir(parents=True, exist_ok=True)
    z = Path(os.environ[r["env_zip"]]).expanduser() if os.environ.get(r["env_zip"]) else cache / r["file"]
    if not z.is_file():
        download(key, z)
    print(f"checking the md5 of {r['file']} ...", flush=True)
    got = md5(z)
    if got != r["md5"]:
        raise RuntimeError(f"md5 of {z.name} is {got}, expected {r['md5']}: delete it and run again")
    print(f"md5 ok ({r['md5']}); unpacking", flush=True)
    if d.exists():
        shutil.rmtree(d)
    with zipfile.ZipFile(z) as zf:
        names = [m for m in zf.namelist() if not m.startswith("__MACOSX/") and not m.endswith(".DS_Store")]
        for m in names:                                   # no absolute paths or '..' in the archive
            if m.startswith("/") or ".." in Path(m).parts:
                raise RuntimeError(f"unsafe path in {r['file']}: {m}")
        zf.extractall(cache, members=names)
    (d / ".md5_ok").write_text(r["md5"] + "\n")
    return d
