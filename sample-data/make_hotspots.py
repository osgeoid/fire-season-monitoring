"""Make the hotspot files of sample-data/: FIRMS active fires of 2019 in the box of the tutorial, three sensors.

  python sample-data/make_hotspots.py <folder with the three FIRMS files>

The downloads (2026-12-18 17:44 UTC, no account or key needed), the yearly country files of NASA FIRMS, standard
(science) processing:
  https://firms.modaps.eosdis.nasa.gov/data/country/modis/2019/modis_2019_Indonesia.csv            7,142,482 bytes
  https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/2019/viirs-snpp_2019_Indonesia.csv  34,617,768 bytes
  https://firms.modaps.eosdis.nasa.gov/data/country/viirs-jpss1/2019/viirs-jpss1_2019_Indonesia.csv 35,526,723 bytes
(the list of all such files: https://firms.modaps.eosdis.nasa.gov/data/country/yearly_summary_files.txt)

Results: firms_modis_2019.csv, firms_viirs_snpp_2019.csv, firms_viirs_noaa20_2019.csv. Every row of the source
whose point lies in the box 108.00 to 119.00 E, 7.00 S to 4.00 N (the box of the ERA5 files) is copied unchanged,
byte for byte, with the header: all of 2019 and every `type` (0 vegetation fire, 1 volcano, 2 other static land
source, 3 offshore), so the chapters can filter them. Points on the box edge are kept. `acq_date` and `acq_time`
are UTC, as FIRMS gives them.
"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEST, EAST, SOUTH, NORTH = 108.0, 119.0, -7.0, 4.0
FILES = {"modis_2019_Indonesia.csv": "firms_modis_2019.csv",
         "viirs-snpp_2019_Indonesia.csv": "firms_viirs_snpp_2019.csv",
         "viirs-jpss1_2019_Indonesia.csv": "firms_viirs_noaa20_2019.csv"}


def main() -> None:
    folder = Path(sys.argv[1])
    for src, dst in FILES.items():
        raw = (folder / src).read_bytes()
        lines = raw.split(b"\n")
        header = lines[0].decode().strip().split(",")
        ilat, ilon = header.index("latitude"), header.index("longitude")
        keep, total = [lines[0]], 0
        for line in lines[1:]:
            if not line.strip():
                continue
            total += 1
            f = line.split(b",")
            lat, lon = float(f[ilat]), float(f[ilon])
            if SOUTH <= lat <= NORTH and WEST <= lon <= EAST:
                keep.append(line)
        out = HERE / dst
        out.write_bytes(b"\n".join(keep) + b"\n")
        print(f"{dst}: {len(keep) - 1:,} of {total:,} rows; {out.stat().st_size:,} bytes, "
              f"SHA-1 {hashlib.sha1(out.read_bytes()).hexdigest()}; source SHA-1 {hashlib.sha1(raw).hexdigest()}")


if __name__ == "__main__":
    main()
