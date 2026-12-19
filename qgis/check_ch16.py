"""Measure what Chapter 16 says about tiles for the web.

1. A project of the 2019 season for the web (peat, kabupaten, fire events on and off peat), saved as
   WORK/ch16/season_web.qgz for the pictures.
2. The XYZ tile count for the extent of the province and each zoom, from the formula.
3. Generate XYZ tiles (Directory), with and without Skip empty tiles: files per zoom against the formula, size, time,
   and the Leaflet page it writes.
4. Generate XYZ tiles (MBTiles): rows per zoom in the `tiles` table, the `metadata` table.
5. Write Vector Tiles (MBTiles): kabupaten, events and detections with their own zoom ranges; tiles per zoom; and
   the detections alone against the tiles that hold at least one detection, counted from the points.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch16.py. Needs FIRE_WORK with ch13/ (the outputs of the fire
season script for 2019-07-01 to 2019-11-30, from qgis/check_ch13.py).
"""
import gzip
import math
import struct
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFillSymbol,
                       QgsPalettedRasterRenderer, QgsProcessingContext, QgsProcessingFeedback, QgsProject,
                       QgsRasterLayer, QgsRectangle, QgsSingleSymbolRenderer, QgsVectorLayer, QgsVectorTileLayer,
                       QgsPalLayerSettings, QgsVectorLayerSimpleLabeling, QgsTextFormat, QgsTextBufferSettings)
from qgis.PyQt.QtGui import QColor

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
HERE = Path(sys.argv[0]).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
SEASON = WORK / "ch13"
OUT = WORK / "ch16"
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
P = QgsProject.instance()
ZMIN, ZMAX = 5, 11
WGS = QgsCoordinateReferenceSystem("EPSG:4326")


def vec(path, layer, name):
    lyr = QgsVectorLayer(f"{Path(path).as_posix()}|layername={layer}", name, "ogr")
    assert lyr.isValid(), path
    return lyr


def fill(color, stroke, width=0.3):
    return QgsFillSymbol.createSimple({"color": color, "outline_color": stroke, "outline_width": str(width)})


# --- 1. the project ---------------------------------------------------------------------------------------------
peat = QgsRasterLayer((DATA / "kalteng_peat_cifor.tif").as_posix(), "peat")
peat.setRenderer(QgsPalettedRasterRenderer(peat.dataProvider(), 1, [
    QgsPalettedRasterRenderer.Class(1, QColor("#d9c7a3"), "peat")]))
kab = vec(DATA / "kalteng_boundaries.gpkg", "kabupaten", "kabupaten")
kab.setRenderer(QgsSingleSymbolRenderer(fill("0,0,0,0", "#555555", 0.3)))
lab = QgsPalLayerSettings()
lab.fieldName = "kabupaten"
fmt = QgsTextFormat()
fmt.setSize(8)
buf = QgsTextBufferSettings()
buf.setEnabled(True)
buf.setSize(0.8)
fmt.setBuffer(buf)
lab.setFormat(fmt)
kab.setLabeling(QgsVectorLayerSimpleLabeling(lab))
kab.setLabelsEnabled(True)
on = vec(SEASON / "events_on_peat_province.gpkg", "events_on_peat_province", "events on peat")
on.setRenderer(QgsSingleSymbolRenderer(fill("#a6761d", "#5c3f0c", 0.2)))
off = vec(SEASON / "events_off_peat_province.gpkg", "events_off_peat_province", "events off peat")
off.setRenderer(QgsSingleSymbolRenderer(fill("#e6550d", "#8c2d04", 0.2)))
for lyr in (peat, kab, off, on):
    P.addMapLayer(lyr)
P.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
P.write(str(OUT / "season_web.qgz"))
det = vec(SEASON / "detections_with_peat_province.gpkg", "detections_with_peat_province", "detections")
print(f"layers: events on peat {on.featureCount()}, off {off.featureCount()}, detections {det.featureCount()}; "
      f"detection fields {[f.name() for f in det.fields()]}; event fields {[f.name() for f in on.fields()]}")

# --- 2. the formula ---------------------------------------------------------------------------------------------
ext = kab.extent()
ext = QgsCoordinateTransform(kab.crs(), WGS, P).transformBoundingBox(ext) if kab.crs() != WGS else ext
W, E, S, N = ext.xMinimum(), ext.xMaximum(), ext.yMinimum(), ext.yMaximum()
print(f"extent of the kabupaten layer, EPSG:4326: {W:.4f} to {E:.4f} E, {S:.4f} to {N:.4f} N")
EXTENT = f"{W},{E},{S},{N} [EPSG:4326]"


def tx(lon, z):
    return int(math.floor((lon + 180.0) / 360.0 * 2 ** z))


def ty(lat, z):
    r = math.radians(lat)
    return int(math.floor((1.0 - math.asinh(math.tan(r)) / math.pi) / 2.0 * 2 ** z))


formula = {}
for z in range(0, 15):
    x0, x1, y0, y1 = tx(W, z), tx(E, z), ty(N, z), ty(S, z)
    formula[z] = (x1 - x0 + 1) * (y1 - y0 + 1)
    print(f"  zoom {z:2d}: x {x0}..{x1} ({x1 - x0 + 1}), y {y0}..{y1} ({y1 - y0 + 1}), tiles {formula[z]:,}; "
          f"tile width at the equator {40075.016686 / 2 ** z:.2f} km")
print(f"formula, zooms {ZMIN} to {ZMAX}: {sum(formula[z] for z in range(ZMIN, ZMAX + 1)):,} tiles; "
      f"zooms 0 to 14: {sum(formula.values()):,}")

ctx = QgsProcessingContext()
ctx.setProject(P)
fb = QgsProcessingFeedback()


def count_dir(d):
    per = {}
    size = 0
    for f in Path(d).rglob("*.png"):
        z = int(f.relative_to(d).parts[0])
        per[z] = per.get(z, 0) + 1
        size += f.stat().st_size
    return dict(sorted(per.items())), size


# --- 3. directory ---------------------------------------------------------------------------------------------
for skip in (False, True):
    d = OUT / ("xyz_skip" if skip else "xyz")
    html = OUT / ("season_skip.html" if skip else "season.html")
    t = time.perf_counter()
    processing.run("native:tilesxyzdirectory", {
        "EXTENT": EXTENT, "ZOOM_MIN": ZMIN, "ZOOM_MAX": ZMAX, "TILE_FORMAT": 0, "SKIP_EMPTY_TILES": skip,
        "HTML_TITLE": "Fire season 2019, Kalimantan Tengah",
        "HTML_ATTRIBUTION": "Fire events from NASA FIRMS VIIRS; peat CIFOR (CC BY 4.0); boundaries BIG",
        "OUTPUT_DIRECTORY": str(d), "OUTPUT_HTML": str(html)}, context=ctx, feedback=fb)
    took = time.perf_counter() - t
    per, size = count_dir(d)
    print(f"Generate XYZ tiles (Directory), skip empty {skip}: {took:.1f} s, {sum(per.values()):,} files, "
          f"{size:,} bytes")
    for z, n in per.items():
        print(f"  zoom {z}: {n:,} files, formula {formula[z]:,}, equal {n == formula[z]}")
    sub = sorted(p.name for p in d.iterdir())
    print(f"  folders {sub}")
    if not skip:
        h = html.read_text(encoding="utf-8")
        import re
        print(f"  html {html.stat().st_size:,} bytes; leaflet {sorted(set(re.findall(r'leaflet@[0-9.]+', h)))}; "
              f"tile url {re.findall(r'L\.tileLayer\(\s*[\'\"]([^\'\"]+)', h)}; minZoom/maxZoom "
              f"{re.findall(r'(minZoom|maxZoom)\s*:\s*(\d+)', h)}; attribution present "
              f"{'NASA FIRMS' in h}")
        # one tile from the middle of the province at the top zoom: its corner in lon/lat
        z = ZMAX
        x, y = tx((W + E) / 2, z), ty((S + N) / 2, z)
        print(f"  middle tile at zoom {z}: {z}/{x}/{y}.png exists {(d / str(z) / str(x) / f'{y}.png').exists()}")

# --- 4. MBTiles ---------------------------------------------------------------------------------------------------
mb = OUT / "season.mbtiles"
t = time.perf_counter()
processing.run("native:tilesxyzmbtiles", {"EXTENT": EXTENT, "ZOOM_MIN": ZMIN, "ZOOM_MAX": ZMAX, "TILE_FORMAT": 0,
                                          "OUTPUT_FILE": str(mb)}, context=ctx, feedback=fb)
took = time.perf_counter() - t
con = sqlite3.connect(mb)
rows = dict(con.execute("select zoom_level, count(*) from tiles group by zoom_level").fetchall())
meta = dict(con.execute("select name, value from metadata").fetchall())
tables = [r[0] for r in con.execute("select name from sqlite_master where type in ('table','view')")]
z = ZMAX
x, y = tx((W + E) / 2, z), ty((S + N) / 2, z)
row = con.execute("select count(*) from tiles where zoom_level=? and tile_column=? and tile_row=?",
                  (z, x, 2 ** z - 1 - y)).fetchone()[0]
row_xyz = con.execute("select count(*) from tiles where zoom_level=? and tile_column=? and tile_row=?",
                      (z, x, y)).fetchone()[0]
con.close()
print(f"Generate XYZ tiles (MBTiles): {took:.1f} s, {mb.stat().st_size:,} bytes; tables {tables}; metadata {meta}")
for z in sorted(rows):
    print(f"  zoom {z}: {rows[z]:,} rows, formula {formula[z]:,}, equal {rows[z] == formula[z]}")
print(f"  the middle tile at zoom {ZMAX} as tile_row 2^z-1-y: {row}; as tile_row y: {row_xyz}")

# --- 5. vector tiles ----------------------------------------------------------------------------------------------
VZMIN, VZMAX = 4, 12


def varint(b, i):
    v = sh = 0
    while True:
        c = b[i]
        i += 1
        v |= (c & 0x7F) << sh
        sh += 7
        if c < 0x80:
            return v, i


def tile_layers(data):
    """The names of the layers in one Mapbox Vector Tile (field 3 of the tile, field 1 of each layer)."""
    u = gzip.decompress(data) if data[:2] == bytes([0x1F, 0x8B]) else data
    names, i = [], 0
    while i < len(u):
        tag, i = varint(u, i)
        n, i = varint(u, i) if tag & 7 == 2 else (0, i)
        if tag >> 3 == 3:
            lay, j = u[i:i + n], 0
            while j < len(lay):
                t, j = varint(lay, j)
                if t >> 3 == 1 and t & 7 == 2:
                    m, j = varint(lay, j)
                    names.append(lay[j:j + m].decode())
                    break
                if t & 7 == 0:
                    _, j = varint(lay, j)
                elif t & 7 == 2:
                    m, j = varint(lay, j)
                    j += m
                else:
                    break
        i += n
    return names


def writer_layer(lyr, name, zmin, zmax):
    return {"layer": lyr.source(), "layerName": name, "minZoom": zmin, "maxZoom": zmax, "filterExpression": ""}


def vt(path, layers, zmin=VZMIN, zmax=VZMAX):
    t = time.perf_counter()
    processing.run("native:writevectortiles_mbtiles", {
        "OUTPUT": str(path), "LAYERS": layers, "MIN_ZOOM": zmin, "MAX_ZOOM": zmax, "EXTENT": EXTENT,
        "META_NAME": "Fire season 2019", "META_ATTRIBUTION": "NASA FIRMS; CIFOR; BIG"}, context=ctx, feedback=fb)
    took = time.perf_counter() - t
    con = sqlite3.connect(path)
    per = dict(con.execute("select zoom_level, count(*) from tiles group by zoom_level").fetchall())
    meta = dict(con.execute("select name, value from metadata").fetchall())
    blob = con.execute("select tile_data from tiles order by length(tile_data) desc limit 1").fetchone()[0]
    con.close()
    return took, per, meta, blob


all_layers = [writer_layer(kab, "kabupaten", 4, 12), writer_layer(on, "events_on_peat", 6, 12),
              writer_layer(off, "events_off_peat", 6, 12), writer_layer(det, "detections", 10, 12)]
took, per, meta, blob = vt(OUT / "season_vector.mbtiles", all_layers)
print(f"Write Vector Tiles (MBTiles), four layers, zooms {VZMIN} to {VZMAX}: {took:.1f} s, "
      f"{(OUT / 'season_vector.mbtiles').stat().st_size:,} bytes; gzip-compressed tiles "
      f"{blob[:2] == bytes([0x1f, 0x8b])}; metadata keys {sorted(meta)}; minzoom {meta.get('minzoom')}, maxzoom "
      f"{meta.get('maxzoom')}, format {meta.get('format')}")
for z in sorted(per):
    print(f"  zoom {z}: {per[z]:,} tiles, formula {formula[z]:,}")
import json  # noqa: E402
print(f"  layers in the metadata (json, vector_layers): {[l['id'] for l in json.loads(meta['json'])['vector_layers']]}")
per_layer = {}
con = sqlite3.connect(OUT / "season_vector.mbtiles")
for z, d in con.execute("select zoom_level, tile_data from tiles"):
    for name in tile_layers(d):
        per_layer.setdefault(name, {}).setdefault(z, 0)
        per_layer[name][z] += 1
con.close()
for name, zs in per_layer.items():
    print(f"  layer name inside the tiles {name!r}: tiles per zoom {dict(sorted(zs.items()))}")
vtl = QgsVectorTileLayer(f"type=mbtiles&url={(OUT / 'season_vector.mbtiles').as_posix()}", "season vector")
print(f"  opened as a vector tile layer: valid {vtl.isValid()}, source zooms {vtl.sourceMinZoom()} to "
      f"{vtl.sourceMaxZoom()}, crs {vtl.crs().authid()}")

# the detections alone, at zooms 10 to 12, against the tiles that hold a detection
took, per, meta, blob = vt(OUT / "detections_vector.mbtiles", [writer_layer(det, "detections", 10, 12)], 10, 12)
to_merc = QgsCoordinateTransform(det.crs(), QgsCoordinateReferenceSystem("EPSG:3857"), P)
R = 20037508.342789244
pts = [to_merc.transform(f.geometry().asPoint()) for f in det.getFeatures()]
cells, buffered = {}, {}
BUF = 256 / 4096  # a margin of 1/16 of a tile around each tile
for z in (10, 11, 12):
    size = 2 * R / 2 ** z
    cells[z], buffered[z] = set(), set()
    for p in pts:
        fx, fy = (p.x() + R) / size, (R - p.y()) / size
        cells[z].add((math.floor(fx), math.floor(fy)))
        for x in range(math.floor(fx - BUF), math.floor(fx + BUF) + 1):
            for y in range(math.floor(fy - BUF), math.floor(fy + BUF) + 1):
                buffered[z].add((x, y))
print(f"Detections alone, zooms 10 to 12: {took:.1f} s, "
      f"{(OUT / 'detections_vector.mbtiles').stat().st_size:,} bytes")
for z in sorted(per):
    print(f"  zoom {z}: {per[z]:,} tiles written; tiles holding a detection, from the points {len(cells[z]):,}; "
          f"with a margin of 1/16 of a tile {len(buffered[z]):,}; formula for the extent {formula[z]:,}")
