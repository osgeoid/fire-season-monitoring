"""Make the ERA5 files of sample-data/: wind every 6 hours and daily rain over Kalimantan Tengah, July to November 2019.

  python-qgis.bat sample-data/make_era5.py <cache folder>             (the Python of QGIS, for its GDAL)
  python-qgis.bat sample-data/make_era5.py <cache folder> --test      two days only, written to the cache folder

Source: ERA5 hourly reanalysis on single levels (Hersbach et al. 2020), in the public copy of Google's ARCO-ERA5
project, read anonymously (no account) with GDAL's Zarr driver:
  /vsigs/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3      (GS_NO_SIGN_REQUEST=YES)
  arrays 10m_u_component_of_wind, 10m_v_component_of_wind (m/s) and total_precipitation (m), 0.25 degrees, hourly.
Each chunk of the store is one hour of the whole globe, so every hour read downloads the globe (1.9 MB of rain,
3.3 MB of each wind component). The whole build transfers about 11 GB; reads run in 16 threads and each read is
cached in the cache folder as a .npy file, so an interrupted run continues where it stopped.

Box: 108.00 to 119.00 E, 4.00 N to 7.00 S (45 x 45 cells): Kalimantan Tengah (110.73 to 115.85 E, 3.54 S to 0.79 N)
with room for smoke carried out of the province.

Results, regular latitude-longitude grids in CF netCDF (EPSG:4326), opened by QGIS as mesh layers:
  kalteng_era5_wind_2019.nc  u10, v10 (m/s) at 00, 06, 12 and 18 UTC, 2019-07-01 00:00 to 2019-11-30 18:00 UTC:
                             612 times, values as stored in ERA5
  kalteng_era5_rain_2019.nc  tp (mm), the rain of each UTC day, 2019-07-01 to 2019-11-30: 153 days. ERA5's hourly
                             total_precipitation at hour H is the rain of the hour ending at H, so the day D is the
                             sum of the hours D 01:00 to D+1 00:00 UTC (24 values), times 1000 from m to mm.
                             Sums a little below 0 (ERA5 stores tiny negative hourly values; the test run's smallest
                             daily sum was -0.00004 mm) are set to 0, and the script prints how many
Days are UTC days (07:00 to 07:00 WIB); the chapters say so. Compressed with DEFLATE.
"""
import datetime as dt
import hashlib
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

os.environ["GS_NO_SIGN_REQUEST"] = "YES"
from osgeo import gdal, osr  # noqa: E402

gdal.UseExceptions()
STORE = "/vsigs/gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
EPOCH = dt.datetime(1900, 1, 1)
WEST, EAST, NORTH, SOUTH, RES = 108.0, 119.0, 4.0, -7.0, 0.25
ROW0, ROW1 = int((90 - NORTH) / RES), int((90 - SOUTH) / RES) + 1        # store latitude runs 90 to -90
COL0, COL1 = int(WEST / RES), int(EAST / RES) + 1                         # store longitude runs 0 to 359.75
LATS = 90 - RES * np.arange(ROW0, ROW1)
LONS = RES * np.arange(COL0, COL1)
HERE = Path(__file__).resolve().parent
_local = threading.local()


def hours(t: dt.datetime) -> int:
    return int((t - EPOCH).total_seconds() // 3600)


def array(name: str):
    if not hasattr(_local, "arrays"):
        _local.root = gdal.OpenEx(STORE, gdal.OF_MULTIDIM_RASTER).GetRootGroup()
        _local.arrays = {}
    if name not in _local.arrays:
        _local.arrays[name] = _local.root.OpenMDArray(name)
    return _local.arrays[name]


def read(job, cache: Path) -> np.ndarray:
    name, h = job
    f = cache / f"{name}_{h}.npy"
    if f.exists():
        return np.load(f)
    for attempt in range(8):
        try:
            v = array(name).ReadAsArray(array_start_idx=[h, ROW0, COL0],
                                        count=[1, ROW1 - ROW0, COL1 - COL0])[0].astype("float32")
            break
        except RuntimeError as e:
            if attempt == 7:
                raise
            print(f"  retry {name} {h}: {e}", flush=True)
            for attr in ("arrays", "root"):              # a failed read can leave the handle broken: open again
                if hasattr(_local, attr):
                    delattr(_local, attr)
            time.sleep(10 * (attempt + 1))
    np.save(f, v)
    return v


def check_time_axis() -> None:
    """The time index of the store is hours since 1900-01-01: confirm it before trusting index = hours."""
    t = gdal.OpenEx(STORE, gdal.OF_MULTIDIM_RASTER).GetRootGroup().OpenMDArray("time")
    h = hours(dt.datetime(2019, 7, 1))
    v = t.ReadAsArray(array_start_idx=[h], count=[1])[0]
    assert int(v) == h and "1900-01-01" in t.GetUnit(), (v, h, t.GetUnit())


def write(path: Path, times: list, variables: dict) -> None:
    """variables: name -> (array [time, lat, lon], units, long_name, standard_name)."""
    if path.exists():
        path.unlink()
    ds = gdal.GetDriverByName("netCDF").CreateMultiDimensional(str(path), [], ["FORMAT=NC4"])
    root = ds.GetRootGroup()
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    dims = {}
    for name, values, attrs, typ in [
        ("time", np.array(times, dtype="float64"), {"units": "hours since 1900-01-01 00:00:00", "calendar": "gregorian",
                                                   "standard_name": "time", "axis": "T"}, gdal.GDT_Float64),
        ("latitude", LATS, {"units": "degrees_north", "standard_name": "latitude", "axis": "Y"}, gdal.GDT_Float64),
        ("longitude", LONS, {"units": "degrees_east", "standard_name": "longitude", "axis": "X"}, gdal.GDT_Float64)]:
        d = root.CreateDimension(name, "TEMPORAL" if name == "time" else ("HORIZONTAL_Y" if name == "latitude"
                                                                           else "HORIZONTAL_X"), None, len(values))
        a = root.CreateMDArray(name, [d], gdal.ExtendedDataType.Create(typ))
        a.Write(values)
        for k, v in attrs.items():
            a.CreateAttribute(k, [], gdal.ExtendedDataType.CreateString()).Write(v)
        dims[name] = d
    for name, (values, units, long_name, standard_name) in variables.items():
        a = root.CreateMDArray(name, [dims["time"], dims["latitude"], dims["longitude"]],
                               gdal.ExtendedDataType.Create(gdal.GDT_Float32), ["COMPRESS=DEFLATE", "ZLEVEL=6"])
        a.Write(values.astype("float32"))
        a.SetSpatialRef(srs)                       # writes a CF grid_mapping, so QGIS knows the layer is EPSG:4326
        for k, v in {"units": units, "long_name": long_name, "standard_name": standard_name}.items():
            a.CreateAttribute(k, [], gdal.ExtendedDataType.CreateString()).Write(v)
    for k, v in {"Conventions": "CF-1.8",
                 "title": "ERA5 hourly single levels, clipped for the OSGeo Indonesia tutorial fire-season-monitoring",
                 "source": "ERA5 (Hersbach et al. 2020, doi:10.1002/qj.3803) via ARCO-ERA5, " + STORE,
                 "license": "CC-BY-4.0 (Copernicus Climate Change Service); contains modified C3S information 2019",
                 "history": f"{dt.date.today().isoformat()} sample-data/make_era5.py"}.items():
        root.CreateAttribute(k, [], gdal.ExtendedDataType.CreateString()).Write(v)
    ds = None


def main() -> None:
    cache = Path(sys.argv[1])
    test = "--test" in sys.argv
    cache.mkdir(parents=True, exist_ok=True)
    out = cache if test else HERE
    first, days = dt.datetime(2019, 7, 1), (2 if test else 153)
    check_time_axis()
    wind_h = [hours(first + dt.timedelta(hours=6 * k)) for k in range(4 * days)]
    rain_h = [hours(first + dt.timedelta(hours=k)) for k in range(1, 24 * days + 1)]
    jobs = ([("10m_u_component_of_wind", h) for h in wind_h] + [("10m_v_component_of_wind", h) for h in wind_h]
            + [("total_precipitation", h) for h in rain_h])
    print(f"{len(jobs)} hour reads, box {ROW1 - ROW0} x {COL1 - COL0} cells", flush=True)
    t0, done, got = time.time(), 0, {}
    with ThreadPoolExecutor(16) as ex:
        for job, v in zip(jobs, ex.map(lambda j: read(j, cache), jobs)):
            got[job] = v
            done += 1
            if done % 500 == 0:
                print(f"  {done}/{len(jobs)} in {time.time() - t0:.0f} s", flush=True)
    u = np.stack([got[("10m_u_component_of_wind", h)] for h in wind_h])
    v = np.stack([got[("10m_v_component_of_wind", h)] for h in wind_h])
    tp = np.stack([got[("total_precipitation", h)] for h in rain_h]).reshape(days, 24, ROW1 - ROW0, COL1 - COL0)
    rain = tp.sum(axis=1) * 1000.0
    print(f"rain below 0 before clipping: {(rain < 0).sum()} cells, smallest {rain.min():.6f} mm", flush=True)
    rain = np.maximum(rain, 0.0)
    rain_t = [hours(first + dt.timedelta(days=k)) for k in range(days)]
    wind = out / "kalteng_era5_wind_2019.nc"
    rainf = out / "kalteng_era5_rain_2019.nc"
    write(wind, wind_h, {"u10": (u, "m s-1", "10 metre U wind component", "eastward_wind"),
                         "v10": (v, "m s-1", "10 metre V wind component", "northward_wind")})
    write(rainf, rain_t, {"tp": (rain, "mm", "Total precipitation of the UTC day", "precipitation_amount")})
    print(f"done in {time.time() - t0:.0f} s")
    for f in (wind, rainf):
        print(f"{f.name}: {f.stat().st_size:,} bytes, SHA-1 {hashlib.sha1(f.read_bytes()).hexdigest()}")
    print(f"wind speed mean {np.hypot(u, v).mean():.2f} m/s, max {np.hypot(u, v).max():.2f}; "
          f"rain per day mean {rain.mean():.2f} mm, max {rain.max():.1f} mm; negative rain cells {(rain < 0).sum()}")


if __name__ == "__main__":
    main()
