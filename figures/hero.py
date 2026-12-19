"""Hero image of the two home pages (en/index.qmd, id/index.qmd): the 2019 fire season of Kalimantan Tengah as the
tutorial counts it, on the peat it burned on.

The VIIRS detections of S-NPP and NOAA-20 (`firms_viirs_snpp_2019.csv`, `firms_viirs_noaa20_2019.csv`) of the season
1 July to 30 November 2019 by their date in WIB (UTC + 7 hours), of type 0 (presumed vegetation fire), as Chapter 3
keeps them, within the 14 kabupaten
and kota of `kalteng_boundaries.gpkg`, as Chapter 12's model selects them: one small red dot each, so that where they
crowd the province turns dark red. Under them the peat of `kalteng_peat_cifor.tif` (value 1) in the province in brown,
the kabupaten
in a pale sand colour with white borders, and the other provinces of the boundary file in grey. North is up, and
distances keep their scale (longitude times the cosine of the province's middle latitude). The banner is 3.5 times as
wide as it is high, so the whole province fits in its height with the neighbouring provinces on both sides.

Reads sample-data/ only. Writes assets/hero/hero.webp, 1800 x 517 px like the hero of the other OSGeo Indonesia
tutorials, and prints the numbers the caption uses; the season's detections and those on peat must equal Chapter 12's
181,386 and 87,298 (ledger L41). Run from the repository root: python figures/hero.py
"""
from pathlib import Path

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from shapely import affinity

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.transforms import Affine2D  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "sample-data"
OUT = ROOT / "assets" / "hero" / "hero.webp"
W, H = 1800, 517
SCALE = 2                                   # drawn at twice the size, then reduced
SEA, LAND, OTHER, COAST = "#eef2f5", "#ece8dc", "#dfdcd3", "#b9b4a6"
PEAT, FIRE, BORDER = "#a8875a", "#c0392b", "#ffffff"
MARGIN = 0.05                               # of the height, above and below
START, END = "2019-07-01", "2019-11-30"

bounds = DATA / "kalteng_boundaries.gpkg"
kab = gpd.read_file(bounds, layer="kabupaten")
prov = gpd.read_file(bounds, layer="provinsi")
province = kab.union_all()
lat0 = float(province.centroid.y)
k = np.cos(np.radians(lat0))                # one degree of longitude, in degrees of latitude


def flat(geoms):
    """Longitude times cos(lat0): the same scale in both directions."""
    return geoms.apply(lambda g: affinity.scale(g, xfact=k, yfact=1, origin=(0, 0)))


x0, y0, x1, y1 = flat(kab.geometry).total_bounds
height = (y1 - y0) * (1 + 2 * MARGIN)
width = height * W / H
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
print(f"province {(x1 - x0) * 111.32:.0f} km across and {(y1 - y0) * 111.32:.0f} km from north to south; "
      f"the banner shows {width * 111.32:.0f} by {height * 111.32:.0f} km")

# the season's detections, as Chapter 12 selects them: both VIIRS satellites, date in WIB, within a kabupaten
det = pd.concat([pd.read_csv(DATA / f"firms_viirs_{s}_2019.csv") for s in ("snpp", "noaa20")], ignore_index=True)
det = det[det["type"] == 0]
t_utc = pd.to_datetime(det["acq_date"]) + pd.to_timedelta(det["acq_time"] // 100, unit="h") \
    + pd.to_timedelta(det["acq_time"] % 100, unit="m")
det["date_wib"] = (t_utc + pd.Timedelta(hours=7)).dt.strftime("%Y-%m-%d")
det = det[(det["date_wib"] >= START) & (det["date_wib"] <= END)]
det = gpd.GeoDataFrame(det, geometry=gpd.points_from_xy(det["longitude"], det["latitude"]), crs="EPSG:4326")
det = det[det.within(province)]

with rasterio.open(DATA / "kalteng_peat_cifor.tif") as src:
    peat = src.read(1)
    outside = geometry_mask([province], out_shape=peat.shape, transform=src.transform)
    t = src.transform
    on_peat = np.array([v[0] for v in src.sample(zip(det.geometry.x, det.geometry.y))]) == 1
print(f"detections of the season in the province {len(det):,}; on peat {int(on_peat.sum()):,} "
      f"({on_peat.mean() * 100:.1f}%); peat cells in the province {int(((peat == 1) & ~outside).sum()):,}")
assert (len(det), int(on_peat.sum())) == (181386, 87298), "not the season of Chapter 12 (ledger L41)"

dpi = 100
fig = plt.figure(figsize=(W * SCALE / dpi, H * SCALE / dpi), dpi=dpi)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(cx - width / 2, cx + width / 2)
ax.set_ylim(cy - height / 2, cy + height / 2)
ax.set_aspect("equal")
ax.axis("off")
fig.patch.set_facecolor(SEA)
others = prov[~prov.geometry.within(province.buffer(0.01))]
gpd.GeoSeries(flat(others.geometry)).plot(ax=ax, color=OTHER, edgecolor=COAST, linewidth=0.4 * SCALE, zorder=1)
gpd.GeoSeries(flat(kab.geometry)).plot(ax=ax, color=LAND, edgecolor="none", zorder=2)
# the peat grid in degrees, scaled with the same transform as the vectors
left, top = t.c, t.f
right, bottom = left + t.a * peat.shape[1], top + t.e * peat.shape[0]
ax.imshow(np.ma.masked_where(outside | (peat != 1), peat), cmap=ListedColormap([PEAT]), extent=(left, right, bottom, top),
          interpolation="nearest", transform=Affine2D().scale(k, 1) + ax.transData, alpha=0.8, zorder=3)
gpd.GeoSeries(flat(kab.geometry)).boundary.plot(ax=ax, color=BORDER, linewidth=0.5 * SCALE, zorder=4)
gpd.GeoSeries(flat(gpd.GeoSeries([province]))).boundary.plot(ax=ax, color="#6b665c", linewidth=0.7 * SCALE, zorder=4)
ax.scatter(det.geometry.x * k, det.geometry.y, s=(0.9 * SCALE) ** 2, c=FIRE, alpha=0.25, linewidths=0, zorder=5)
ax.set_xlim(cx - width / 2, cx + width / 2)
ax.set_ylim(cy - height / 2, cy + height / 2)

tmp = OUT.with_suffix(".png")
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(tmp, dpi=dpi, facecolor=SEA)
plt.close(fig)
img = Image.open(tmp).convert("RGB").resize((W, H), Image.LANCZOS)
img.save(OUT, "webp", quality=88, method=6)
tmp.unlink()
print(f"wrote {OUT.relative_to(ROOT)}: {img.size[0]} x {img.size[1]} px, {OUT.stat().st_size / 1024:.0f} kB")
