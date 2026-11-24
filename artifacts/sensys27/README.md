# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

A working environment for the paper's data: the controlled testbed experiments (Sec. 4) and the NYC Mesh link
measurements (Sec. 3 and 5). All measurements come from public Zenodo records, downloaded by DOI on the first run
and checked against a pinned md5. Stored here: the borough outlines of the maps, the paper's storm selection for
section 2.4c (times only), and the ASOS / METAR data of the 22-23 Feb 2026 storm (two small extracts of OpenMesh v2.1.0,
CC BY 4.0) so that 01 needs no OpenMesh download.

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: **Artifacts Available** and **Artifacts Evaluated - Functional**. Where the paper states a number, the
computed value is printed next to it (`figures/results_*.csv`): a demonstration, not a claim for Results Reproduced
(NYS Mesonet data cannot be shared, Sec. 6 is not included, and the public records differ in places from the data the
paper read).

| Record | DOI | File | Size | Used by |
|---|---|---|---|---|
| OpenMesh v2.1.0: NYC Mesh links, ASOS, METAR, GHCN, ten radar days, reader `tools/openmesh_tools` | [10.5281/zenodo.24364841](https://doi.org/10.5281/zenodo.24364841) | `openmesh-2.1.0.zip` | 605 MB | 02, 03 |
| OpenMesh v1: four links of 2.3a with no 2.1.0 data on those dates | [10.5281/zenodo.15287692](https://doi.org/10.5281/zenodo.15287692) | `OpenMesh.zip` | 14 MB | 02 |
| OpenMesh PWS: 37 Weather Underground stations, 2023-10 to 2024-07 (CC BY-NC 4.0) | [10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286) | `PWS_NYC_WU.zip` | 15 MB | 02, 03 |
| COSMOS testbed links under snowfall and snow accretion | [10.5281/zenodo.24318736](https://doi.org/10.5281/zenodo.24318736) | `COSMOS_Snow_Data.zip` | 28 MB | 01, 03 |

## Run

```bash
cd artifacts/sensys27
pip install -r requirements.txt          # Python 3.11; Linux or macOS 14+ (else use Docker)
./run_all.sh                             # the three notebooks, headless; or: jupyter lab
```

⚠ First run: 02 downloads 3 Zenodo records (about 635 MB) by DOI, about 4-7 min (longer on a slow connection); later
runs a few seconds. 01 downloads only COSMOS (28 MB) and runs in about 20 s.

With Docker (the reference environment; give the engine 8 GB of memory):

```bash
docker build -t sensys27-artifact .
docker run --rm -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
```

Interactive, in JupyterLab (open the printed `http://127.0.0.1:8888/lab?token=...` link; port 8888 busy? use
`-p 8889:8888` and change the port in the link):

```bash
docker run --rm -p 8888:8888 -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact \
  jupyter lab --ip=0.0.0.0 --no-browser --allow-root
```

Outputs: `figures/` (PNG, PDF), `results_experiments.csv` and `results_openmesh.csv` (item, name, value, paper,
unit), and the executed notebooks in `figures/executed/`. Downloads show a progress bar and resume after a broken
connection; slow steps print their time. A download that still fails: run again, or `docker volume rm sensys27-cache`.

| | |
|---|---|
| Time | Docker: build about 3 min; first run 15-20 min (3-4 min of it the download; up to 30 min on slower machines); later runs about 10 min. Each notebook section header gives its time |
| Disk | 620 MB of zips plus 950 MB unpacked; outputs about 10 MB |
| Memory | about 5 GB at the peak; Docker engine 8 GB (Docker Desktop: Settings > Resources; Colima: `colima start --memory 8`) |
| Network | only for the downloads; optional, not installed: `folium` (interactive map), `contextily` (street tiles) |

**Data options.** Cache: `cache/`, or `$SENSYS27_CACHE`.
- Already have a zip? Set `OPENMESH_ZIP`, `OPENMESH_V1_ZIP` or `COSMOS_ZIP` to its path (md5-checked, not downloaded).
- Already unpacked? Set `OPENMESH_DATA`, `OPENMESH_V1_DATA` or `COSMOS_DATA` to the folder.
- Until the COSMOS record is published, set `ZENODO_TOKEN` to a token that can read the draft.
- The PWS record: `PWS_ZIP` / `PWS_DATA`.

## The notebooks

**`01_experiments`: the testbed experiments (Sec. 4), about 20 s, no OpenMesh download.** E1 snow on a sub-6 GHz radome (Fig 5b); E2 a sub-6 GHz link
through a snowstorm (Fig 7; the ASOS rate and METAR type replace the paper's NYS Mesonet rate); E3 28 GHz behind snow
and water (Fig 8); E4 60 GHz snow accretion (Fig 9b).

**`02_openmesh_explorer`: the NYC Mesh data (Sec. 3 and 5).**

| Part 1, the workspace | Part 2, the paper's analyses with its links |
|---|---|
| 1.1 choose links in code (band, frequency, area, length, coverage, path, sublink) | 2.1 the dataset (Table 2) |
| 1.2 the network: all vs. a highlighted band, gauges, PWS (Fig 3) | 2.2 a snowstorm across links (Fig 10e) |
| 1.3 path density, and the area | 2.3a dry vs. wet snow, four bands (Fig 11) |
| 1.4 three winters, every event from METAR; when the gauges fail (25 Jan 2026) | 2.3b one path, 5.6 vs. 66 GHz (Fig 12) |
| 1.5 one storm on the chosen links | 2.4a-d antenna effects and recovery (Figs 14, 15) |
| 1.6 sampling; 1.7 a first rain estimate | 2.5 rain vs. radar, outages |

**`03_storm_workflow`: from a storm to rain maps, and snow.** 1 pick storms; 2 labels from METAR (wet / dry snow by the
wet-bulb, intervals, three winters in the paper's operational classes); 3 link checks; 4 the storm; 5 the chain with its
equations (wet / dry, baselines, wet-antenna models, k-R); 6 sensors side by side; 7 PWS checks; 8 rain against radar,
gauges and PWS; 9 rain maps of links, PWS and radar on one scale; 10 snow: a one-link detector (rolling std or
attenuation over a tuned threshold sees wet snow, rarely dry snow) and what stays on the antenna over nine events.

## What differs from the paper

| Section | The paper | Here |
|---|---|---|
| 2.2, 2.4a | two series mixing both directions of a path; a Wave Nano path | one direction each, from 2.1.0; the Wave Nano path is not in the record |
| 2.3b | its 15-min series of the 66 GHz radio | 15-min means of the record (snow minimum -17.0 dB at 07:30 ET vs. -16.5 dB at 07:45) |
| 2.4b | an access point's own series (2.0.0) | cml 19, a 66.96 GHz link with a link-event in all three events; 101 K / V sublinks instead of 68 |
| 2.4c | its storm parts and per-link checks | its storm parts (`data/storm_parts.csv`, times only), a sublink counts with half of the steps |

Not included: NYS Mesonet data and camera images (Figs 10a-d, licensed; [nysmesonet.org](https://www.nysmesonet.org)),
Weather Underground data after 2024-07 (own API key needed), the classifier of Sec. 6 (Fig 16, Tables 3-4) and the
scatter plots of Fig 13.

## Checks before submission

- Clean Docker run (image built with no cache, empty data volume, Colima with 8 GB on an ARM laptop): build 172 s, run 13 min
  (01, 02 and 03 one after the other, the OpenMesh download included), exit 0, no error cells, nothing on stderr.
- After the code was regrouped into three modules: the same `results_experiments.csv` and `results_openmesh.csv`, byte for
  byte.
- 01 alone, with an empty cache and no network: about 10 s, no error.
- An anonymity check over every file of the zip (text and images) before packing.

## Layout

```
README.md  Dockerfile  run_all.sh  requirements.txt
01_experiments.ipynb         Sec 4 (E1-E4): COSMOS record, plus the ASOS / METAR extracts in data/
02_openmesh_explorer.ipynb   the workspace (1.1-1.7), then Sec 3 and 5 with the paper's links (2.1-2.5)
03_storm_workflow.ipynb      storms, METAR labels, the chain, sensors, rain maps, snow
common.py                    download by DOI (md5, resume, progress), results table, step timers; the chain of 02 / 03:
                             choose, read, METAR labels, wet / dry, baselines, wet antenna, k-R, sensors
experiments.py               E1-E4 (01)
openmesh.py                  the record's reader; maps, events, one storm, gauge failure, rain maps; the paper's
                             analyses (2.1-2.5)
data/                        nyc_boroughs.geojson (borough outlines, NYC Open Data); storm_parts.csv (the paper's storm
                             parts of 2.4c: times only); asos_1min_2026-02-22.csv, metar_2026-02-22.csv (extracts of
                             OpenMesh v2.1.0, DOI 10.5281/zenodo.24364841, CC BY 4.0: the storm of E2)
figures/, cache/             created by the run (outputs; downloaded records)
```

## Credits and license

COSMOS testbed experiments and data: Kevin Hermstein. `experiments.py` follows the record's `load_dataset.ipynb`
(file reading and plot layout).

Code: MIT (`LICENSE` at the repository root). Data: as their records (OpenMesh: CC BY 4.0; OpenMesh PWS: CC BY-NC 4.0);
borough outlines: NYC Open Data.
