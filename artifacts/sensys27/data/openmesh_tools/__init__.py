"""Read and inspect the OpenMesh record: NYC Mesh link signal levels (5, 24, 60 GHz), NOAA ASOS rain, NOAA MRMS days.

    import openmesh_tools as om
    om.setup()                                           # finds the data (or OPENMESH_DATA), sets the style
    meta = om.link_meta()                                # one row per link
    x = om.links(cml_ids=["7"], start="2024-01-09", end="2024-01-11")
"""
from .io import (aggregation_window, asos, asos_stations, band_of, data_dir, find_data, hourly, link_meta, links,
                 open_links, radar, radar_kokx,
                 radar_events, set_data_dir, setup, split_of, sublink_meta)
from .analysis import (attenuation, day_of, haversine, hourly_attenuation, link_level, nearest, radar_along_link,
                       xcorr_lags)
from .style import BAND_COLOR, BANDS, SLOT, SPLIT, SPLIT_COLOR, SPLIT_LABEL, style
from . import checks, plots, quality                     # om.checks.record(), om.plots.network_map(meta), ...

__version__ = "2.1.0"
