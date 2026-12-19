"""Measure the files of sample-data/ for the ledger: sizes, SHA-1, counts and simple checks.

  python sample-data/check_sample.py

Areas are geodesic, on the WGS 84 ellipsoid (pyproj.Geod), so they do not depend on a projection. Files not yet
built are reported as missing. Needs Python with geopandas, rasterio and netCDF4.
"""
import csv
import hashlib
from collections import Counter
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Geod

HERE = Path(__file__).resolve().parent
GEOD = Geod(ellps="WGS84")


def sha1(p: Path) -> str:
    return f"{p.stat().st_size:,} bytes, SHA-1 {hashlib.sha1(p.read_bytes()).hexdigest()}"


def km2(geoms) -> np.ndarray:
    return np.array([abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6 for g in geoms])


def boundaries() -> None:
    b = HERE / "kalteng_boundaries.gpkg"
    print(f"== {b.name}: {sha1(b)}")
    for layer in ("kabupaten", "kecamatan", "desa", "provinsi"):
        g = gpd.read_file(b, layer=layer)
        a = km2(g.geometry)
        print(f"  {layer}: {len(g)} features, {g.crs.to_epsg()}, area {a.sum():,.1f} km2, all valid {g.is_valid.all()}")
        if layer == "desa":
            print(f"    tipe {g['tipe'].value_counts().to_dict()}; status_batas {g['status_batas'].value_counts().to_dict()}")
        if layer == "kabupaten":
            for r, x in sorted(zip(g["kabupaten"], a), key=lambda t: -t[1]):
                print(f"    {r}: {x:,.1f} km2")


def hotspots() -> None:
    for name in ("firms_modis_2019.csv", "firms_viirs_snpp_2019.csv", "firms_viirs_noaa20_2019.csv"):
        p = HERE / name
        with p.open(newline="") as f:
            rows = list(csv.DictReader(f))
        lat = np.array([float(r["latitude"]) for r in rows]); lon = np.array([float(r["longitude"]) for r in rows])
        dates = sorted(r["acq_date"] for r in rows)
        print(f"== {name}: {sha1(p)}")
        print(f"  {len(rows):,} rows, columns {list(rows[0])}")
        print(f"  dates {dates[0]} to {dates[-1]}; lon {lon.min():.4f} to {lon.max():.4f}, lat {lat.min():.4f} to "
              f"{lat.max():.4f}")
        for col in ("type", "satellite", "confidence", "daynight", "version", "instrument"):
            c = Counter(r[col] for r in rows)
            if col == "confidence" and len(c) > 10:
                v = np.array([int(r[col]) for r in rows])
                print(f"  confidence 0-100: <30 {(v < 30).sum():,}, 30-79 {((v >= 30) & (v < 80)).sum():,}, "
                      f">=80 {(v >= 80).sum():,}")
            else:
                print(f"  {col}: {dict(sorted(c.items()))}")


def rasters() -> None:
    for name in ("kalteng_peat_cifor.tif", "kalteng_population_2019.tif", "kalteng_landcover_2020.tif"):
        p = HERE / name
        if not p.exists():
            print(f"== {name}: missing"); continue
        with rasterio.open(p) as r:
            a = r.read(1, masked=True)
            print(f"== {name}: {sha1(p)}")
            print(f"  {r.width} x {r.height}, cell {r.res[0]:.10f} deg, bounds {tuple(round(x, 6) for x in r.bounds)}, "
                  f"{r.crs}, {r.dtypes[0]}, nodata {r.nodata}")
            if r.dtypes[0] == "uint8":
                v, n = np.unique(a.compressed(), return_counts=True)
                print(f"  values: {dict(zip(v.tolist(), n.tolist()))}")
            else:
                print(f"  cells with data {a.count():,}, sum {a.sum():,.1f}, max {a.max():,.2f}")
                from rasterio.mask import mask
                kab = gpd.read_file(HERE / "kalteng_boundaries.gpkg", layer="kabupaten")
                inside, _ = mask(r, kab.geometry, crop=True, filled=False)       # cells whose centre is inside
                print(f"  sum inside Kalimantan Tengah (cell centres in the kabupaten layer): {inside.sum():,.1f}")


def era5() -> None:
    from netCDF4 import Dataset, num2date
    for name in ("kalteng_era5_wind_2019.nc", "kalteng_era5_rain_2019.nc"):
        p = HERE / name
        if not p.exists():
            print(f"== {name}: missing"); continue
        with Dataset(p) as d:
            t = d["time"]
            times = num2date(t[:], t.units)
            print(f"== {name}: {sha1(p)}")
            print(f"  {len(times)} times, {times[0]} to {times[-1]}; grid {len(d['latitude'])} x {len(d['longitude'])}, "
                  f"lat {float(d['latitude'][0])} to {float(d['latitude'][-1])}, lon {float(d['longitude'][0])} to "
                  f"{float(d['longitude'][-1])}")
            for v in d.variables:
                if d[v].ndim == 3:
                    x = d[v][:]
                    print(f"  {v} ({d[v].units}): min {float(x.min()):.3f}, mean {float(x.mean()):.3f}, max {float(x.max()):.3f}")
            if "u10" in d.variables:
                s = np.hypot(d["u10"][:], d["v10"][:])
                print(f"  wind speed: mean {float(s.mean()):.2f}, max {float(s.max()):.2f} m/s")


def sipongi() -> None:
    p = HERE / "sipongi_luas_kebakaran.csv"
    with p.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    print(f"== {p.name}: {sha1(p)}")
    print(f"  {len(rows)} rows, {len({r['id_mendagri'] for r in rows})} provinces, empty luas_ha "
          f"{sum(1 for r in rows if not r['luas_ha'])}")
    for r in rows:
        if r["id_mendagri"] == "62" and r["tahun"] in ("2015", "2019", "2023"):
            print(f"  Kalimantan Tengah {r['tahun']}: {r['luas_ha']} ha")


def confidence_by_pass():
    """VIIRS confidence class by day and night, and the range of scan and track, rows with type 0 (Chapter 3)."""
    for name in ("firms_viirs_snpp_2019.csv", "firms_viirs_noaa20_2019.csv", "firms_modis_2019.csv"):
        with open(HERE / name, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r["type"] == "0"]
        print(f"== {name}, type 0: {len(rows)} rows")
        if "viirs" in name:
            tab = {}
            for r in rows:
                tab[(r["daynight"], r["confidence"])] = tab.get((r["daynight"], r["confidence"]), 0) + 1
            print("  (daynight, confidence):", dict(sorted(tab.items())))
        for k in ("scan", "track"):
            v = [float(r[k]) for r in rows]
            print(f"  {k}: {min(v)} to {max(v)}")


if __name__ == "__main__":
    confidence_by_pass()
    boundaries()
    hotspots()
    rasters()
    era5()
    sipongi()
