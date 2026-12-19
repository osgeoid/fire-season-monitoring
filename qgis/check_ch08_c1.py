"""Compare one Sentinel-2 scene in two Earth Search collections, sentinel-2-l2a and sentinel-2-c1-l2a: whether the
item says the offset was applied, the scale and offset declared in the band file, and the median B12 value of
water (SCL class 6) at the smallest overview. Used in Chapter 8, section 5.

Needs the internet. Run with: python-qgis.bat -u qgis/check_ch08_c1.py
"""
import json, urllib.request, numpy as np
from osgeo import gdal
gdal.UseExceptions()
for coll, iid in (("sentinel-2-c1-l2a", "S2A_T49MHS_20190725T024404_L2A"), ("sentinel-2-l2a", "S2A_49MHS_20190725_1_L2A")):
    it = json.load(urllib.request.urlopen(f"https://earth-search.aws.element84.com/v1/collections/{coll}/items/{iid}"))
    p = it["properties"]
    a = it["assets"]
    print(coll, iid, "assets:", sorted(a)[:30])
    print("  boa_offset_applied", p.get("earthsearch:boa_offset_applied"), "baseline", p.get("s2:processing_baseline"))
    sw = a.get("swir22"); scl = a.get("scl")
    print("  swir22", sw["href"], sw.get("raster:bands"))
    d = gdal.Open("/vsicurl/" + sw["href"]); b = d.GetRasterBand(1); o = b.GetOverview(b.GetOverviewCount() - 1)
    arr = o.ReadAsArray()
    sds = gdal.Open("/vsicurl/" + scl["href"]); s = sds.GetRasterBand(1)
    so = [s.GetOverview(i) for i in range(s.GetOverviewCount()) if s.GetOverview(i).XSize == o.XSize]
    sarr = so[0].ReadAsArray() if so else None
    print("  gdal scale/offset in file:", b.GetScale(), b.GetOffset(), "overview", o.XSize)
    if sarr is not None:
        w = (sarr == 6) & (arr > 0)
        print("  water B12 median DN", np.median(arr[w]), "n", w.sum())
    else:
        print("  B12 p1, median DN", np.percentile(arr[arr > 0], 1), np.median(arr[arr > 0]))
