"""Make sample-data/kalteng_boundaries.gpkg: desa, kecamatan and kabupaten of Kalimantan Tengah, and the provinces
around it, from Badan Informasi Geospasial.

  python sample-data/make_boundaries.py <bataswilayah_20260601_clean.gpkg>

Source: the administrative boundaries of BIG, release 2026-06-01, from
https://geoservices.big.go.id/rbi/rest/services/BATASWILAYAH , in the cleaned copy of the maintainer's `idn-bnd`
project (invalid rings repaired with no change of area, Z dropped, and the codes of BPS 2025_1 and Kemendagri 2025
added to every row from the BPS relation table, sig.bps.go.id/kode-relasi). The same source as the other tutorials
of the series.

Steps:
1. The desa of Kalimantan Tengah (a1name 'KALIMANTAN TENGAH'), TIPADM 1 (desa) and 2 (kelurahan).
2. The desa are simplified as one coverage with shapely.coverage_simplify, tolerance TOLERANCE degrees: each shared
   edge is simplified once for both neighbours, so no gaps or overlaps appear. The change of area is printed.
3. Kecamatan and kabupaten are merged from the simplified desa, so the three layers nest exactly. Kecamatan are
   merged by the Kemendagri code, which BIG's boundaries follow; desa whose BPS kecamatan code differs are listed.
   The merge is a plain union: the faster coverage union gave Danau Sembuluh (62.07.03) a self-touching ring.
4. `provinsi`: every province whose outline meets the box of the tutorial (108 to 119 E, 4 N to 7 S, the box of the
   ERA5 files), each simplified on its own at PROV_TOLERANCE degrees. For maps and for smoke that leaves the
   province; not for measuring.

EPSG:4326 is kept: choosing a projected CRS is part of Chapter 1. Both code systems are kept side by side. Needs
Python with geopandas and shapely 2.1 or later.
"""
import hashlib
import sys
from pathlib import Path

import geopandas as gpd
import shapely
from shapely.geometry import box

OUT = Path(__file__).resolve().parent / "kalteng_boundaries.gpkg"
WHERE = "a1name = 'KALIMANTAN TENGAH' AND TIPADM IN (1, 2)"
TOLERANCE = 0.0002                                    # degrees, about 22 m
PROV_TOLERANCE = 0.002                                # degrees, about 220 m
BOX = box(108.0, -7.0, 119.0, 4.0)
DESA = {"a4bps": "desa_bps", "a4wapp": "desa_kemendagri", "a4name": "desa", "a4type": "tipe",
        "a3bps": "kec_bps", "a3wapp": "kec_kemendagri", "a3name": "kecamatan",
        "a2bps": "kab_bps", "a2wapp": "kab_kemendagri", "a2name": "kabupaten",
        "Status": "status_batas", "LUASWH": "luas_big_km2"}
KEC = ["kec_kemendagri", "kecamatan", "kab_bps", "kab_kemendagri", "kabupaten"]
KAB = ["kab_bps", "kab_kemendagri", "kabupaten"]


def km2(g):
    return g.to_crs("EPSG:6933").area / 1e6          # an equal-area CRS, for the printed checks only


def main() -> None:
    src = sys.argv[1]
    g = gpd.read_file(src, layer="desa", where=WHERE)
    g = g[list(DESA) + ["geometry"]].rename(columns=DESA)
    g["kabupaten"] = g["kabupaten"].str.replace("KABUPATEN ", "", regex=False).str.title()
    g = g.sort_values(["kab_bps", "kec_bps", "desa_bps"]).reset_index(drop=True)
    assert shapely.coverage_is_valid(g.geometry.values), "the source desa are not a clean coverage"
    before, n = km2(g), shapely.get_num_coordinates(g.geometry.values).sum()
    g["geometry"] = shapely.coverage_simplify(g.geometry.values, TOLERANCE, simplify_boundary=True)
    assert shapely.coverage_is_valid(g.geometry.values) and g.is_valid.all()
    after, m = km2(g), shapely.get_num_coordinates(g.geometry.values).sum()
    print(f"desa: {len(g)} rows ({(g['tipe'].str.upper() == 'DESA').sum()} desa); vertices {n:,} -> {m:,}; "
          f"area {before.sum():,.2f} -> {after.sum():,.2f} km2, largest change in one desa "
          f"{(after - before).abs().max():.4f} km2")
    print("  status_batas:", g["status_batas"].value_counts().to_dict())

    split = g.groupby("kec_kemendagri")["kec_bps"].nunique()
    for kec in split[split > 1].index:
        rows = g[g["kec_kemendagri"] == kec]
        for code, part in rows.groupby("kec_bps"):
            print(f"  {kec} {rows['kecamatan'].iloc[0]}: BPS kecamatan {code} for {len(part)} desa")
    OUT.unlink(missing_ok=True)
    g.to_file(OUT, layer="desa", driver="GPKG")
    for name, cols in (("kecamatan", KEC), ("kabupaten", KAB)):
        d = g.dissolve(by=cols, as_index=False)[cols + ["geometry"]]      # unary union: method="coverage" left
        assert d.is_valid.all()                                           # a self-touching ring in one kecamatan
        d.to_file(OUT, layer=name, driver="GPKG")
        print(f"{name}: {len(d)} rows" + ("; " + ", ".join(f"{r.kabupaten} {a:,.0f}" for r, a in
                                                           zip(d.itertuples(), km2(d))) if name == "kabupaten" else ""))

    p = gpd.read_file(src, layer="provinsi")[["a1bps", "a1wapp", "WADMPR", "geometry"]]
    p = p.rename(columns={"a1bps": "prov_bps", "a1wapp": "prov_kemendagri", "WADMPR": "provinsi"})
    p = p[p.intersects(BOX)].reset_index(drop=True)
    p["geometry"] = p.geometry.simplify(PROV_TOLERANCE, preserve_topology=True)
    p.to_file(OUT, layer="provinsi", driver="GPKG")
    print(f"provinsi: {len(p)} rows: {', '.join(p['provinsi'])}")
    print(f"{OUT.name}: {OUT.stat().st_size / 1e6:.2f} MB, SHA-1 {hashlib.sha1(OUT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
