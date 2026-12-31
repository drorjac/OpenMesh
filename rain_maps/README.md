# Rain maps

[`rain_maps.ipynb`](rain_maps.ipynb), for the rain events of `dataset/meta/radar_events.csv`:

- rain maps from the links (CML), the personal weather stations (PWS) and all gauges, next to MRMS radar:
  event totals and hourly maps;
- each event from every sensor: hourly, accumulated, and on the radar map;
- every sensor type against the radar, the ASOS gauges and the GHCN daily totals.


- **Data**: OpenMesh 2.0.0 and the PWS record (to 2024-07-01), downloaded from Zenodo when missing (~600 MB);
  MRMS from the public archive, cached under `dataset/raw/radar/`.
- **NYS Mesonet** (optional): licensed, not included. With your own file, set
  `OPENMESH_MESONET=/path/to/file.nc` before starting Jupyter and it joins every comparison. Its
  [data policy](../DATA_SOURCES.md) applies to what you share.
- **Colours**: hourly maps use fixed steps (0.1, 0.2, 0.5, 1, 2, 4, 7, 10, 20 mm/h, `turbo`), so hours,
  sensors and storms compare. Change the steps or colours in the first code cell.
- **Code**: `src/analysis/rain_maps.py` and `radar_utils.py`. Long version: [`tutorials/rain_maps.ipynb`](../tutorials/rain_maps.ipynb).
