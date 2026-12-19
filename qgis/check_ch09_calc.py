"""Measure the Raster Calculator route of Chapter 9: dNBR with the SCL mask in one expression over the virtual rasters,
two ways of masking (if() and division by a 0/1 mask), the time it takes, and agreement with qgis/check_ch09.py.

Needs the virtual rasters and dnbr.tif that qgis/check_ch09.py writes in FIRE_WORK/ch09.
Run with: python-qgis.bat -u qgis/check_ch09_calc.py
"""
import os
import tempfile
import time
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.analysis import QgsRasterCalculator, QgsRasterCalculatorEntry
from qgis.core import QgsApplication, QgsProject, QgsRasterLayer

gdal.UseExceptions()
app = QgsApplication([], False)
app.initQgis()
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
D = WORK / "ch09"
lays, entries = {}, []
for band in ("B8A", "B12", "SCL"):
    for when in ("pre", "post"):
        name = f"{band}_{when}"
        lay = QgsRasterLayer(str(D / f"{name}.vrt"), name)
        assert lay.isValid(), name
        lays[name] = lay
        e = QgsRasterCalculatorEntry()
        e.ref, e.raster, e.bandNumber = f"{name}@1", lay, 1
        entries.append(e)
ref = gdal.Open(str(D / "dnbr.tif")).ReadAsArray().astype(np.float64)
ref[ref == -9999] = np.nan
L = lays["B8A_pre"]
NBR = '(("B8A_{w}@1" - "B12_{w}@1") / ("B8A_{w}@1" + "B12_{w}@1"))'
DNBR = f'({NBR.format(w="pre")} - {NBR.format(w="post")})'
CLEAR = ('(("SCL_pre@1" = 4 OR "SCL_pre@1" = 5) AND ("SCL_post@1" = 4 OR "SCL_post@1" = 5))')
for label, expr in (("if()", f"if({CLEAR}, {DNBR}, -9999)"),
                    ("division by the mask", f"{DNBR} / {CLEAR}")):
    out = str(D / f"dnbr_calc_{label[:2]}.tif")
    t = time.perf_counter()
    rc = QgsRasterCalculator(expr, out, "GTiff", L.extent(), L.width(), L.height(), entries,
                             QgsProject.instance().transformContext())
    res = rc.processCalculation()
    took = time.perf_counter() - t
    ds = gdal.Open(out)
    b = ds.GetRasterBand(1)
    a = b.ReadAsArray().astype(np.float64)
    nod = b.GetNoDataValue()
    if label == "if()":
        a[a == -9999] = np.nan
    if nod is not None:
        a[a == nod] = np.nan
    both = np.isfinite(a) & np.isfinite(ref)
    print(f"Raster calculator, {label}: result {res} ({rc.lastError() or 'no error'}), {took:.1f} s, "
          f"{os.path.getsize(out):,} bytes; nodata {nod}")
    print(f"  pixels with a value {np.isfinite(a).sum():,} (reference {np.isfinite(ref).sum():,}); in one only "
          f"{(np.isfinite(a) ^ np.isfinite(ref)).sum():,}; max |difference| {np.nanmax(np.abs(a[both] - ref[both])):.2e}")
    print(f"  dNBR >= 0.27: {(a[np.isfinite(a)] >= 0.27).sum() * 400 / 1e6:,.1f} km2")
    ds = None
