# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

This code rebuilds the paper's controlled-experiment results (Sec. 4) and its NYC Mesh link results (Sec. 3 and 5)
from public Zenodo records, using the paper's own links, events and processing, and adds more analyses of the same
data. Every record is downloaded by DOI on the first run and checked against a pinned md5. The only data stored in
this repository are the small files of `data/` (about 3 MB, described below).

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: Artifacts Available, Artifacts Evaluated - Functional. The notebooks recompute key numbers of the
paper from the public records and compare each with the paper's value and tolerance (`figures/results_*.csv`). This
shows that the artifact produces the paper's results and how to work with the data; it is not a claim for the Results
Reproduced badge (some inputs cannot be redistributed, Sec. 6 is not included, and 5 values differ on OpenMesh 2.1.0,
as explained below).

| Record | DOI | File | Size | Used by |
|---|---|---|---|---|
| OpenMesh v2.1.0: NYC Mesh links, ASOS, METAR, GHCN, ten radar days, and its reader `tools/openmesh_tools` | [10.5281/zenodo.24364841](https://doi.org/10.5281/zenodo.24364841) | `openmesh-2.1.0.zip` | 605 MB | all four notebooks |
| OpenMesh v1 (the ESSD record): four Fig 11 links with no data in OpenMesh 2 for those dates | [10.5281/zenodo.15287692](https://doi.org/10.5281/zenodo.15287692) | `OpenMesh.zip` | 14 MB | `02_openmesh_analysis` |
| OpenMesh PWS: 37 Weather Underground personal weather stations, 2023-10 to 2024-07 (CC BY-NC 4.0) | [10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286) | `PWS_NYC_WU.zip` | 15 MB | `04_storm_workflow` |
| COSMOS testbed links under snowfall and snow accretion | [10.5281/zenodo.24318736](https://doi.org/10.5281/zenodo.24318736) | `COSMOS_Snow_Data.zip` | 28 MB | `01_experiments` |

## Run

```bash
cd artifacts/sensys27
pip install -r requirements.txt          # Python 3.11
./run_all.sh                             # all four notebooks, headless; or open them in Jupyter and run all cells
```

The native install needs Linux or macOS 14 or newer (some pinned packages have no wheels for older macOS); otherwise
use Docker, the reference environment.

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
- The PWS record of `04_storm_workflow`: `PWS_ZIP` / `PWS_DATA`, as above.

**The record's own notebooks.** The OpenMesh zip has three notebooks of its own, unpacked with it into
`cache/openmesh-2.1.0/tools/notebooks/`: `00_quickstart` (open the files, one event and one link next to the nearest
gauge), `01_data_overview` (the network, coverage and data quality) and `02_analysis` (links, gauges and radar in rain
and snow). They are not part of the paper's checks and run as they are, from that folder.

**Requirements** (laptop, Apple M-series, records cached):

| | |
|---|---|
| Run time | natively `01_experiments` 20 s (the first run also downloads the records, about 5 min, so it looks idle for a while), `02_openmesh_analysis` 4-6 min, `03_methods` 4-5 min, `04_storm_workflow` 1-2 min. In Docker (4 CPUs, 8 GB): build 2 min, run 11 min on the first run, which includes the download (about 650 MB, 3 min here) and the md5 checks and unpacking. |
| Disk | 650 MB of zips plus 950 MB unpacked (the zips can be deleted after the first run); outputs about 10 MB (in `figures/`, created by the run) |
| Memory | about 5 GB at the peak (`02_openmesh_analysis`). With Docker, give the engine 8 GB: Docker Desktop, Settings > Resources; Colima, `colima start --memory 8` |
| Network | only for the downloads; the map's basemap tiles are fetched only if `contextily` is installed (optional) |

## What each item reproduces

Every number is printed next to the paper's value and tolerance, and written to `figures/results_experiments.csv` and
`figures/results_openmesh.csv` with one of three statuses:
- `pass`: within the tolerance;
- `DIFF`: outside it;
- `info`: no paper value, or a qualitative statement of the paper.

### `01_experiments.ipynb`: controlled experiments (Sec. 4), code in `experiments.py`

| Item | Topic (paper) | Expected (paper value, tolerance) | Output |
|---|---|---|---|
| E1 | Snow on a sub-6 GHz radome (Fig 5b) | mean attenuation 1.6 dB (±0.05), max 2.5 dB (exact), lower RSS at all 6 distances | `sub6_radome_snow` |
| E2 | A sub-6 GHz link through a snowstorm (Fig 7a) | samples 480 / 3473 / 179 / 1921 (exact); normal day mean -62.25 dBm, variance 1.22 dB², 1-99 % range 5.5 dB; storm -62.81 dBm, 4.28 dB², 9.3 dB; pre-storm range 2.6 dB; post-storm mean 2.6 dB below the normal day (means and variances ±0.05, ranges ±0.1); KS statistic 0.18 (±0.005), p < 1e-4 | `sub6_snowstorm_cdf` |
| E2 | the same storm, time series (Fig 7b, with the ASOS rate in place of the NYS Mesonet snowfall rate) | RSS with ASOS rate and METAR type | `sub6_snowstorm_timeseries` |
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

### `04_storm_workflow.ipynb`: one storm, start to end (beyond the paper), code in `storms.py`

No pass / fail checks. Three storms the paper does not plot, each from start to end: a rain storm (23 March 2024),
a wet-snow day (13 February 2024) and the cold snow of 25-26 January 2026, when the network had 55 V-band paths.
1. maps: the network by band, the ASOS gauges, the PWS and the radar grid;
2. choosing links for a storm with four checks (coverage, noise when dry, stuck values, level steps);
3. the storm across the network (median attenuation per band, every 60 GHz path) and on one path, both directions;
4. baselines (rolling median, dry median, pycomlink's constant) and what each does to the storm total; recovery
   after the storm against a fixed pre-storm baseline;
5. rain from the links against the MRMS radar along the same paths, the nearest ASOS gauge and the nearest checked
   PWS, as time series, totals by path length (with and without a wet-antenna correction) and a map;
6. the personal weather stations: the OpenSense checks of [pypwsqc](https://github.com/OpenSenseAction/pypwsqc)
   (faulty zeros, high influx, station outlier) over 8 months, and whether the flagged stations are worse;
7. snow: the same chain on the wet-snow day (with the METAR class and the KOKX hydrometeor class along a path), link
   detection on rain vs. snow, and how long the 60 GHz paths take to recover after rain, wet snow and cold snow.

Data: OpenMesh v2.1.0 and the OpenMesh PWS record (both by DOI). Run time 1-2 min.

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
| A1 | The dataset in numbers (abstract, Sec 3, Table 2) | 376 links, 773 sublinks: 629 sub-6 GHz, 14 K-band, 19 lower V-band, 111 upper V-band (V60 split at 63 GHz); Oct 2023 to Nov 2026 (exact) | table in the notebook |
| A2 | A snowstorm across five V-band links (Fig 10e) | the paper's links, references, window and markers; >= 3 links fade by 10 dB or more (paper: roughly 10-20 dB) | `snowstorm_vband_links` |
| A3 | Dry vs. wet snow across four bands (Fig 11) | the paper's 16 traces (12 from the record, 4 from OpenMesh v1), spans and markers; upper V-band within 3 dB during the dry snow (before the first METAR mixed report), 10 dB or more in the wet snow | `dry_vs_wet_snow_four_bands` |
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

## The files in `data/`

| File | Content | Used by |
|---|---|---|
| `cml173_vband_65880.csv` | the paper's series of the 65.88 GHz radio of cml 173 (CCNY to Sugar Hill, 1.86 km), received at Sugar Hill = the record's cml 173 `sublink_3`; 15-min mean level (dBm), 2023-10-29 to 2026-04-30. The record keeps fewer minutes of it: 67 % of these 15-min means equal the record's | A4 (Fig 12) |
| `cml381_s1_ap_2023-10_2024-04.csv.gz` | cml 381 `sublink_1` (66.96 GHz, 1.82 km) before the record's first value on 2024-04-03: the access point's own series (OpenMesh 2.0.0 cml 18 `sublink_1`), 1-min level (dBm), 2023-10-29 to 2024-04-02. A best guess of its path, below | A6 (Fig 14b), A7 (Fig 15), `03_methods` |
| `storm_2026-02_vband.csv` + `_meta.csv` | A1: 64.8 GHz, 2.9 km, the paper's series (both directions of cml 391, mixed); 6-min level (dBm), 21-24 Feb 2026 | A2 (Fig 10e) |
| `coldsnow_2026-01_vband.csv` + `_meta.csv` | B3: 65.9 GHz 2.8 km (Wave Nano, not in the record); B4: 65.9 GHz 2.2 km, the paper's series (both directions of cml 388, mixed); 6-min level (dBm), 24-27 Jan 2026 | A5 (Fig 14a) |
| `pws_fig11_2024.csv`, `pws_metadata.csv` | Weather Underground stations (rain rate and amount, temperature, humidity) for the two Fig 11 events, and the station list. Extract of the OpenMesh PWS record (CC BY-NC 4.0, data from Weather Underground) | A3 (Fig 11), D1 |
| `paper_fig15_parts.csv`, `paper_fig15_steps.csv`, `paper_fig15_points.csv`, `paper_fig15_qc_excluded.csv` | the paper's Fig 15 selection, times and ids only: storm parts and their post-event windows, the selected 10-min steps, the sublink x storm-part points, and the sublinks its quality check dropped | A7 (Fig 15) |

All times are in UTC. The `_meta.csv` files give coordinates, frequency, length, polarization and direction in the
layout of the record's `links_metadata.csv`.

**Why these series are in `data/`.** OpenMesh 2.1.0 holds the 60 GHz radios that 2.0.0 lacked (its export did not
carry the airFiber 60 LR's 60 GHz level), so the figures read them from the record: Fig 10e cml 375, Fig 14a cml 279
and 386. `data/` keeps only what the record does not hold as the paper used it:
- cml 173 at 65.88 GHz: the paper's 15-min series of the record's cml 173 `sublink_3`, from more minutes than the
  record keeps.
- A1 and B4: the paper's series of the record's cml 391 and 388. They switch between the path's two directions in
  blocks of hours (every value equals one of the two directions in the record), a mix from the earlier archive the
  paper read; the record holds each direction separately. The figures use the paper's series.
- B3: a Wave Nano path that is not in the record.
- cml 381 before 2024-04-03. OpenMesh 2.0.0 put the access point 5916's own series on its path to one station (cml 18,
  1.30 km, Fig 14b and one Fig 15 point in the paper). The access point serves four stations, and its own series
  belongs to none of them alone, so 2.1.0 drops it. Of the four paths it matches cml 381 (to station 155, 1.82 km)
  best: where both exist, 69 % of 148 k minutes within 1 dB, median difference -1 dB, correlation 0.93 (the 1.30 km
  path: 0-4 %, +13 dB). So the artifact reads it as cml 381 `sublink_1` before that path's own data start. A best
  guess of the path, not a measured assignment.

Source: NYC Mesh network-management data, the same network and units as the record; CC BY 4.0.

## OpenMesh 2.1.0 and the paper's numbers

The paper's figure numbers were computed on OpenMesh 2.0.0; its dataset counts (A1: 376 / 773, Table 2) are those of
2.1.0. 2.1.0 adds radios, drops 21 5 GHz links and 19 single directions that show no response to rain, and corrects
three paths (cml 18, 20, 25). On 2.1.0, 5 rows of `results_openmesh.csv` are outside the paper's tolerance (`DIFF`);
every figure keeps the paper's links, events and processing.

| Item | Paper (2.0.0) | 2.1.0 | Why |
|---|---|---|---|
| A6 (c) snow, % attenuated at +0 h / +12 h | 39.3 / 10.2 | 43.7 / 13.5 | 101 K / V sublinks instead of 56 (the paper: 68) |
| A6 (c) storms rain / snow | 97 / 15 | 112 / 22 | storms with at least one qualifying sublink, more sublinks |
| A7 upper V-band, during snow: slope | +0.30 dB/km | +0.57 dB/km | cml 20 (a new radio on a 111 m path in 2.1.0, 621 m in 2.0.0), cml 25 (directions corrected) and the access-point series (above) change three of the 18 points; the mean (3.28 vs 3.31 dB) and the other 15 slopes and means pass |

The A7 slope after snow, outside the tolerance on 2.0.0 (-0.25 vs +0.02 dB/km), passes on 2.1.0 (-0.05). 783 of the
paper's 11,059 Fig 15 points are on removed 5 GHz sublinks and drop out (`paper_fig15_points()`); the 5 GHz slopes and
means still pass.

## Layout

```
README.md                    this file
01_experiments.ipynb         Sec 4 (E1-E4): COSMOS record, plus ASOS / METAR from OpenMesh
02_openmesh_analysis.ipynb   Sec 3, 5: the data (D1-D3), the paper (A1-A7, each with "your choice" cells), more (A6+, X2-X3)
03_methods.ipynb             tutorial: picking links, time series, wet / dry, baselines, rain retrieval, detection
04_storm_workflow.ipynb      one storm start to end: maps, link checks, zoom-in, baselines and recovery, rain vs radar /
                             gauges / PWS, PWS checks, snow (no checks against the paper)
common.py                    paths, Zenodo download by DOI (md5 checked), results table
experiments.py               E1-E4
openmesh.py                  the OpenMesh v2.1.0 / v1 readers, PWS, D1-D3, A1-A7 (the paper's methods), X2-X3
methods.py                   helpers of 03_methods (picking, wet / dry, baselines, rain; pycomlink wrappers)
storms.py                    helpers of 04_storm_workflow (window checks, baselines, recovery, radar along paths, PWS checks)
data/                        the few series the record lacks or holds in part, the Fig 11 PWS, the paper's Fig 15 selection
figures/                     outputs of a run (created by run_all.sh, git-ignored)
requirements.txt, Dockerfile, run_all.sh
cache/                       downloaded records (git-ignored); the OpenMesh record's own notebooks are in
                             cache/openmesh-2.1.0/tools/notebooks/
```

## Credits and license

COSMOS testbed experiments and data: Kevin Hermstein. `experiments.py` is a first version that follows the record's
`load_dataset.ipynb` (file reading and plot layout). Kevin will review it or replace it with his own analysis code in
a pull request.

Code: MIT (`LICENSE` at the repository root). Link data in `data/`: NYC Mesh, CC BY 4.0, as the OpenMesh record. PWS in
`data/`: Weather Underground via the OpenMesh PWS record, CC BY-NC 4.0.
