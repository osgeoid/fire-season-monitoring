"""Make sample-data/kalteng_peat_cifor.tif: peat extent in the box of the tutorial, from CIFOR.

  python sample-data/make_peat.py <TROP-SUBTROP_PeatV21_2016_CIFOR.tif>

The download (2026-12-19, no account needed): Gumbricht, T., Román-Cuesta, R.M., Verchot, L.V., Herold, M.,
Wittmann, F., Householder, E., Herold, N., Murdiyarso, D. Tropical and Subtropical Wetlands Distribution, version
2.1, CIFOR, doi:10.17528/CIFOR/DATA.00058, file TROP-SUBTROP_PeatV21_2016_CIFOR.7z (Dataverse file id 3261,
40,516,628 bytes, MD5 f8a2b87b10b903ce20b3c785dd529326, as listed by the Dataverse API), unpacked with 7-Zip. Terms
of use on the record: CC BY 4.0, "You may copy, distribute and transmit the data as long as you acknowledge the
source". Method: Gumbricht et al. 2017, Global Change Biology 23(9):3581-3599 (DOI to confirm before citing).

Result: the cells of the box 108.00 to 119.00 E, 7.00 S to 4.00 N, values unchanged (uint8: 1 peat, 0 not peat,
16 no data), EPSG:4326, on the source grid (cells of 0.0011140 degrees, about 124 m), compressed with DEFLATE. The
window is snapped outward to whole source cells.
"""
import hashlib
import math
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window, from_bounds

OUT = Path(__file__).resolve().parent / "kalteng_peat_cifor.tif"
WEST, SOUTH, EAST, NORTH = 108.0, -7.0, 119.0, 4.0


def main() -> None:
    with rasterio.open(sys.argv[1]) as src:
        w = from_bounds(WEST, SOUTH, EAST, NORTH, src.transform)
        c0, r0 = math.floor(w.col_off), math.floor(w.row_off)
        win = Window(c0, r0, math.ceil(w.col_off + w.width) - c0, math.ceil(w.row_off + w.height) - r0)
        a = src.read(1, window=win)
        prof = src.profile.copy()
        prof.update(width=a.shape[1], height=a.shape[0], transform=src.window_transform(win), compress="deflate",
                    predictor=2, tiled=True, blockxsize=512, blockysize=512, BIGTIFF="NO")
        prof.pop("photometric", None)
    with rasterio.open(OUT, "w", **prof) as dst:
        dst.write(a, 1)
    vals, n = np.unique(a, return_counts=True)
    print(f"{OUT.name}: {a.shape[1]} x {a.shape[0]} cells, bounds {rasterio.open(OUT).bounds}, "
          f"values {dict(zip(vals.tolist(), n.tolist()))}")
    print(f"{OUT.stat().st_size:,} bytes, SHA-1 {hashlib.sha1(OUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
