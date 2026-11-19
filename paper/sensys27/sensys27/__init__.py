"""Artifact of the SenSys '27 paper "Opportunistic Urban Snowfall Sensing from Wireless Mesh Network Measurements".

Two notebooks call this package; each downloads what it needs from Zenodo by DOI (md5 checked):

    notebooks/01_experiments.ipynb       Sec 4, controlled experiments  (COSMOS record + ASOS from OpenMesh)
    notebooks/02_openmesh_analysis.ipynb Sec 3 and 5, NYC Mesh links    (OpenMesh v2.0.0 record)

    from sensys27 import zenodo, cosmos, load, a1_dataset, ..., a5_accretion, results
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # paper/sensys27/
FIG = ROOT / "figures"                             # every figure and results table goes here
ADDITIONAL = ROOT / "data" / "additional"          # the few series missing from OpenMesh v2.0.0 (see README)
OUT = FIG                                          # older name, kept for the modules that use it
