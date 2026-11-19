# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

Code that rebuilds the paper's controlled-experiment results (Sec. 4) and its NYC Mesh link results (Sec. 3 and 5)
from two public Zenodo records. Both are downloaded by DOI on the first run and checked against a pinned md5;
no dataset file is stored in this repository except the three short series of `data/additional/` (1.3 MB, below).

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: Artifacts Available, Artifacts Functional.

| Record | DOI | File | Size | Used by |
|---|---|---|---|---|
| OpenMesh v2.0.0 (NYC Mesh links, ASOS, METAR, GHCN) | [10.5281/zenodo.23283445](https://doi.org/10.5281/zenodo.23283445) | `openmesh-2.0.0.zip` | 606 MB | both notebooks |
| COSMOS testbed links under snowfall and snow accretion | [10.5281/zenodo.24318736](https://doi.org/10.5281/zenodo.24318736) | `COSMOS_Snow_Data.zip` | 28 MB | `01_experiments` |

## Run

```bash
cd paper/sensys27
pip install -r requirements.txt          # Python 3.11
./run_all.sh                             # both notebooks, headless; or open notebooks/ in Jupyter and run all cells
```

With Docker:

```bash
docker build -t sensys27-artifact .
docker run --rm -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
```

Figures (PNG and PDF) and the results tables go to `figures/`; the executed notebooks to `figures/executed/`.
`figures/` in the repository holds the outputs of our own run, so a run can be compared with them file by file.

**Data options.** Cache folder: `cache/` (git-ignored), or `$SENSYS27_CACHE`. Already have a zip? Set `OPENMESH_ZIP` /
`COSMOS_ZIP` to its path (md5-checked and unpacked, not downloaded). Already unpacked? Set `OPENMESH_DATA` /
`COSMOS_DATA` to the folder. Until the COSMOS record is published, set `ZENODO_TOKEN` to a token that can read the draft.

**Run time** (laptop, Apple M-series, records cached): `01_experiments` 10 s, `02_openmesh_analysis` 80 s. First run:
plus the download (about 640 MB) and about 15 s for the md5 checks and unpacking.
**Disk:** 640 MB of zips plus 630 MB unpacked (the zips can be deleted after the first run); outputs about 5 MB.
**Memory:** under 4 GB.

## What each item reproduces

Every number is printed next to the paper's value and tolerance and written to `figures/results_experiments.csv` and
`figures/results_openmesh.csv`, with a status: `pass` (within the tolerance), `DIFF` (outside it, explained below) or
`info` (no paper value, or a qualitative statement of the paper).

### `notebooks/01_experiments.ipynb`: controlled experiments (Sec. 4), module `sensys27/cosmos.py`

| Item | Paper | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| E1 | Fig 5b: sub-6 GHz, snow on the radome (Sandbox-1) | mean attenuation 1.6 dB (±0.05), max 2.5 dB (exact), lower RSS at all 6 distances | `fig05b_sub6_sandbox` |
| E2 | Fig 7a: 5.87 GHz, storm of 22-23 Feb 2026 (COSMOS NYC) | samples 480 / 3473 / 179 / 1921 (exact); normal-day mean -62.2 dBm (±0.05); post-storm mean 2.6 dB below the normal day (±0.05); pre-storm 1-99 % range 2.7 dB (±0.1); KS p < 1e-4 | `fig07a_sub6_cdf` |
| E2 | Fig 7b (substitute, see below) | RSS with ASOS rate and METAR type | `fig07b_sub6_storm_asos` |
| E3 | Fig 8a, 8c: 28 GHz PAAM, snow / water in a bin | light snow 0.125 dB, light water 5.5 dB (±0.01); heavy snow and heavy water >= 10 dB | `fig08_paam_28ghz` |
| E4 | Fig 9b: 60 GHz Terragraph, snow accretion | loss from measurement 0 to 17: 4.87 dB (Node 1 Tx), 7.35 dB (Node 2 Tx) (±0.01) | `fig09b_terragraph_60ghz` |

### `notebooks/02_openmesh_analysis.ipynb`: NYC Mesh links (Sec. 3 and 5), modules `sensys27/a*.py`

| Item | Paper | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| A1 | Abstract, Sec 3, Table 2 | 372 links, 758 sublinks: 678 sub-6 GHz, 14 K-band, 8 lower V-band, 58 upper V-band; Oct 2023 to Nov 2026 (exact) | table in the notebook |
| A2 | Fig 10e: five upper V-band links, 22-24 Feb 2026 | the five links fade together during the snowfall, >= 3 of them by 10 dB or more (paper: roughly 10-20 dB) | `fig10e_storm_vband` |
| A3 | Fig 11: four bands, dry (15-17 Jan 2024) vs. wet / mixed (12-14 Feb 2024) snow | upper V-band fade during dry snow (Jan, before the first METAR mixed report) within 3 dB; during wet snow (Feb) 10 dB or more; per-trace minima printed | `fig11_multiband` |
| A4 | Fig 12: dual-band path, 5.6 vs. ~66 GHz | rain: ~66 GHz minimum -19.5 dB at 23:15 ET on 5 Mar 2026, 5.6 GHz -4.37 dB; snow: -16.5 dB at 07:45 ET on 14 Dec 2025, 5.6 GHz -4.05 dB (±0.25 dB); ASOS peaks 10.16 and 1.78 mm/h (±0.5) | `fig12_dualband` |
| A4+ | not in the paper: all 89 events both radios cover | informational | `dualband_events.csv`, `dualband_gallery` |
| A5 | Fig 14b, 14c: post-event attenuation | (b) at +6 h after the end: dry snow > wet snow > rain; (c) share of attenuated link-events higher after snow than after rain at 0, 3, 6 and 12 h. Values next to the paper's (~40 / 13 % at the end, ~10 / 4 % at +12 h) are printed | `fig14bc_post_event` |

Not included, by design: the classifier (Sec. 6: AUC, kappa), personal weather stations, NYS Mesonet data and camera
images, and the scatter plots.

## Differences from the paper

- **E2, Fig 7a statistics.** The sample counts, the normal-day mean, the post-storm offset and the pre-storm range
  match. The variances (normal day 1.22 vs. 0.63 dB², storm 4.28 vs. 4.54 dB²), the two 1-99 % ranges (5.54 vs. 6.0,
  9.25 vs. 9.5 dB), the storm mean (-62.81 vs. -62.94 dBm) and the KS statistic (0.182 vs. 0.17) computed from the
  published CSV files differ slightly (rows marked `DIFF`). *Open: to be settled with the experiment team.*
- **E2, Fig 7b.** The paper's snowfall rate comes from NYS Mesonet snow depth (not public). The notebook draws the
  ASOS precipitation rate (liquid equivalent) and the METAR type from the OpenMesh record instead; the storm phases
  use the two instants that reproduce the paper's sample counts.
- **A2, Fig 10e.** Two of the five links (64.8 GHz 2.9 km, 68.0 GHz 1.4 km) are not in OpenMesh v2.0.0 and come from
  `data/additional/`. The camera frames (a)-(d) are not included; their times are marked. At marker (c) the data
  show two links still attenuated (2-3 dB) and the third (69.1 GHz, 3.3 km) back within 1 dB, while the paper's text
  says "the top three". *Open: paper wording.*
- **A3, Fig 11.** Precipitation, temperature and snow depth from ASOS / GHCN only (no Mesonet, no PWS); the lower
  V-band shows one trace (the paper's second trace is an OpenMesh v1 link with no data in v2.0.0 for these dates);
  the precipitation-type shading is derived hourly from METAR. The notebook lists every difference under the figure.
  The paper's hand-set shading starts the Jan mixed phase at 10:00 ET, but METAR reports freezing rain and ice pellets
  from 08:10 ET (13:10 UTC). The V-band fades (9.6 and 13 dB) start after 08:40 ET, in the mixed phase. Before it,
  during the dry snow, they stay within 1.2 dB. So the paper's "minimal attenuation in cold dry snow" holds, but its
  shading edge is about 2 h late.
- **A4, Fig 12.** Precipitation is ASOS only. The link curves and their minima are the paper's (all checks pass).
- **A5, Fig 14.** The paper times the event ends with NYS Mesonet gauges and labels events with its classifier
  pipeline; here events, types and ends come from ASOS and METAR only, with the rules written out in
  `sensys27/a5_accretion.py`. The sublinks kept (57 vs. 68) and the shares therefore differ a little; the ordering the
  paper reports holds.

## Data missing from OpenMesh v2.0.0 (provided in `data/additional/`)

All three are airFiber 60 LR radios. These radios report their 60 GHz level in separate fields that the export
behind the record does not hold, so none of the 19 such paths in the network reached 2.0.0. The details are in
[`data/additional/README.md`](data/additional/README.md). The figures need three of these series, taken from the same
network's 60 GHz level field:

| File | Content | Used by |
|---|---|---|
| `cml173_vband_65880.csv`, `cml173_vband_meta.csv` | the 65.88 GHz radio of the dual-band path cml 173 (1.86 km), 15-min means, Oct 2023 to Apr 2026; merged as cml 173 `sublink_4` (direction B) | A3, A4 |
| `storm_2026-02_vband.csv`, `storm_2026-02_vband_meta.csv` | two 60 GHz paths absent from 2.0.0 (A1: 64.8 GHz 2.9 km; A2: 68.0 GHz 1.4 km), the network's 6-min level, 21-24 Feb 2026 | A2 |

A1 counts the record as published (58 upper V-band sublinks, as in the paper).

## Layout

```
README.md, requirements.txt, Dockerfile, run_all.sh
notebooks/01_experiments.ipynb        Sec 4 (E1-E4)
notebooks/02_openmesh_analysis.ipynb  Sec 3, 5 (A1-A5)
sensys27/   zenodo.py (DOI download, md5), cosmos.py (E1-E4), load.py (OpenMesh reader + additional series),
            a1_dataset.py, a2_storm.py, a3_multiband.py, a4_dualband.py, a5_accretion.py, results.py
data/additional/   the three series above
figures/           outputs (our run is committed for comparison); figures/executed/ is git-ignored
cache/             downloaded records (git-ignored)
```

## Credits and license

Analysis code and the COSMOS testbed data: Kevin Hermstein (COSMOS experiments, `cosmos.py` follows the record's
`load_dataset.ipynb`). OpenMesh record and the link analysis: the OpenMesh authors. Code: MIT (`LICENSE` at the
repository root). Data in `data/additional/`: NYC Mesh link data, CC BY 4.0, as the OpenMesh record.
