# Heditor runtime files used by CineFlux

CineFlux vendors only the upstream `depthkit.py` and `layers.py` files needed for local matte, depth-map and tracking capabilities, the 49 style reference documents used by the preset crosswalk, and a small compatibility module that supplies asset paths and freshness checks.

The two upstream Python files were copied without modification from Heditor. Their MIT license and copyright notice are in [LICENSE](LICENSE). `reelkit.py` is the CineFlux compatibility shim; it is not the full Heditor `reelkit` implementation. Model files are stored separately under [assets/heditor-data](../../assets/heditor-data/) and retain their own notices.
