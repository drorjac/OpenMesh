# Artifact: Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements (SenSys '27)

A working environment for the paper's data: the controlled testbed experiments (Sec. 4) and the NYC Mesh link
measurements (Sec. 3 and 5). By default it runs on **bundled samples** (`data/`, 22 MB, no download): every link's
metadata, and the links, ASOS, METAR, GHCN, PWS and one radar day of four snowstorms, cut from the public records by
`make_samples.py` (`data/README.md`). **Full data** (`DATA = "full"` in the first cell of 02, or `SENSYS27_DATA=full`):
the complete Zenodo records, downloaded by DOI and checked against a pinned md5.

Paper: [doi:10.1145/3862575.3862830](https://doi.org/10.1145/3862575.3862830).
Badges sought: **Artifacts Available** and **Artifacts Evaluated - Functional** (not Results Reproduced: NYS Mesonet
data cannot be shared, Sec. 6 is not included, and the public records differ in places from the data the paper read).

Full data:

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

Default: the samples, no download, all three notebooks in a few minutes. Full data: `SENSYS27_DATA=full ./run_all.sh`
(or `DATA = "full"` in section 0 of 02). ⚠ It downloads about 635 MB by DOI, 4-7 min the first time (longer on a slow
connection); the full run takes 15-20 min.

With Docker (the reference environment; give the engine 8 GB of memory):

```bash
docker build -t sensys27-artifact .
docker run --rm -v "$PWD/figures:/artifact/figures" sensys27-artifact                      # samples, no download
docker run --rm -e SENSYS27_DATA=full -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact
```

Interactive, in JupyterLab (open the printed `http://127.0.0.1:8888/lab?token=...` link; port 8888 busy? use
`-p 8889:8888` and change the port in the link):

```bash
docker run --rm -p 8888:8888 -v "$PWD/figures:/artifact/figures" -v sensys27-cache:/cache sensys27-artifact \
  jupyter lab --ip=0.0.0.0 --no-browser --allow-root
```

Outputs: `figures/` (PNG, PDF), the computed values in `results_experiments.csv` and `results_openmesh.csv`, and the
executed notebooks in `figures/executed/`. Downloads show a progress bar and resume after a broken
connection; slow steps print their time. A download that still fails: run again, or `docker volume rm sensys27-cache`.

| | |
|---|---|
| Time | Docker: build about 3 min; samples a few minutes. Full data: first run 15-20 min (4-7 min of it the download; up to 30 min on slower machines), later runs about 10 min. Each notebook section header gives its time |
| Disk | samples 22 MB (bundled); full data 620 MB of zips plus 950 MB unpacked; outputs about 10 MB |
| Memory | about 5 GB at the peak; Docker engine 8 GB (Docker Desktop: Settings > Resources; Colima: `colima start --memory 8`) |
| Network | none for the samples; the full data only for the downloads; optional, not installed: `folium` (interactive map), `contextily` (street tiles) |

**Full-data options.** Cache: `cache/`, or `$SENSYS27_CACHE`.
- Already have a zip? Set `OPENMESH_ZIP`, `OPENMESH_V1_ZIP` or `COSMOS_ZIP` to its path (md5-checked, not downloaded).
- Already unpacked? Set `OPENMESH_DATA`, `OPENMESH_V1_DATA` or `COSMOS_DATA` to the folder.
- Until the COSMOS record is published, set `ZENODO_TOKEN` to a token that can read the draft.
- The PWS record: `PWS_ZIP` / `PWS_DATA`.

## The notebooks

**`01_experiments`: the testbed experiments (Sec. 4), about 20 s, no OpenMesh download.** E1 snow on a sub-6 GHz radome (Fig 5b); E2 a sub-6 GHz link
through a snowstorm (Fig 7; the ASOS rate and METAR type replace the paper's NYS Mesonet rate); E3 28 GHz behind snow
and water (Fig 8); E4 60 GHz snow accretion (Fig 9b).

**`02_openmesh_explorer`: the NYC Mesh data (Sec. 3 and 5).** Section 0 chooses the data (sample or full).

| Part 1, the workspace (samples) | Full-data analyses: the paper's links and events |
|---|---|
| 1.0 one link: map and levels; 1.1 choose links in code (band, frequency, area, length, coverage, path, sublink) | 2.1 the dataset (Table 2) |
| 1.2 the network: all vs. a highlighted band, gauges, PWS (Fig 3) | 2.2 a snowstorm across links (Fig 10e) |
| 1.3 path density, and the area | 2.3a dry vs. wet snow, four bands (Fig 11) |
| 1.4 three winters, every event from METAR; when the gauges fail (25 Jan 2026) | 2.3b one path, 5.6 vs. 66 GHz (Fig 12) |
| 1.5 one storm on the chosen links | 2.4a-d antenna effects and recovery (Figs 14, 15) |
| 1.6 sampling; 1.7 a first rain estimate | outages |

**`03_storm_workflow`: from a storm to rain maps, and snow.** 1 pick storms; 2 labels from METAR (wet / dry snow by the
wet-bulb, intervals, three winters in the paper's operational classes); 3 link checks; 4 the storm; 5 the chain with its
equations (wet / dry, baselines, wet-antenna models, k-R); 6 sensors side by side; 7 PWS checks; 8 rain against radar,
gauges and PWS; 9 rain maps of links, PWS and radar on one scale; 10 snow: a one-link detector (rolling std or
attenuation over a tuned threshold sees wet snow, rarely dry snow) and what stays on the antenna over nine events.

## What differs from the paper

| Section | The paper | Here |
|---|---|---|
| 2.2, 2.4a | two series mixing both directions of a path; a Wave Nano path | one direction each, from 2.1.0; the Wave Nano path is not in the record |
| 2.3b | its 15-min series of the 66 GHz radio | 15-min means of the record (the snow minimum 15 min earlier) |
| 2.4b | an access point's own series (2.0.0) | cml 19, a 66.96 GHz link with a link-event in all three events; more K / V sublinks (2.1.0 adds 60 GHz radios) |
| 2.4c | its storm parts and per-link checks | its storm parts (`data/storm_parts.csv`, times only), a sublink counts with half of the steps |

Not included: NYS Mesonet data and camera images (Figs 10a-d, licensed; [nysmesonet.org](https://www.nysmesonet.org)),
Weather Underground data after 2024-07 (own API key needed), the classifier of Sec. 6 (Fig 16, Tables 3-4) and the
scatter plots of Fig 13.

## Checks before submission

- Full data, clean Docker run (no cache, empty data volume, Colima with 8 GB on an ARM laptop): build about 3 min, run 14
  min (the download included), exit 0, no error cells, nothing on stderr.
- Samples, with an empty cache and no network: all three notebooks run with no error and no download.
- An anonymity check over every file of the zip (text and images) before packing.

## Layout

```
README.md  Dockerfile  run_all.sh  requirements.txt
01_experiments.ipynb         Sec 4 (E1-E4): COSMOS record, plus the ASOS / METAR extracts in data/weather/
02_openmesh_explorer.ipynb   data choice (0), the workspace (1.0-1.7), then the full-data analyses (Sec 3 and 5)
03_storm_workflow.ipynb      storms, METAR labels, the chain, sensors, rain maps, snow
common.py                    download by DOI (md5, resume, progress), results table, step timers; the chain of 02 / 03:
                             choose, read, METAR labels, wet / dry, baselines, wet antenna, k-R, sensors
experiments.py               E1-E4 (01)
openmesh.py                  the record's reader; maps, events, one storm, gauge failure, rain maps; the paper's
                             analyses (2.1-2.5)
make_samples.py              builds data/links and data/weather from the records (by DOI)
data/                        the samples: links/, weather/ (with the E2 extracts), openmesh_tools/ (the record's reader);
                             nyc_boroughs.geojson; storm_parts.csv (the paper's storm parts of 2.4c: times only)
figures/, cache/             created by the run (outputs; downloaded records)
```

## Credits and license

COSMOS testbed experiments and data: Kevin Hermstein. `experiments.py` follows the record's `load_dataset.ipynb`
(file reading and plot layout).

Code: MIT (`LICENSE` at the repository root). Data: as their records (OpenMesh: CC BY 4.0; OpenMesh PWS: CC BY-NC 4.0);
borough outlines: NYC Open Data.
