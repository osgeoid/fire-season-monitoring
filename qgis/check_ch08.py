"""Measure what Chapter 8 states: Sentinel-2 L2A items on Earth Search over the province and over the largest fire
event, the duplicate items of two processing baselines, how many bytes a partial read of a remote COG transfers,
the reflectance scale and offset, and the cloud share from the SCL band against the item metadata.

Needs the internet (Earth Search and its COGs on AWS, no account) and, for section 4, the scenes saved by
temp/datacheck/s2_get.sh in FIRE_S2 (default: the scratchpad raw/s2 folder of this project's session).
Run with: python-qgis.bat -u qgis/check_ch08.py
"""
import json
import os
import time
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
from osgeo import gdal

gdal.UseExceptions()
URL = "https://earth-search.aws.element84.com/v1/search"
S2 = Path(os.environ.get("FIRE_S2", "C:/TEMP/claude/s/022126821517/scratchpad/raw/s2"))
PROVINCE = [110.73, -3.54, 115.85, 0.79]
EVENT = [113.9947, -3.2229, 114.1170, -3.0145]          # CLUSTER_ID 2139, Pulang Pisau (Chapter 6)
SEASON = "2019-07-01T00:00:00Z/2019-11-30T23:59:59Z"


def search(bbox, dt, cc=None, limit=1, fields=None):
    body = {"collections": ["sentinel-2-l2a"], "bbox": bbox, "datetime": dt, "limit": limit}
    if cc is not None:
        body["query"] = {"eo:cloud_cover": {"lt": cc}}
    if fields:
        body["fields"] = {"include": fields}
    out, url, page = [], URL, body
    while True:
        req = urllib.request.Request(url, json.dumps(page).encode(), {"Content-Type": "application/json"})
        r = json.load(urllib.request.urlopen(req, timeout=120))
        out += r["features"]
        nxt = [lk for lk in r.get("links", []) if lk.get("rel") == "next"]
        if limit == 1 or not nxt:
            return r.get("numberMatched"), out
        if nxt[0].get("method", "GET") == "POST":
            page = nxt[0].get("body", page)
            url = nxt[0]["href"]
        else:
            r2 = None
            url = nxt[0]["href"]
            while url:
                r2 = json.load(urllib.request.urlopen(url, timeout=120))
                out += r2["features"]
                n2 = [lk for lk in r2.get("links", []) if lk.get("rel") == "next"]
                url = n2[0]["href"] if n2 else None
            return r.get("numberMatched"), out


# --- 1. How many scenes -------------------------------------------------------------------------------------------
for cc in (None, 30, 10):
    m, _ = search(PROVINCE, SEASON, cc)
    print(f"province box, Jul to Nov 2019, cloud < {cc}: {m} items")
m, items = search(PROVINCE, SEASON, limit=100, fields=["id", "properties.s2:processing_baseline", "properties.eo:cloud_cover"])
base = Counter(i["properties"].get("s2:processing_baseline") for i in items)
keys = Counter("_".join(i["id"].split("_")[:3]) for i in items)
print(f"  fetched {len(items)}; by processing baseline {dict(base)}; distinct tile-dates {len(keys)}; "
      f"tile-dates with more than one item {sum(v > 1 for v in keys.values())}")
per = {}
for i in items:
    per.setdefault("_".join(i["id"].split("_")[:3]), []).append((int(i["id"].split("_")[3]), i["properties"].get("s2:processing_baseline")))
print("  (sequence number, baseline) patterns per tile-date:", Counter(tuple(sorted(v)) for v in per.values()).most_common())
tiles = Counter(i["id"].split("_")[1] for i in items)
print(f"  MGRS tiles touching the box: {len(tiles)}")
m, ev = search(EVENT, SEASON, limit=100, fields=["id", "properties.eo:cloud_cover", "properties.s2:processing_baseline",
                                                  "properties.s2:nodata_pixel_percentage"])
per = {}
for i in ev:
    per.setdefault("_".join(i["id"].split("_")[:3]), []).append((int(i["id"].split("_")[3]), i["properties"].get("s2:processing_baseline")))
print(f"event box: {len(per)} tile-dates; patterns", Counter(tuple(sorted(v)) for v in per.values()).most_common())
for i in sorted(ev, key=lambda i: i["id"]):
    if "_".join(i["id"].split("_")[:3]) in [k for k, v in per.items() if len(v) > 2]:
        print(f"  {i['id']}: baseline {i['properties']['s2:processing_baseline']}, no data {i['properties'].get('s2:nodata_pixel_percentage'):.1f}%")
ev05 = [i for i in ev if i["properties"].get("s2:processing_baseline") == "05.00"]
print(f"event 2139 box, Jul to Nov 2019: {m} items, {len(ev05)} of baseline 05.00; dates of baseline 05.00 with cloud < 10%: "
      f"{sorted((i['id'].split('_')[2], round(i['properties']['eo:cloud_cover'], 1)) for i in ev05 if i['properties']['eo:cloud_cover'] < 10)}")

# --- 2. A partial read of a remote COG ----------------------------------------------------------------------------
gdal.SetConfigOption("CPL_VSIL_NETWORK_STATS_ENABLED", "YES")
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
href = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/49/M/HS/2019/10/S2A_49MHS_20191023_1_L2A/B12.tif"
size = int(urllib.request.urlopen(urllib.request.Request(href, method="HEAD"), timeout=60).headers["Content-Length"])


def net(label, fn):
    gdal.NetworkStatsReset()
    t = time.perf_counter()
    out = fn()
    st = json.loads(gdal.NetworkStatsGetAsSerializedJSON())
    got = st.get("methods", {}).get("GET", {}).get("downloaded_bytes", 0)
    print(f"  {label}: {got:,} bytes downloaded ({got / size:.1%} of the file's {size:,}), "
          f"{st.get('methods', {}).get('GET', {}).get('count', 0)} GET requests, {time.perf_counter() - t:.1f} s")
    return out


ds = net("open (header only)", lambda: gdal.Open("/vsicurl/" + href))
b = ds.GetRasterBand(1)
print(f"  {ds.RasterXSize} x {ds.RasterYSize}, block {b.GetBlockSize()}, overviews "
      f"{[(b.GetOverview(i).XSize) for i in range(b.GetOverviewCount())]}, scale {b.GetScale()}, offset {b.GetOffset()}")
net("whole tile at the smallest overview (344 x 344)", lambda: b.GetOverview(b.GetOverviewCount() - 1).ReadAsArray())
gt = ds.GetGeoTransform()
# the event box in EPSG:32749 (tile CRS)
from osgeo import osr  # noqa: E402
src = osr.SpatialReference(); src.ImportFromEPSG(4326); src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
dst = osr.SpatialReference(); dst.ImportFromEPSG(32749)
ct = osr.CoordinateTransformation(src, dst)
xs, ys = zip(*[ct.TransformPoint(x, y)[:2] for x in EVENT[::2] for y in EVENT[1::2]])
x0, x1 = int((min(xs) - gt[0]) / gt[1]), int((max(xs) - gt[0]) / gt[1]) + 1
y0, y1 = int((max(ys) - gt[3]) / gt[5]), int((min(ys) - gt[3]) / gt[5]) + 1
print(f"  event box in the tile: columns {x0}-{x1}, rows {y0}-{y1} ({(x1 - x0) * 20 / 1000:.1f} x {(y1 - y0) * 20 / 1000:.1f} km)")
arr = net("event box at full resolution (20 m)", lambda: b.ReadAsArray(x0, y0, x1 - x0, y1 - y0))
print(f"  DN in the event box: min {arr[arr > 0].min()}, median {int(np.median(arr[arr > 0]))}, max {arr.max()}; "
      f"as reflectance (DN x 0.0001 - 0.1): median {np.median(arr[arr > 0]) * 0.0001 - 0.1:.4f}")
ds = None

# --- 3. Scale and offset in the item --------------------------------------------------------------------------------
for d in sorted(S2.glob("S2A_*")):
    it = json.loads((d / "item.json").read_text())
    p = it["properties"]
    rb = it["assets"]["swir22"]["raster:bands"][0]
    print(f"{d.name}: baseline {p['s2:processing_baseline']}, boa_offset_applied {p.get('earthsearch:boa_offset_applied')}, "
          f"scale {rb.get('scale')}, offset {rb.get('offset')}, nodata {rb.get('nodata')}")

# --- 4. Cloud share from SCL against the metadata -------------------------------------------------------------------
NAMES = {0: "no data", 1: "saturated or defective", 2: "dark area pixels", 3: "cloud shadows", 4: "vegetation",
         5: "not vegetated", 6: "water", 7: "unclassified", 8: "cloud medium probability", 9: "cloud high probability",
         10: "thin cirrus", 11: "snow"}
for d in sorted(S2.glob("S2A_*")):
    it = json.loads((d / "item.json").read_text())
    p = it["properties"]
    scl = gdal.Open(str(d / "SCL.tif")).ReadAsArray()
    c = Counter(dict(zip(*np.unique(scl, return_counts=True))))
    tot = scl.size - c[0]
    pct = {k: 100 * v / tot for k, v in c.items() if k}
    cloud = pct.get(8, 0) + pct.get(9, 0) + pct.get(10, 0)
    print(f"{d.name}: SCL classes % of valid pixels " +
          ", ".join(f"{k} {NAMES[k]} {v:.2f}" for k, v in sorted(pct.items())))
    print(f"  SCL 8+9+10 = {cloud:.3f}% ; eo:cloud_cover {p['eo:cloud_cover']:.3f}% ; "
          f"s2: high {p['s2:high_proba_clouds_percentage']:.3f} medium {p['s2:medium_proba_clouds_percentage']:.3f} "
          f"cirrus {p['s2:thin_cirrus_percentage']:.3f} shadow {p['s2:cloud_shadow_percentage']:.3f}; SCL shadow {pct.get(3, 0):.3f}")
    keep = np.isin(scl, [4, 5, 6])
    print(f"  kept by the mask (SCL 4, 5, 6): {keep.sum() / tot:.2%} of valid pixels")
