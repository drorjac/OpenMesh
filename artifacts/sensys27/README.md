# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

Code that rebuilds the paper's controlled-experiment results (Sec. 4) and its NYC Mesh link results (Sec. 3 and 5)
from two public Zenodo records, and adds more analyses of the same data. Both are downloaded by DOI on the first run
and checked against a pinned md5;
no dataset file is stored in this repository except the small files of `data/` (2.8 MB, below).

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: Artifacts Available, Artifacts Functional.

| Record | DOI | File | Size | Used by |
|---|---|---|---|---|
| OpenMesh v2.0.0 (NYC Mesh links, ASOS, METAR, GHCN, ten radar days, and its reader `tools/openmesh_tools`) | [10.5281/zenodo.23283445](https://doi.org/10.5281/zenodo.23283445) | `openmesh-2.0.0.zip` | 606 MB | both notebooks |
| COSMOS testbed links under snowfall and snow accretion | [10.5281/zenodo.24318736](https://doi.org/10.5281/zenodo.24318736) | `COSMOS_Snow_Data.zip` | 28 MB | `01_experiments` |

## Run

```bash
cd artifacts/sensys27
pip install -r requirements.txt          # Python 3.11
./run_all.sh                             # both notebooks, headless; or open them in Jupyter and run all cells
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

**Run time** (laptop, Apple M-series, records cached): `01_experiments` 10 s, `02_openmesh_analysis` 8 min (A7 reads
every link for every event, about 3 min). First run: plus the download (about 635 MB) and about 20 s for the md5
checks and unpacking.
**Disk:** 635 MB of zips plus 630 MB unpacked (the zips can be deleted after the first run); outputs about 10 MB.
**Memory:** under 3 GB. **Network:** the map's basemap tiles are fetched only if `contextily` is installed (optional).

## What each item reproduces

Every number is printed next to the paper's value and tolerance and written to `figures/results_experiments.csv` and
`figures/results_openmesh.csv`, with a status: `pass` (within the tolerance), `DIFF` (outside it, explained below) or
`info` (no paper value, or a qualitative statement of the paper).

### `01_experiments.ipynb`: controlled experiments (Sec. 4), code in `experiments.py`

| Item | Paper | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| E1 | Fig 5b: sub-6 GHz, snow on the radome (Sandbox-1) | mean attenuation 1.6 dB (±0.05), max 2.5 dB (exact), lower RSS at all 6 distances | `fig05b_sub6_sandbox` |
| E2 | Fig 7a: 5.87 GHz, storm of 22-23 Feb 2026 (COSMOS NYC) | samples 480 / 3473 / 179 / 1921 (exact); normal-day mean -62.2 dBm (±0.05); post-storm mean 2.6 dB below the normal day (±0.05); pre-storm 1-99 % range 2.7 dB (±0.1); KS p < 1e-4 | `fig07a_sub6_cdf` |
| E2 | Fig 7b (substitute, see below) | RSS with ASOS rate and METAR type | `fig07b_sub6_storm_asos` |
| E3 | Fig 8a, 8c: 28 GHz PAAM, snow / water in a bin | light snow 0.125 dB, light water 5.5 dB (±0.01); heavy snow and heavy water >= 10 dB | `fig08_paam_28ghz` |
| E4 | Fig 9b: 60 GHz Terragraph, snow accretion | loss from measurement 0 to 17: 4.87 dB (Node 1 Tx), 7.35 dB (Node 2 Tx) (±0.01) | `fig09b_terragraph_60ghz` |

### `02_openmesh_analysis.ipynb`: NYC Mesh links (Sec. 3 and 5), code in `openmesh.py`

The notebook has three parts: the data (D), the paper's results (A), more with the data (A5+, X).

| Item | Paper | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| D1 | Sec 3, Fig 3 | the paths by band, the ASOS gauges and the PWS stations (`data/pws_metadata.csv`); link counts and lengths per band (the record's `openmesh_tools.plots`) | `d1_network_map`, `d1_link_features_*` |
| D2 | Sec 3, Fig 4 | three winters at JFK (GHCN), the ASOS events by type, the ten radar days; per-winter table | `d2_weather_overview` |
| D3 | Sec 3 | the record's sampling over time (1-min to Apr 2025, then the polling interval) | `d3_sampling` |
| A1 | Abstract, Sec 3, Table 2 | 372 links, 758 sublinks: 678 sub-6 GHz, 14 K-band, 8 lower V-band, 58 upper V-band; Oct 2023 to Nov 2026 (exact) | table in the notebook |
| A2 | Fig 10e: five upper V-band links, 22-24 Feb 2026 | the five links fade together during the snowfall, >= 3 of them by 10 dB or more (paper: roughly 10-20 dB) | `fig10e_storm_vband` |
| A3 | Fig 11: four bands, dry (15-17 Jan 2024) vs. wet / mixed (12-14 Feb 2024) snow | upper V-band fade during dry snow (Jan, before the first METAR mixed report) within 3 dB; during wet snow (Feb) 10 dB or more; ASOS and PWS totals printed | `fig11_multiband` |
| A4 | Fig 12: dual-band path, 5.6 vs. ~66 GHz | rain: ~66 GHz minimum -19.5 dB at 23:15 ET on 5 Mar 2026, 5.6 GHz -4.37 dB; snow: -16.5 dB at 07:45 ET on 14 Dec 2025, 5.6 GHz -4.05 dB (±0.25 dB); ASOS peaks 10.16 and 1.78 mm/h (±0.5) | `fig12_dualband` |
| A6 | Fig 14a: V-band links after the cold snow of 25-26 Jan 2026 | at least 3 of the 5 links recover more than 3 h after the snow ends | `fig14a_cold_snow_links` |
| A5 | Fig 14b, 14c: post-event attenuation | (b) at +6 h after the end: dry snow > wet snow > rain; (c) share of attenuated link-events higher after snow than after rain at 0, 3, 6 and 12 h. Values next to the paper's (~40 / 13 % at the end, ~10 / 4 % at +12 h) are printed | `fig14bc_post_event` |
| A7 | Fig 15: attenuation vs. path length | upper V-band slope during the event larger in rain than in snow (paper +1.05 vs. +0.30 dB/km); after the event all slopes flatter than that rain slope. All slopes and median losses printed | `fig15_post_len` |
| A5+ | beyond the paper | recovery time after rain, wet snow and dry snow; share attenuated, wet vs. dry snow | `fig14x_antenna_extra` |
| X1 | beyond the paper | every event both radios of the dual-band path cover (89) | `dualband_events.csv`, `dualband_gallery` |
| X2 | beyond the paper | rain from the links (ITU-R P.838-3) vs. radar and gauges on the record's radar days; link / ASOS day totals printed (rain days near 1, the wet-snow day well above) | `x2_accumulation` |
| X3 | beyond the paper | outages per band in dry, light and heavy rain (table) | table in the notebook |

Not included, by design: the classifier (Sec. 6: AUC, kappa) and the scatter plots of Fig 13.

## Data used in the paper but not in this artifact

| Source | Used in the paper for | Why not here | Where to get it |
|---|---|---|---|
| NYS Mesonet: precipitation, snow depth, temperature | Figs 7b, 10-12, 14, event ends of Figs 14-15 | licensed data, not redistributable | by request from the NYS Mesonet ([nysmesonet.org](https://www.nysmesonet.org)) |
| NYS Mesonet camera images | Fig 10a-d | printed in the paper with permission (© NYS Mesonet, University at Albany); not redistributable | NYS Mesonet ([nysmesonet.org](https://www.nysmesonet.org)); the notebook marks the frame times |
| Weather Underground PWS after 2024-07 | Figs 10, 12, PWS analysis (appendix) | Weather Underground terms | the repository's fetcher `src/fetch_data/weather_underground` (own WU API key needed) |
| Weather Underground PWS 2023-10 to 2024-07 | Fig 11 | *included* for the two Fig 11 events (`data/pws_fig11_2024.csv`) | the full period: the OpenMesh PWS record, [10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286) |

## Differences from the paper

- **E2, Fig 7a statistics.** The sample counts, the normal-day mean, the post-storm offset and the pre-storm range
  match. The variances (normal day 1.22 vs. 0.63 dB², storm 4.28 vs. 4.54 dB²), the two 1-99 % ranges (5.54 vs. 6.0,
  9.25 vs. 9.5 dB), the storm mean (-62.81 vs. -62.94 dBm) and the KS statistic (0.182 vs. 0.17) computed from the
  published CSV files differ slightly (rows marked `DIFF`). *Open: the code behind the paper's values is not in the
  record; Kevin Hermstein will settle it in his PR.*
- **E2, Fig 7b.** The paper's snowfall rate comes from NYS Mesonet snow depth (not public). The notebook draws the
  ASOS precipitation rate (liquid equivalent) and the METAR type from the OpenMesh record instead; the storm phases
  use the two instants that reproduce the paper's sample counts.
- **A2, Fig 10e.** Two of the five links (64.8 GHz 2.9 km, 68.0 GHz 1.4 km) are not in OpenMesh v2.0.0 and come from
  `data/`. The camera frames (a)-(d) are not included; their times are marked. At marker (c) the data
  show two links still attenuated (2-3 dB) and the third (69.1 GHz, 3.3 km) back within 1 dB, while the paper's text
  says "the top three". *Open: paper wording.*
- **A3, Fig 11.** Precipitation and temperature from ASOS and PWS, snow depth from GHCN (no Mesonet); the lower
  V-band shows one trace (the paper's second trace is an OpenMesh v1 link with no data in v2.0.0 for these dates);
  the precipitation-type shading is derived hourly from METAR. The notebook lists every difference under the figure.
  The paper's hand-set shading starts the Jan mixed phase at 10:00 ET, but METAR reports freezing rain and ice pellets
  from 08:10 ET (13:10 UTC). The V-band fades (9.6 and 13 dB) start after 08:40 ET, in the mixed phase. Before it,
  during the dry snow, they stay within 1.2 dB. So the paper's "minimal attenuation in cold dry snow" holds, but its
  shading edge is about 2 h late.
- **A4, Fig 12.** Precipitation is ASOS only. The link curves and their minima are the paper's (all checks pass).
- **A5, Fig 14.** The paper times the event ends with NYS Mesonet gauges and labels events with its classifier
  pipeline; here events, types and ends come from ASOS and METAR only, with the rules written out in
  `openmesh.py` (section A5). The sublinks kept (57 vs. 68) and the shares therefore differ a little; the ordering the
  paper reports holds.

## The files in `data/`

**PWS for Fig 11.** `pws_fig11_2024.csv`: the Weather Underground stations (rain in mm per 5 min, temperature) for the
two Fig 11 events (15-17 Jan and 12-14 Feb 2024, UTC), and `pws_metadata.csv` (station list, also drawn on the map in
D1). Extract of the OpenMesh PWS record ([10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286)); license
CC BY-NC 4.0, data from Weather Underground.

### 60 GHz series missing from OpenMesh v2.0.0

The figures need three 60 GHz series that OpenMesh v2.0.0 does not hold. They are kept here in the record's units,
with times in UTC, and are marked *additional* wherever they are used.

| File | Series | Period | Used by |
|---|---|---|---|
| `cml173_vband_65880.csv` + `_meta.csv` | 65.88 GHz radio of the dual-band path cml 173 (CCNY to Sugar Hill, 1.86 km), received at CCNY (direction B); 15-min mean level (dBm) and sample count | 2023-10-29 to 2026-04-30 | A3, A4 |
| `storm_2026-02_vband.csv` + `_meta.csv` | A1: 64.8 GHz, 2.9 km; A2: 68.0 GHz, 1.4 km (Brooklyn); the network's 6-min level (dBm) | 2026-02-21 to 24 | A2 |

The `_meta.csv` files give coordinates, frequency, length, polarization and direction in the layout of the record's
`links_metadata.csv`.

**Why the record lacks them.** All three are Ubiquiti airFiber 60 LR radios.
- The record was built from a network-management export with four level fields per radio: `rsl`, `rsl_remote`,
  `rsl_max` and `rsl_remote_max`. Most radios (the Wave family, LBE, airFiber 60 XR) report their link level there.
- The airFiber 60 LR reports its 60 GHz level in separate fields (`rsl_60g`, `rsl_60g_remote`) and uses `rsl` for its
  5 GHz backup. The export did not hold those fields, so no airFiber 60 LR radio reached the build.
- The network has 19 such paths; 14 of them have 60 GHz data.
- cml 173 is in 2.0.0 only because the same path also carries a 5.56 GHz radio; its 60 GHz slots are empty.

This is a gap in the export, not a selection decision, and a later version of the record is planned to add these radios.

**How they are merged.**
- **cml 173:** read as `sublink_4`, the slot 2.0.0 uses for direction B of a path's second radio. Its other
  direction is empty from Sep 2025 and is not included. The source samples about every minute, except about every hour
  from Aug 2024 to Aug 2025, hence the 15-min means.
- **A1, A2:** these paths are not in 2.0.0 at all, so they keep their own ids.
- **Counts:** A1 counts the record as published, without these series (58 upper V-band sublinks, as in the paper).

Source: NYC Mesh network-management data, the same network and units as the record. License: CC BY 4.0, as the record's
link data.

- **A6, Fig 14a.** The paper's five links come from the network's raw archive; three are airFiber 60 LR radios missing
  from 2.0.0. The notebook picks the five upper V-band paths of the record with the deepest fade (about 4-5 dB over
  2 h, against about 10 dB in the paper); the persistence after the snow holds.
- **A7, Fig 15.** Events and ends from ASOS / METAR instead of the paper's 30-min labels: upper V-band slopes +1.38
  dB/km in rain and +0.37 dB/km in snow (paper +1.05 and +0.30), mean rates 4.2 and 1.6 mm/h (paper 4.8 and 2.0).

## Layout

```
README.md                    this file
01_experiments.ipynb         Sec 4 (E1-E4): COSMOS record, plus ASOS / METAR from OpenMesh
02_openmesh_analysis.ipynb   Sec 3, 5: the data (D1-D3), the paper (A1-A7), more (A5+, X1-X3)
common.py                    paths, Zenodo download by DOI (md5 checked), results table
experiments.py               E1-E4
openmesh.py                  the OpenMesh reader (via the record's tools/openmesh_tools), PWS, D1-D3, A1-A7, X1-X3
data/                        the 60 GHz series missing from OpenMesh v2.0.0, and the PWS of the Fig 11 events
figures/                     outputs; our run is committed for comparison (figures/executed/ is git-ignored)
requirements.txt, Dockerfile, run_all.sh
cache/                       downloaded records (git-ignored)
```

## Credits and license

COSMOS testbed experiments and data: Kevin Hermstein. `experiments.py` is a first version that follows the record's
`load_dataset.ipynb` (file reading and plot layout); Kevin will review it or replace it with his own analysis code in
a pull request, together with the Fig 7a statistics.
repository root). Data in `data/`: NYC Mesh link data, CC BY 4.0, as the OpenMesh record.
