# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

A working environment for the paper's data: the controlled testbed experiments (Sec. 4) and the NYC Mesh link
measurements (Sec. 3 and 5). All measurements come from public Zenodo records, downloaded by DOI on the first run
and checked against a pinned md5. Stored here: the borough outlines of the maps and the paper's storm selection for
section 2.4c (times only).

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: **Artifacts Available** and **Artifacts Evaluated - Functional**. Where the paper states a number, the
computed value is printed next to it (`figures/results_*.csv`). This demonstrates the data and methods; it is not a
claim for Results Reproduced (NYS Mesonet data cannot be shared, Sec. 6 is not included, and the public records differ
in places from the data the paper read; see "What differs from the paper").

| Record | DOI | File | Size | Used by |
|---|---|---|---|---|
| OpenMesh v2.1.0: NYC Mesh links, ASOS, METAR, GHCN, ten radar days, and its reader `tools/openmesh_tools` | [10.5281/zenodo.24364841](https://doi.org/10.5281/zenodo.24364841) | `openmesh-2.1.0.zip` | 605 MB | 01, 02, 03 |
| OpenMesh v1 (ESSD record): four links of 2.3a with no 2.1.0 data on those dates | [10.5281/zenodo.15287692](https://doi.org/10.5281/zenodo.15287692) | `OpenMesh.zip` | 14 MB | 02 |
| OpenMesh PWS: 37 Weather Underground stations, 2023-10 to 2024-07 (CC BY-NC 4.0) | [10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286) | `PWS_NYC_WU.zip` | 15 MB | 02, 03 |
| COSMOS testbed links under snowfall and snow accretion | [10.5281/zenodo.24318736](https://doi.org/10.5281/zenodo.24318736) | `COSMOS_Snow_Data.zip` | 28 MB | 01, 03 |

## Run

```bash
cd artifacts/sensys27
pip install -r requirements.txt          # Python 3.11; Linux or macOS 14+ (else use Docker)
./run_all.sh                             # the three notebooks, headless; or: jupyter lab
```

With Docker (the reference environment; give the engine 8 GB of memory):

```bash
docker build -t sensys27-artifact .
docker run --rm -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
```

Interactive, in JupyterLab (open the printed `http://127.0.0.1:8888/lab?token=...` link; port 8888 busy on your
machine? use `-p 8889:8888` and change the port in the link):

```bash
docker run --rm -p 8888:8888 -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact \
  jupyter lab --ip=0.0.0.0 --no-browser --allow-root
```

Outputs go to `figures/`: figures (PNG, PDF), `results_experiments.csv` and `results_openmesh.csv` (item, name, value,
paper, unit) and the executed notebooks (`figures/executed/`). Downloads show a progress bar and resume if a
connection breaks; slow steps print what they do and how long they took. A run that still stops on a download: run
it again, or start clean with `docker volume rm sensys27-cache`.

| | |
|---|---|
| Time | Docker: build about 3 min; first run about 15-20 min (3-4 min of it the download; up to 30 min on slower machines), later runs about 10 min |
| Disk | 620 MB of zips plus 950 MB unpacked; outputs about 10 MB |
| Memory | about 5 GB at the peak; Docker engine 8 GB (Docker Desktop: Settings > Resources; Colima: `colima start --memory 8`) |
| Network | only for the downloads. Optional, not installed: `folium` (an interactive map) and `contextily` (street tiles under the zoom map) |

**Data options.** Cache folder: `cache/`, or `$SENSYS27_CACHE`.
- Already have a zip? Set `OPENMESH_ZIP`, `OPENMESH_V1_ZIP` or `COSMOS_ZIP` to its path (md5-checked, not downloaded).
- Already unpacked? Set `OPENMESH_DATA`, `OPENMESH_V1_DATA` or `COSMOS_DATA` to the folder.
- Until the COSMOS record is published, set `ZENODO_TOKEN` to a token that can read the draft.
- The PWS record: `PWS_ZIP` / `PWS_DATA`.

The OpenMesh zip also brings the record's own notebooks (`cache/openmesh-2.1.0/tools/notebooks/`: quickstart, data
overview, analysis).

## The notebooks

**`01_experiments`: the controlled experiments (paper Sec. 4).** Code in `experiments.py`.

| Section | Paper | Shows |
|---|---|---|
| E1 | Fig 5b | snow on a sub-6 GHz radome: lower RSS at six distances |
| E2 | Fig 7 | a sub-6 GHz link through a snowstorm: RSS distributions (normal day, storm, before / after), KS test; the time series with the ASOS rate and METAR type (the paper's NYS Mesonet rate is not public) |
| E3 | Fig 8 | 28 GHz behind snow and water |
| E4 | Fig 9b | 60 GHz snow accretion on a Terragraph node |

**`02_openmesh_explorer`: the NYC Mesh data (paper Sec. 3 and 5).** Code in `pipeline.py`, `explorer.py`,
`openmesh.py`.

| Section | Shows |
|---|---|
| 1.1 Choose links | one `Selection` in code: bands (sub-6, K, lower / upper V), carrier range, area (NYC, a borough, a box), length, coverage in a window, paths, sublinks; optional widgets |
| 1.2 The network | all chosen paths and a highlighted group, with ASOS gauges, PWS, COSMOS (paper Fig 3); optional interactive map |
| 1.3 Zoom in | path density per 0.5 km cell, and the area |
| 1.4 Three winters and the events | GHCN at JFK, every precipitation event from METAR (kind, length, gauge total, era, radar day); **when the reference fails**: the heated gauges of NYC, LGA and EWR report precipitation for two dry weeks after the snow of 25 Jan 2026 |
| 1.5 One storm | the chosen links through a picked event |
| 1.6 Sampling | 1-min data to Apr 2025, the polling interval after |
| 1.7 A first rain estimate | the standard chain on the chosen links, against gauges and radar |
| 2.1 The dataset | 376 paths, 773 sublinks by band (paper Table 2) |
| 2.2 A snowstorm across links | five upper V-band links, 22-24 Feb 2026 (paper Fig 10e) |
| 2.3a Dry vs. wet snow, four bands | cold dry snow and near-0 °C snow (paper Fig 11) |
| 2.3b One path, two frequencies | 5.6 vs. 66 GHz on one path, rain and snow, and every event both radios saw (paper Fig 12) |
| 2.4a Slow recovery after cold snow | upper V-band links, 25-26 Jan 2026 (paper Fig 14a) |
| 2.4b After the event: snow vs. rain | one link through three events, and the share of attenuated link-events (paper Fig 14b, c) |
| 2.4c Path or antenna? | attenuation vs. path length during and after rain and snow (paper Fig 15) |
| 2.4d Recovery times | after rain, near-0 °C and cold snow (beyond the paper) |
| 2.5 Rain vs. radar, outages | link rain on the radar days, outages per band (beyond the paper) |

Each section of Part 2 shows its links (table, map), the analysis with the paper's links and events, and a *your
choice* cell with other links or events.

**`03_storm_workflow`: from a storm to rain maps, and snow.** Code in `pipeline.py`. No comparison with the paper.

| Section | Shows |
|---|---|
| 1 Pick storms | candidates by size, radar day, PWS period, data era, links with data |
| 2 Labels from METAR | present weather -> phase and intensity; wet vs. dry snow by the wet-bulb (Stull 2011, -2 °C); 10-min labels and intervals; the paper's operational classes over three winters; distance to the stations and their agreement |
| 3 Links for the storm | four checks: coverage, noise when dry, stuck values, level steps |
| 4 The storm | across the network and on one path |
| 5 The chain | $P_{rx} = B - A_{rain} - A_{wa} - \epsilon$, $A_{rain} \approx a R^b L$: wet / dry (4 methods), baselines (3), what sits on the antenna (photos from the COSMOS record), wet-antenna models (Leijnse, Pastorek, Schleiss; pycomlink), k-R |
| 6 Sensors side by side | what each sensor measures, where and when; one time grid |
| 7 PWS | the OpenSense checks (pypwsqc) and whether they help |
| 8 Rain vs. references | totals by path length, time series, hourly scatters of the references |
| 9 Rain maps | radar, links (IDW along the paths) and PWS, hourly and for the storm |
| 10 Snow | wet snow (METAR and KOKX class), detection and false alarms; one well-chosen link through rain, wet snow and dry snow (its own wet flag sees rain and wet snow, not dry snow); the same detector over a winter with its threshold tuned (wet snow detected, dry snow not, across a stable band); cold snow, recovery |

## What differs from the paper

The paper read OpenMesh 2.0.0 and a few series beyond it; the artifact reads only the public records, so some values
differ (the paper's value is printed next to each).

| Section | The paper | Here |
|---|---|---|
| 2.2, 2.4a | two series mixing both directions of a path, and one Wave Nano path | each path in one direction, from 2.1.0; the Wave Nano path is not in the record |
| 2.3b | its 15-min series of the 66 GHz radio | 15-min means of the record, which keeps fewer minutes (snow minimum -17.0 dB at 07:30 ET vs. -16.5 dB at 07:45) |
| 2.4b | an access point's own series (2.0.0) | cml 7, a 60 GHz link with data in all three events; after the cold snow it sits about half as low (3-4.5 dB vs. 7-9 dB), still attenuated for hours |
| 2.4c | its storm parts (labels and ends from NYS Mesonet) and its per-link checks | its storm parts (`data/storm_parts.csv`, times only), a sublink counts with half of the steps; *your choice*: storm parts from METAR labels |
| 2.4b (c) | 68 K / V sublinks | 101 (2.1.0 adds 60 GHz radios) |

Not included: NYS Mesonet data and camera images (licensed; by request from [nysmesonet.org](https://www.nysmesonet.org)),
Weather Underground data after 2024-07 (the Weather Underground API, own key needed), the classifier of Sec. 6 and
the scatter plots of Fig 13.

## Layout

```
README.md  Dockerfile  run_all.sh  requirements.txt
01_experiments.ipynb         Sec 4 (E1-E4): COSMOS record, plus ASOS / METAR from OpenMesh
02_openmesh_explorer.ipynb   the workspace (1.1-1.7), then Sec 3 and 5 with the paper's links (2.1-2.5)
03_storm_workflow.ipynb      storms, METAR labels, the chain, sensors, rain maps, snow
common.py                    download by DOI (md5, resume, progress), results table, step timers
experiments.py               E1-E4
pipeline.py                  choose, read, labels, wet / dry, baselines, wet antenna, k-R, sensors, maps
explorer.py                  maps, events, one storm, the gauge failure
openmesh.py                  the paper's analyses (2.1-2.5)
data/                        nyc_boroughs.geojson (borough outlines, NYC Open Data); storm_parts.csv (the paper's storm
                             parts of 2.4c: times only)
figures/, cache/             created by the run (outputs; downloaded records)
```

## Credits and license

COSMOS testbed experiments and data: Kevin Hermstein. `experiments.py` follows the record's `load_dataset.ipynb`
(file reading and plot layout).

Code: MIT (`LICENSE` at the repository root). Data: as their records (OpenMesh: CC BY 4.0; OpenMesh PWS: CC BY-NC 4.0);
borough outlines: NYC Open Data.
