# Bundled samples (the default, `DATA = "sample"`)

Built by `make_samples.py` from the public records (downloaded by DOI, md5 checked). Same layout and formats as the
OpenMesh v2.1.0 record, so its reader (`openmesh_tools/`, copied from the record) reads them unchanged.

| Folder | What | Source |
|---|---|---|
| `links/` | metadata of all 376 links; levels of every link in the five windows below | OpenMesh v2.1.0, [10.5281/zenodo.24364841](https://doi.org/10.5281/zenodo.24364841), CC BY 4.0 |
| `weather/asos`, `metar`, `ghcn` | ASOS 1-min (five airports), METAR, GHCN daily in the windows, and 20 Jan - 15 Feb 2026 (the gauges failing) | OpenMesh v2.1.0, CC BY 4.0 |
| `weather/radar` | MRMS and KOKX radar on 13 Feb and 23 Mar 2024 | OpenMesh v2.1.0, CC BY 4.0 |
| `weather/pws` | 37 personal weather stations in the 2024 windows | OpenMesh PWS, [10.5281/zenodo.17508286](https://doi.org/10.5281/zenodo.17508286), CC BY-NC 4.0 |
| `weather/asos_1min_2026-02-22.csv`, `metar_2026-02-22.csv` | the storm of E2 (01) | OpenMesh v2.1.0, CC BY 4.0 |
| `nyc_boroughs.geojson` | borough outlines | NYC Open Data |
| `storm_parts.csv` | the paper's storm parts of 2.4c (times only) | |

Windows (UTC): 15 Jan 12:00 - 17 Jan 12:00 2024 (dry snow); 12 Feb 12:00 - 14 Feb 12:00 2024 (wet snow, radar day);
22 Mar 12:00 - 25 Mar 00:00 2024 (rain, radar day); 24 Jan 12:00 - 27 Jan 12:00 2026 (cold snow); 22 Feb 00:00 - 24 Feb 12:00 2026 (snowstorm).
Everything else (three winters, all events, OpenMesh v1): `DATA = "full"` in the first cell of 02_openmesh_explorer.
