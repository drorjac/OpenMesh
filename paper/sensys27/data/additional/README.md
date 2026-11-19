# Series missing from OpenMesh v2.0.0

Three 60 GHz series that the paper's figures use are not in the OpenMesh v2.0.0 record
([doi:10.5281/zenodo.23283445](https://doi.org/10.5281/zenodo.23283445)). They are provided here, small and in the
record's units, and the artifact marks them *additional* wherever it uses them.

| File | Series | Period | Used by |
|---|---|---|---|
| `cml173_vband_65880.csv` + `cml173_vband_meta.csv` | 65.88 GHz radio of the dual-band path cml 173 (CCNY to Sugar Hill, 1.86 km), received at CCNY (direction B); 15-min mean level (dBm), sample count `n` | 2023-10-29 to 2026-04-30 | A3 (Fig 11), A4 (Fig 12) |
| `storm_2026-02_vband.csv` + `storm_2026-02_vband_meta.csv` | A1: 64.8 GHz, 2.9 km; A2: 68.0 GHz, 1.4 km (Brooklyn); the network's 6-min level (dBm) | 2026-02-21 to 2026-02-24 (UTC) | A2 (Fig 10e) |

The meta files hold the path coordinates, frequency, length, polarization and direction in the layout of the record's
`links_metadata.csv`. Times are UTC.

## Why the record lacks them

All three are **Ubiquiti airFiber 60 LR** radios. The record was built from a network-management export that holds
four level fields per radio: `rsl`, `rsl_remote`, `rsl_max`, `rsl_remote_max`. Most radios (the Wave family, LBE,
airFiber 60 XR) report their link level in those fields. The airFiber 60 LR reports its 60 GHz level in separate
fields (`rsl_60g`, `rsl_60g_remote`) and uses `rsl` for its 5 GHz backup radio. The export did not include those
60 GHz fields, and none of the airFiber 60 LR records reached the build:

- no airFiber 60 LR device is among the 2.0.0 build's candidate links;
- in the network's own archive, 19 paths use airFiber 60 LR radios; 14 have 60 GHz data and 10 have more than
  100 000 values;
- cml 173 is in 2.0.0 only because the same path also carries a 5.56 GHz radio (its `sublink_1` and `sublink_2`).
  Its 60 GHz slots (`sublink_3`, `sublink_4`) are empty.

This is a gap in the export the record was built from, not a quality decision: the selection rules of the record
(availability, valid coordinates, path definition) were never applied to these radios. A later version of the record
could add the airFiber 60 LR paths. The artifact only adds what the paper's figures need.

## How they are merged

- **cml 173.** `sensys27/load.py` returns the series as cml 173 `sublink_4`. That is the slot 2.0.0 uses for direction
  B of a path's second radio (on all 8 dual-frequency paths, `sublink_3` is direction A). The other direction of this
  radio is empty from Sep 2025 and is not included. Sampling in the source is about 1 min up to Jul 2024 and from
  Sep 2025, and about 1 h from Aug 2024 to Aug 2025, so the file holds 15-min means.
- **A1, A2.** These paths are not in 2.0.0 at all, so they keep their own ids. `sensys27/a2_storm.py` reads them
  directly.
- **Counts.** A1 (`a1_dataset.py`) counts the record as published, without these series (58 upper V-band sublinks,
  as in the paper).

## Source and license

NYC Mesh network-management data: the 60 GHz level fields of the airFiber 60 LR radios. These are the same network
and units as the record, with no processing beyond the 15-min mean for cml 173. License: CC BY 4.0, as the record's
link data.
