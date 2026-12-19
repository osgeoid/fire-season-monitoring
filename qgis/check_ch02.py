"""Measure what Chapter 2 says: load a season of VIIRS hotspots, filter, index, and count them three ways.

  python-qgis.bat qgis/check_ch02.py

Builds the tutorial's GeoPackage `kalteng.gpkg` as Chapters 1 and 2 do (boundaries and SiPongi in Chapter 1, the
hotspots here), in a work folder (the variable FIRE_WORK, else fire-season-monitoring in the system's temp folder), then counts the hotspots
of Kalimantan Tengah by an expression filter, by an aggregate on the kabupaten and by a virtual layer. check_ch03.py
imports it. Times are those of the author's computer and only show proportions.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransformContext, QgsExpression,
                       QgsCoordinateTransform, QgsExpressionContext, QgsExpressionContextUtils, QgsFeatureRequest, QgsProject,
                       QgsVectorFileWriter, QgsVectorLayer)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = WORK / "kalteng.gpkg"
CRS = QgsCoordinateReferenceSystem("EPSG:9489")       # SRGI2013 / UTM zone 49S, chosen in Chapter 1

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
import processing  # noqa: E402
from processing.core.Processing import Processing  # noqa: E402

Processing.initialize()
PROJECT = QgsProject.instance()
PROJECT.setCrs(CRS)
PROJECT.setEllipsoid("EPSG:7030")


def csv_layer(name, extra=""):
    """A FIRMS file as the Data Source Manager loads it: points from longitude and latitude, in EPSG:4326."""
    uri = ((DATA / name).as_uri() + "?type=csv&detectTypes=yes&xField=longitude&yField=latitude&crs=EPSG:4326"
           "&geomType=point" + extra)
    layer = QgsVectorLayer(uri, Path(name).stem, "delimitedtext")
    assert layer.isValid(), uri
    return layer


def save(layer, name):
    """Save Features As, into kalteng.gpkg, in EPSG:9489: the filtered features only."""
    o = QgsVectorFileWriter.SaveVectorOptions()
    o.driverName = "GPKG"
    o.layerName = name
    o.ct = QgsCoordinateTransform(layer.crs(), CRS, PROJECT)
    o.actionOnExistingFile = (QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer if GPKG.exists()
                              else QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile)
    err = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(GPKG), QgsCoordinateTransformContext(), o)
    assert err[0] == QgsVectorFileWriter.WriterError.NoError, err
    out = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    assert out.isValid()
    return out


def evaluate(layer, text, feature=None):
    context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    if feature is not None:
        context.setFeature(feature)
    e = QgsExpression(text)
    e.prepare(context)
    v = e.evaluate(context)
    assert not e.hasEvalError(), (text, e.evalErrorString())
    return v


def chapter1():
    """What Chapter 1 leaves: kalteng.gpkg with the boundaries (EPSG:9489) and the SiPongi table."""
    WORK.mkdir(parents=True, exist_ok=True)
    if GPKG.exists():
        GPKG.unlink()
    for name in ("kabupaten", "kecamatan", "desa", "provinsi"):
        save(QgsVectorLayer(f"{DATA / 'kalteng_boundaries.gpkg'}|layername={name}", name, "ogr"), name)
    sp = QgsVectorLayer((DATA / "sipongi_luas_kebakaran.csv").as_uri() + "?type=csv&delimiter=;&detectTypes=yes&geomType=none",
                        "sipongi", "delimitedtext")
    save(sp, "sipongi")


def timed(f):
    t = time.perf_counter()
    v = f()
    return v, time.perf_counter() - t


def main():
    chapter1()
    kab = QgsVectorLayer(f"{GPKG}|layername=kabupaten", "kabupaten", "ogr")
    PROJECT.addMapLayer(kab)

    # 1. the file as loaded, with and without the spatial index of the provider
    raw, t = timed(lambda: csv_layer("firms_viirs_snpp_2019.csv"))
    print(f"S-NPP csv: {raw.featureCount()} rows, opened in {t:.2f} s; fields " + " | ".join(f"{f.name()} {f.typeName()}" for f in raw.fields()))
    f0 = next(raw.getFeatures())
    print(f"  first row as read: acq_date {f0['acq_date']!r}, acq_time {f0['acq_time']!r}, confidence {f0['confidence']!r}, type {f0['type']!r}")
    for name in ("firms_viirs_noaa20_2019.csv", "firms_modis_2019.csv"):
        other = csv_layer(name)
        print(f"{name}: {other.featureCount()} rows; fields " + " | ".join(f"{f.name()} {f.typeName()}" for f in other.fields()))
    print(f"  provider capabilities: spatial index {raw.dataProvider().hasSpatialIndex().name}")
    types = {}
    for f in raw.getFeatures():
        types[f["type"]] = types.get(f["type"], 0) + 1
    print("  rows by type:", dict(sorted(types.items())))

    # the box drawn on the map from the province: how far it reaches beyond it
    ext = raw.extent()
    print(f"  extent of the points: {ext.toString(3)}")

    # 2. a filter on the provider: only presumed vegetation fires
    raw.setSubsetString('"type" = 0')
    print(f"  provider filter \"type\" = 0 keeps {raw.featureCount()}")

    # 3. the kabupaten of every hotspot, by Join attributes by location, before and after the spatial index
    def join(layer):
        r = processing.run("native:joinattributesbylocation", {
            "INPUT": layer, "PREDICATE": [5], "JOIN": kab, "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
            "DISCARD_NONMATCHING": False, "PREFIX": "", "OUTPUT": "memory:"})
        return r["OUTPUT"], r.get("JOINED_COUNT")
    for label, extra in (("no index", ""), ("spatialIndex=yes", "&spatialIndex=yes")):
        lay = csv_layer("firms_viirs_snpp_2019.csv", extra)
        lay.setSubsetString('"type" = 0')
        (joined, count), t = timed(lambda: join(lay))
        print(f"  join attributes by location (within) on the csv, {label}: {joined.featureCount()} rows, "
              f"joined {count}, in {t:.1f} s; index {lay.dataProvider().hasSpatialIndex().name}")
    print(f"  joined layer CRS {joined.crs().authid()}; fields " + " | ".join(f.name() for f in joined.fields()))

    # 4. into kalteng.gpkg, in EPSG:9489
    before = GPKG.stat().st_size
    hs, t = timed(lambda: save(joined, "hotspots_snpp"))
    print(f"saved hotspots_snpp: {hs.featureCount()} features in {t:.1f} s, CRS {hs.crs().authid()}, "
          f"index {hs.dataProvider().hasSpatialIndex().name}; fields " + " | ".join(f"{f.name()} {f.typeName()}" for f in hs.fields()))
    print(f"  kalteng.gpkg {before:,} bytes before, {GPKG.stat().st_size:,} after")
    PROJECT.addMapLayer(hs)

    # 5a. a filter on the stored answer
    req = QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL'))
    n1, t = timed(lambda: sum(1 for _ in hs.getFeatures(req)))
    print(f"COUNT 1, filter \"kabupaten\" IS NOT NULL: {n1} ({t:.2f} s)")
    per1 = {}
    for f in hs.getFeatures(req):
        per1[f["kabupaten"]] = per1.get(f["kabupaten"], 0) + 1
    # 5b. Count points in polygon on the kabupaten, summed
    r, t = timed(lambda: processing.run("native:countpointsinpolygon", {"POLYGONS": kab, "POINTS": hs, "FIELD": "NUMPOINTS",
                                                                        "OUTPUT": "memory:"})["OUTPUT"])
    per2 = {f["kabupaten"]: f["NUMPOINTS"] for f in r.getFeatures()}
    print(f"COUNT 2, count points in polygon, sum of NUMPOINTS: {sum(per2.values())} ({t:.1f} s); same per kabupaten as the join: {per1 == per2}")
    print("  per kabupaten:", sorted(per2.items(), key=lambda kv: -kv[1]))
    # 5b'. the expression from the polygon side: overlay_contains on each kabupaten
    per3 = {}

    def contains():
        for f in kab.getFeatures():
            per3[f["kabupaten"]] = evaluate(kab, "array_length(overlay_contains('hotspots_snpp', $id))", f)
        return sum(per3.values())
    n3, t = timed(contains)
    print(f"COUNT 2', array_length(overlay_contains('hotspots_snpp', $id)) per kabupaten, summed: {n3} ({t:.1f} s); same as the join: {per3 == per1}")
    n3b, t = timed(lambda: evaluate(kab, "sum(array_length(overlay_contains('hotspots_snpp', $id)))", next(kab.getFeatures())))
    print(f"  as one aggregate expression: {n3b} ({t:.1f} s)")
    # 5c. a virtual layer: SQL with the spatial index
    queries = {
        "search frame": ("SELECT count(*) AS n FROM hotspots_snpp AS h, kabupaten AS k "
                         "WHERE h._search_frame_ = k.geometry AND ST_Within(h.geometry, k.geometry)"),
        "per kabupaten": ("SELECT k.kabupaten, count(*) AS n FROM kabupaten AS k JOIN hotspots_snpp AS h "
                          "ON h._search_frame_ = k.geometry AND ST_Within(h.geometry, k.geometry) GROUP BY k.kabupaten ORDER BY n DESC"),
        "by attribute": "SELECT kabupaten, count(*) AS n FROM hotspots_snpp WHERE kabupaten IS NOT NULL GROUP BY kabupaten",
    }
    for label, q in queries.items():
        def run():
            vl = QgsVectorLayer(f"?query={q}", "virtual_layer", "virtual")
            assert vl.isValid(), (label, vl.dataProvider().error().message() if vl.dataProvider() else "")
            return [tuple(f.attributes()) for f in vl.getFeatures()]
        rows, t = timed(run)
        print(f"COUNT 3, virtual layer, {label}: {rows if len(rows) < 3 else sum(r[-1] for r in rows)} ({t:.1f} s)")
    # 5d. the same question as an expression filter on the points, evaluated once per point
    r5 = QgsFeatureRequest(QgsExpression("overlay_within('kabupaten')"))
    n5, t = timed(lambda: sum(1 for _ in hs.getFeatures(r5)))
    print(f"  overlay_within('kabupaten') as a filter on hotspots_snpp: {n5} kept, {t:.1f} s")
    if os.environ.get("FIRE_PLAIN_SQL"):
        q = "SELECT count(*) AS n FROM hotspots_snpp AS h, kabupaten AS k WHERE ST_Within(h.geometry, k.geometry)"
        print(f"  plain virtual layer started at {time.strftime('%H:%M:%S')}")
        rows, t = timed(lambda: [tuple(f.attributes()) for f in QgsVectorLayer(f"?query={q}", "v", "virtual").getFeatures()])
        print(f"  plain virtual layer (no _search_frame_): {rows} ({t:.1f} s)")

    # 6. the season: hotspots of the province per month, and in the window of the project variables
    inside = [f for f in hs.getFeatures(req)]
    months = {}
    for f in inside:
        m = f["acq_date"].month()
        months[m] = months.get(m, 0) + 1
    print("  per month (UTC dates):", dict(sorted(months.items())))
    season = sum(v for m, v in months.items() if 7 <= m <= 11)
    print(f"  Jul to Nov: {season} of {len(inside)} = {100 * season / len(inside):.1f}%; Sep {months.get(9)} = {100 * months.get(9, 0) / len(inside):.1f}%")
    QgsExpressionContextUtils.setProjectVariables(PROJECT, {"season_start": "2019-07-01", "season_end": "2019-11-30", "utc_offset_h": "7"})
    filt = "\"kabupaten\" IS NOT NULL AND \"acq_date\" >= to_date(@season_start) AND \"acq_date\" <= to_date(@season_end)"
    r = QgsFeatureRequest(QgsExpression(filt))
    r.setExpressionContext(QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(hs)))
    print(f"  filter {filt}: {sum(1 for _ in hs.getFeatures(r))}")
    busiest = {}
    for f in inside:
        d = f["acq_date"].toString("yyyy-MM-dd")
        busiest[d] = busiest.get(d, 0) + 1
    print("  busiest UTC days:", sorted(busiest.items(), key=lambda kv: -kv[1])[:5], "days with any:", len(busiest))
    outside = hs.featureCount() - len(inside)
    print(f"  outside the province (kabupaten NULL): {outside}")


if __name__ == "__main__":
    main()
    app.exitQgis()
