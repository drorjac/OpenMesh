# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

This code rebuilds the paper's controlled-experiment results (Sec. 4) and its NYC Mesh link results (Sec. 3 and 5)
from public Zenodo records, using the paper's own links, events and processing, and adds more analyses of the same
data. Every record is downloaded by DOI on the first run and checked against a pinned md5. The only data stored in
this repository are the small files of `data/` (about 3 MB, described below).

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: Artifacts Available, Artifacts Functional, Results Reproduced.

| Record | DOI | File | Size | Used by |
|---|---|---|---|---|
| OpenMesh v2.0.0: NYC Mesh links, ASOS, METAR, GHCN, ten radar days, and its reader `tools/openmesh_tools` | [10.5281/zenodo.23283445](https://doi.org/10.5281/zenodo.23283445) | `openmesh-2.0.0.zip` | 606 MB | both notebooks |
| OpenMesh v1 (the ESSD record): four Fig 11 links with no data in v2.0.0 for those dates | [10.5281/zenodo.15287692](https://doi.org/10.5281/zenodo.15287692) | `OpenMesh.zip` | 14 MB | `02_openmesh_analysis` |
| COSMOS testbed links under snowfall and snow accretion | [10.5281/zenodo.24318736](https://doi.org/10.5281/zenodo.24318736) | `COSMOS_Snow_Data.zip` | 28 MB | `01_experiments` |

## Run

```bash
cd artifacts/sensys27
pip install -r requirements.txt          # Python 3.11
./run_all.sh                             # all three notebooks, headless; or open them in Jupyter and run all cells
```

With Docker:

```bash
docker build -t sensys27-artifact .
docker run --rm -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
```

The Docker engine needs 8 GB of memory (below); with less, the notebook kernel is stopped and the run ends with
"Kernel died".

Figures (PNG and PDF) and the results tables go to `figures/`, and the executed notebooks to `figures/executed/`. The
folder is created by the run and is not part of the repository. To check a run, compare `figures/results_*.csv` with
the expected values and tolerances in the tables below.

**Data options.** The cache folder is `cache/` (git-ignored), or `$SENSYS27_CACHE` if set.
- Already have a zip? Set `OPENMESH_ZIP`, `OPENMESH_V1_ZIP` or `COSMOS_ZIP` to its path. It is md5-checked and
  unpacked, not downloaded.
- Already unpacked? Set `OPENMESH_DATA`, `OPENMESH_V1_DATA` or `COSMOS_DATA` to the folder.
- Until the COSMOS record is published, set `ZENODO_TOKEN` to a token that can read the draft.

**Requirements** (laptop, Apple M-series, records cached):

| | |
|---|---|
| Run time | natively `01_experiments` 20 s, `02_openmesh_analysis` 4-6 min, `03_methods` 4-5 min. In Docker (4 CPUs, 8 GB): build 2 min, run 11 min on the first run, which includes the download (about 650 MB, 3 min here) and the md5 checks and unpacking. |
| Disk | 650 MB of zips plus 950 MB unpacked (the zips can be deleted after the first run); outputs about 10 MB (in `figures/`, created by the run) |
| Memory | about 5 GB at the peak (`02_openmesh_analysis`). With Docker, give the engine 8 GB: Docker Desktop, Settings > Resources; Colima, `colima start --memory 8` |
| Network | only for the downloads; the map's basemap tiles are fetched only if `contextily` is installed (optional) |

## What each item reproduces

Every number is printed next to the paper's value and tolerance, and written to `figures/results_experiments.csv` and
`figures/results_openmesh.csv` with one of three statuses:
- `pass`: within the tolerance;
- `DIFF`: outside it (explained under "Differences from the paper");
- `info`: no paper value, or a qualitative statement of the paper.

### `01_experiments.ipynb`: controlled experiments (Sec. 4), code in `experiments.py`

| Item | Topic (paper) | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| E1 | Snow on a sub-6 GHz radome (Fig 5b) | mean attenuation 1.6 dB (±0.05), max 2.5 dB (exact), lower RSS at all 6 distances | `sub6_radome_snow` |
| E2 | A sub-6 GHz link through a snowstorm (Fig 7a) | samples 480 / 3473 / 179 / 1921 (exact); normal-day mean -62.2 dBm (±0.05); post-storm mean 2.6 dB below the normal day (±0.05); pre-storm 1-99 % range 2.7 dB (±0.1); KS p < 1e-4 | `sub6_snowstorm_cdf` |
| E2 | the same storm, time series (Fig 7b substitute, see below) | RSS with ASOS rate and METAR type | `sub6_snowstorm_timeseries` |
| E3 | 28 GHz behind snow and water (Fig 8a, c) | light snow 0.125 dB, light water 5.5 dB (±0.01); heavy snow and heavy water >= 10 dB | `ka28_snow_and_water` |
| E4 | 60 GHz snow accretion (Fig 9b) | loss from measurement 0 to 17: 4.87 dB (Node 1 Tx), 7.35 dB (Node 2 Tx) (±0.01) | `v60_snow_accretion` |

### `03_methods.ipynb`: working with OpenMesh, step by step, code in `methods.py`

A tutorial on the same data, with no pass / fail checks. It shows the steps behind the paper's figures and common
alternatives: picking links (band, length, area, coverage, one per path); the time series in both sampling eras;
wet / dry classification (gauges, METAR, rolling standard deviation, nearby links with pycomlink); four baselines
and what each does to the post-event (antenna) loss; rain from attenuation with wet-antenna correction and the k-R
power law (pycomlink), against gauges and radar on a rain day and a wet-snow day; and precipitation detection over
a winter, by precipitation type. It uses the OpenSense packages
[pycomlink](https://github.com/pycomlink/pycomlink) and [poligrain](https://github.com/OpenSenseAction/poligrain).
Run time 4-5 min.

### `02_openmesh_analysis.ipynb`: NYC Mesh links (Sec. 3 and 5), code in `openmesh.py`

The notebook has three parts:
1. **The data (D).**
2. **The paper's results, by topic:** the dataset in numbers; a snowstorm across links; multi-band and dual-band
   response; antenna effects (accretion and recovery). Each subsection has three steps:
   - **the links** it uses: a table, a map, and how they were chosen;
   - **the paper's figure**, rebuilt with the paper's links, events and processing (traced to the paper's figure
     scripts) and checked;
   - **your choice:** pick links with filters (band, length, area, coverage, one per path) and run the same
     function.
3. **More with the data (X).**

Functions are named by topic (`snowstorm_links`, `dry_vs_wet_snow`, `two_frequencies`, `cold_snow_recovery`,
`post_event`, `path_length`, `antenna_recovery`). `link_table`, `draw_link_table` and `links_from_table` show the
links of a figure and turn your own pick into the link list these functions take.

| Item | Topic (paper) | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| D1 | Sec 3, Fig 3 | the paths by band, the ASOS gauges and the PWS stations; link counts and lengths per band (the record's `openmesh_tools.plots`) | `network_map`, `link_features_*` |
| D2 | Sec 3, Fig 4 | three winters at JFK (GHCN), the paper's METAR events by type, the ten radar days; per-winter table | `three_winters_weather` |
| D3 | Sec 3 | the record's sampling over time (1-min to Apr 2025, then the polling interval) | `sampling_over_time` |
| A1 | The dataset in numbers (abstract, Sec 3, Table 2) | 372 links, 758 sublinks: 678 sub-6 GHz, 14 K-band, 8 lower V-band, 58 upper V-band; Oct 2023 to Nov 2026 (exact) | table in the notebook |
| A2 | A snowstorm across five V-band links (Fig 10e) | the paper's links, references, window and markers; >= 3 links fade by 10 dB or more (paper: roughly 10-20 dB) | `snowstorm_vband_links` |
| A3 | Dry vs. wet snow across four bands (Fig 11) | the paper's 16 traces (12 from v2.0.0, 4 from OpenMesh v1), spans and markers; upper V-band within 3 dB during the dry snow (before the first METAR mixed report), 10 dB or more in the wet snow | `dry_vs_wet_snow_four_bands` |
| A4 | One path, two frequencies: 5.6 vs. 66 GHz (Fig 12) | rain: ~66 GHz minimum -19.5 dB at 23:15 ET on 5 Mar 2026, 5.6 GHz -4.37 dB; snow: -16.5 dB at 07:45 ET on 14 Dec 2025, 5.6 GHz -4.05 dB (±0.25 dB); ASOS peaks 10.16 and 1.78 mm/h (±0.5) | `one_path_two_frequencies` |
| A5 | Links after a cold snow: slow recovery (Fig 14a) | the paper's five links; >= 3 recover more than 3 h after the snow ends; exactly one (the bottom link) does not recover in the window; air below 0 °C | `cold_snow_slow_recovery` |
| A6 | Attenuation after the event: snow vs. rain (Fig 14b, c) | the paper's method (METAR events, 6-h dry baseline). (b) the paper's link and three events: rain back to <= 1 dB within 1 h; (c) % of link-events attenuated at 0 / 2 / 6 / 12 h for rain, snow and dry weather within ±3 points of the paper (rain 12.6 / 6.5 / 5.3 / 3.8, snow 39.3 / 32.0 / 13.1 / 10.2, dry 1.6 / 2.4 / 2.9 / 2.6); storms 97 (±10) rain, 15 (±3) snow | `post_event_snow_vs_rain` |
| A7 | Path or antenna? Attenuation vs. path length (Fig 15) | the paper's storm parts, intervals and link x storm points; the 8 slopes within ±0.15 dB/km and the 8 means within ±0.3 dB of the paper (e.g. upper V-band during rain +1.05, during snow +0.30 dB/km) | `attenuation_vs_path_length` |
| A6+ | Antenna recovery times (beyond the paper) | recovery time after rain, near-0 °C and cold snow; share attenuated, near-0 °C vs. cold snow | `antenna_recovery_extra` |
| X2 | beyond the paper | rain from the links (ITU-R P.838-3) vs. radar and gauges on the record's radar days; link / ASOS day totals (rain days near 1, the wet-snow day well above) | `link_rain_vs_radar_and_gauges` |
| X3 | beyond the paper | outages per band in dry, light and heavy rain | table in the notebook |

The *your choice* cells write `*_choice*` figures, for example `snowstorm_vband_links_choice`,
`dry_vs_wet_snow_choice_dec2025`, `cold_snow_slow_recovery_choice_next`, `post_event_snow_vs_rain_choice_vhigh` and
`attenuation_vs_path_length_choice`, plus every dual-band event (`one_path_two_frequencies_events.csv`,
`one_path_two_frequencies_gallery`).

Not included, by design: the classifier (Sec. 6: AUC, kappa) and the scatter plots of Fig 13.

## Data used in the paper but not in this artifact

| Source | Used in the paper for | Why not here | Where to get it |
|---|---|---|---|
| NYS Mesonet: precipitation, snow depth, temperature | Figs 7b, 10-12, 14a; the labels, rates and ends behind Figs 14b and 15 | licensed data, not redistributable | by request from the NYS Mesonet ([nysmesonet.org](https://www.nysmesonet.org)) |
| NYS Mesonet camera images | Fig 10a-d | printed in the paper with permission (© NYS Mesonet, University at Albany); not redistributable | NYS Mesonet ([nysmesonet.org](https://www.nysmesonet.org)); the notebook marks the frame times |
| Weather Underground PWS after 2024-07 | Figs 10, 12, 14a, PWS analysis (appendix) | Weather Underground terms | the repository's fetcher `src/fetch_data/weather_underground` (own WU API key needed) |
| Weather Underground PWS 2023-10 to 2024-07 | Fig 11 | *included* for the two Fig 11 events (`data/pws_fig11_2024.csv`) | the full period: the OpenMesh PWS record, [10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286) |

Where the paper needed Mesonet only to pick times, the artifact keeps those times rather than the data. That covers
the end shifts of Fig 14b (in `openmesh.py`) and the selected intervals of Fig 15 (`data/paper_fig15_*.csv`).

## Differences from the paper

The figures are computed from OpenMesh v2.0.0. The paper's analyses read an earlier build of the same network data:
from 2025 on, matched sublinks hold the same values (99-100 %), but in early 2024 the earlier build combined the 1-min
fields differently. Small differences in the numbers come from this.

- **E2, Fig 7a statistics.** These match: the sample counts, the normal-day mean, the post-storm offset and the
  pre-storm range. These differ slightly (rows marked `DIFF`), computed from the published CSV files:

  | | From the CSV files | Paper |
  |---|---|---|
  | Normal-day variance | 1.22 dB² | 0.63 dB² |
  | Storm variance | 4.28 dB² | 4.54 dB² |
  | Normal-day 1-99 % range | 5.54 dB | 6.0 dB |
  | Storm 1-99 % range | 9.25 dB | 9.5 dB |
  | Storm mean | -62.81 dBm | -62.94 dBm |
  | KS statistic | 0.182 | 0.17 |

  *Open: the code behind the paper's values is not in the record; Kevin Hermstein will settle it in his PR.*
- **E2, Fig 7b.** The paper's snowfall rate comes from NYS Mesonet snow depth, which is not public. The notebook draws
  the ASOS precipitation rate (liquid equivalent) and the METAR type instead. The storm phases use the two instants
  that reproduce the paper's sample counts.
- **A2, Fig 10e.** The camera frames are not included. At marker (c) the data show two links still attenuated
  (2-3 dB), and the third (69.1 GHz, 3.3 km) back within 1 dB about an hour earlier, while the paper's text says
  "the top three". *Open: paper wording.*
- **A3, Fig 11.** No Mesonet lines; snow depth comes from GHCN, and T / T_w average ASOS and PWS. The
  shading follows the paper's METAR rule (Sec 3) and differs from the submitted figure, whose spans run about 1 h
  late: Jan mixed phase 08:50-15:30 ET (paper 10:00-16:40), Feb snow from 02:30 ET (paper 03:40). The V-band fades
  start at 08:44 ET, at the start of the mixed phase, and stay within 1 dB during the dry snow before it, so
  "minimal attenuation in cold dry snow" holds.
- **A4, Fig 12.** No Mesonet or PWS lines. The link curves and their minima are the paper's.
- **A5, Fig 14a.** T and T_w come from ASOS (the paper's from Mesonet). The traces, fades and recoveries are the
  paper's.
- **A6, Fig 14b/c.** Panel (b) is the paper's link and events.
  - Panel (c) uses 56 K/V sublinks against the paper's 68: some of the paper's links are not in v2.0.0.
  - All twelve shares are within 3 points of the paper.
  - The rain recovery is checked as A <= 1 dB, since the data are in 1-dB steps.
- **A7, Fig 15.** 15 of 16 numbers are within tolerance. The upper V-band slope after snow is -0.25 dB/km against
  the paper's +0.02. It rests on 18 sublinks against 23, because five of the paper's links have no usable data in
  v2.0.0 for those storms. The mean loss after snow matches (1.45 vs. 1.44 dB).

## The files in `data/`

| File | Content | Used by |
|---|---|---|
| `cml173_vband_65880.csv` + `_meta.csv` | 65.88 GHz radio of the dual-band path cml 173 (CCNY to Sugar Hill, 1.86 km), received at CCNY; 15-min mean level (dBm), 2023-10-29 to 2026-04-30; read as cml 173 `sublink_4` | A4 (Fig 12), A3 choice |
| `storm_2026-02_vband.csv` + `_meta.csv` | A1: 64.8 GHz, 2.9 km; A2: 68.0 GHz, 1.4 km; 6-min level (dBm), 21-24 Feb 2026 | A2 (Fig 10e) |
| `coldsnow_2026-01_vband.csv` + `_meta.csv` | B1-B4: 67.0 GHz 2.1 km, 67.0 GHz 1.6 km, 65.9 GHz 2.8 km, 65.9 GHz 2.2 km; 6-min level (dBm), 24-27 Jan 2026 | A5 (Fig 14a) |
| `pws_fig11_2024.csv`, `pws_metadata.csv` | Weather Underground stations (rain rate and amount, temperature, humidity) for the two Fig 11 events, and the station list. Extract of the OpenMesh PWS record (CC BY-NC 4.0, data from Weather Underground) | A3 (Fig 11), D1 |
| `paper_fig15_parts.csv`, `paper_fig15_steps.csv`, `paper_fig15_points.csv`, `paper_fig15_qc_excluded.csv` | the paper's Fig 15 selection, times and ids only: storm parts and their post-event windows, the selected 10-min steps, the sublink x storm-part points, and the sublinks its quality check dropped | A7 (Fig 15) |

All times are in UTC. The `_meta.csv` files give coordinates, frequency, length, polarization and direction in the
layout of the record's `links_metadata.csv`.

**Why the record lacks the 60 GHz series.**
- All but one are Ubiquiti airFiber 60 LR radios. The record was built from a network-management export with four
  level fields per radio: `rsl`, `rsl_remote`, `rsl_max` and `rsl_remote_max`.
- The airFiber 60 LR reports its 60 GHz level in separate fields (`rsl_60g`, `rsl_60g_remote`), which the export
  did not hold. So no airFiber 60 LR radio reached the build.
- The network has 19 such paths, 14 of them with 60 GHz data. cml 173 is in 2.0.0 only through its 5.56 GHz radio.
- The one exception is B3, a Wave Nano path that is not in 2.0.0 either.

This is a gap in the export, not a selection decision; a later version of the record is planned to add these radios.
Source: NYC Mesh network-management data, the same network and units as the record; CC BY 4.0.

A1 counts the record as published, without these series (58 upper V-band sublinks, as in the paper).

## Layout

```
README.md                    this file
01_experiments.ipynb         Sec 4 (E1-E4): COSMOS record, plus ASOS / METAR from OpenMesh
02_openmesh_analysis.ipynb   Sec 3, 5: the data (D1-D3), the paper (A1-A7, each with "your choice" cells), more (A6+, X2-X3)
03_methods.ipynb             tutorial: picking links, time series, wet / dry, baselines, rain retrieval, detection
common.py                    paths, Zenodo download by DOI (md5 checked), results table
experiments.py               E1-E4
openmesh.py                  the OpenMesh v2.0.0 / v1 readers, PWS, D1-D3, A1-A7 (the paper's methods), X2-X3
methods.py                   helpers of 03_methods (picking, wet / dry, baselines, rain; pycomlink wrappers)
data/                        the series missing from OpenMesh v2.0.0, the Fig 11 PWS, the paper's Fig 15 selection
figures/                     outputs of a run (created by run_all.sh, git-ignored)
requirements.txt, Dockerfile, run_all.sh
cache/                       downloaded records (git-ignored)
```

## Credits and license

COSMOS testbed experiments and data: Kevin Hermstein. `experiments.py` is a first version that follows the record's
`load_dataset.ipynb` (file reading and plot layout). Kevin will review it or replace it with his own analysis code in
a pull request, together with the Fig 7a statistics.

Code: MIT (`LICENSE` at the repository root). Link data in `data/`: NYC Mesh, CC BY 4.0, as the OpenMesh record. PWS in
`data/`: Weather Underground via the OpenMesh PWS record, CC BY-NC 4.0.
