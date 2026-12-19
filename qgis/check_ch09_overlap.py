"""Measure where tiles 49MHS and 49MHT overlap, for each band and date of Chapter 9: how many rows, and whether
the two tiles give the same pixel values there. Also the nodata value the band files declare.

Needs the band files of qgis/check_ch09.py under FIRE_S2 (default: the scratchpad raw/s2 folder of the author).
Run with: python-qgis.bat -u qgis/check_ch09_overlap.py
"""
import os
import numpy as np
from osgeo import gdal
R = os.environ.get("FIRE_S2", "C:/TEMP/claude/s/022126821517/scratchpad/raw/s2").rstrip("/") + "/"
for day in ("20190725", "20191023"):
    for band in ("B8A", "B12", "SCL"):
        s = gdal.Open(f"{R}S2A_49MHS_{day}_1_L2A/{band}.tif"); t = gdal.Open(f"{R}S2A_49MHT_{day}_1_L2A/{band}.tif")
        gs, gt = s.GetGeoTransform(), t.GetGeoTransform()
        print(day, band, "nodata declared by the files", s.GetRasterBand(1).GetNoDataValue(), t.GetRasterBand(1).GetNoDataValue())
        assert gs[0] == gt[0] and gs[1] == gt[1]
        rows = int(round((gs[3] - (gt[3] + gt[5] * t.RasterYSize)) / -gs[5]))   # rows of S above T's bottom edge
        a = s.GetRasterBand(1).ReadAsArray(0, 0, s.RasterXSize, rows).astype(int)
        b = t.GetRasterBand(1).ReadAsArray(0, t.RasterYSize - rows, t.RasterXSize, rows).astype(int)
        both = (a > 0) & (b > 0)
        print(day, band, "overlap rows", rows, "pixels with data in both", int(both.sum()), "identical", f"{(a[both] == b[both]).mean():.4%}",
              "median |diff|", float(np.median(np.abs(a[both] - b[both]))))
