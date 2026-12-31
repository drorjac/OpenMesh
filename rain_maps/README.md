# Rain maps

[`rain_maps.ipynb`](rain_maps.ipynb): rain maps from the links (CML), the personal weather stations (PWS)
and all gauges, against MRMS radar, for the rain events of `dataset/meta/radar_events.csv`: event totals,
hourly maps, PWS against the radar, and one table of scores.

- **Data**: OpenMesh 2.0.0 and the PWS record (to 2024-07-01), downloaded from Zenodo when missing (~600 MB);
  MRMS from the public archive, cached under `dataset/raw/radar/`.
- **Colours**: hourly maps use fixed steps (0.1, 0.2, 0.5, 1, 2, 4, 7, 10, 20 mm/h, `turbo`), so hours,
  sensors and storms compare. Change the steps or colours in the first code cell.
- **Code**: `src/analysis/rain_maps.py` and `radar_utils.py`. Long version: [`tutorials/rain_maps.ipynb`](../tutorials/rain_maps.ipynb).
