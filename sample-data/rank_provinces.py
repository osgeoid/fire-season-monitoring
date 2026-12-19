"""Why Kalimantan Tengah: hotspots of 2019 per province, month, sensor and confidence, from the FIRMS yearly country files.
  python sample-data/rank_provinces.py <folder with the three 2019 CSVs> <bataswilayah_20260601_clean.gpkg>
Only type 0 (presumed vegetation fire) is counted. Provinces from BIG 2026-06-01 (idn-bnd)."""
import sys
from pathlib import Path
import geopandas as gpd
import pandas as pd
folder, bnd = Path(sys.argv[1]), sys.argv[2]
prov = gpd.read_file(bnd, layer="provinsi")[["WADMPR", "geometry"]]
PROV = ["KALIMANTAN TENGAH", "SUMATERA SELATAN"]
rows = []
for f, sensor in [("modis_2019_Indonesia.csv", "MODIS"), ("viirs-snpp_2019_Indonesia.csv", "VIIRS S-NPP"),
                  ("viirs-jpss1_2019_Indonesia.csv", "VIIRS NOAA-20")]:
    d = pd.read_csv(folder / f, dtype={"acq_time": str})
    print(f"{sensor}: {len(d):,} rows, type counts {d['type'].value_counts().to_dict()}")
    d = d[d["type"] == 0]
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.longitude, d.latitude), crs="EPSG:4326")
    g = gpd.sjoin(g, prov, predicate="within", how="left")
    g["sensor"] = sensor
    g["month"] = g["acq_date"].str[5:7]
    rows.append(g.drop(columns="geometry"))
a = pd.concat(rows)
a["province"] = a["WADMPR"].str.upper()
print("\nIndonesia, type 0, by sensor:", a.groupby("sensor").size().to_dict())
s = a[a["province"].isin(PROV)]
print("\nBy province and sensor:\n", s.groupby(["province", "sensor"]).size().unstack())
print("\nBy month (VIIRS S-NPP):\n", s[s.sensor == "VIIRS S-NPP"].groupby(["province", "month"]).size().unstack(0).fillna(0).astype(int))
print("\nConfidence (VIIRS S-NPP):\n", s[s.sensor == "VIIRS S-NPP"].groupby(["province", "confidence"]).size().unstack())
print("\nDay/night (VIIRS S-NPP):\n", s[s.sensor == "VIIRS S-NPP"].groupby(["province", "daynight"]).size().unstack())
top = a[a.sensor == "VIIRS S-NPP"].groupby("province").size().sort_values(ascending=False).head(6)
print("\nTop provinces, VIIRS S-NPP:\n", top)
