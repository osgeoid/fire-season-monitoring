"""Measure what Chapter 1 says: where Kalimantan Tengah lies, its area in each candidate CRS, and the SiPongi table.

  python-qgis.bat qgis/check_ch01.py

Loads the sample data the way the chapter does, and evaluates the chapter's expressions with QGIS itself, so the
numbers are those a reader sees in the preview. The numbers are in the ledger.
"""
from pathlib import Path

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsDistanceArea, QgsExpression,
                       QgsExpressionContext, QgsExpressionContextScope, QgsExpressionContextUtils, QgsFeatureRequest,
                       QgsPoint, QgsPointXY, QgsProject, QgsVectorLayer)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample-data"
app = QgsApplication([], False)
app.initQgis()

# a Transverse Mercator centred on the province, for comparison: the same parameters as UTM, another meridian
CUSTOM = "+proj=tmerc +lat_0=0 +lon_0=113.3 +k=0.9996 +x_0=500000 +y_0=10000000 +ellps=WGS84 +units=m +no_defs"


def crs_line(code):
    c = QgsCoordinateReferenceSystem(code)
    b = c.bounds()
    return (f"{code}: {c.description()}, units {c.mapUnits().name}, area of use {b.xMinimum():.2f} to "
            f"{b.xMaximum():.2f} E, {b.yMinimum():.2f} to {b.yMaximum():.2f}")


def evaluate(layer, text, feature=None, variables=None):
    context = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    if variables:
        scope = QgsExpressionContextScope()
        for k, v in variables.items():
            scope.setVariable(k, v)
        context.appendScope(scope)
    if feature is not None:
        context.setFeature(feature)
    e = QgsExpression(text)
    da = QgsDistanceArea()
    da.setSourceCrs(layer.crs(), QgsProject.instance().transformContext())
    da.setEllipsoid("EPSG:7030")                       # WGS 84, the ellipsoid of SRGI2013 in EPSG
    e.setGeomCalculator(da)
    e.setDistanceUnits(QgsProject.instance().distanceUnits())
    e.setAreaUnits(QgsProject.instance().areaUnits())
    value = e.evaluate(context)
    assert not e.hasEvalError(), (text, e.evalErrorString())
    return value


def main():
    found = {}
    for n in range(9468, 9500):
        d = QgsCoordinateReferenceSystem(f"EPSG:{n}").description()
        if d.startswith("SRGI2013 / UTM zone 4") or d.startswith("SRGI2013 / UTM zone 5"):
            found[d] = f"EPSG:{n}"
    print("SRGI2013 UTM codes:", found)
    s49, s50, n49 = found["SRGI2013 / UTM zone 49S"], found["SRGI2013 / UTM zone 50S"], found["SRGI2013 / UTM zone 49N"]
    for code in ("EPSG:4326", s49, s50, n49, "EPSG:32749"):
        print(crs_line(code))
    custom = QgsCoordinateReferenceSystem.fromProj(CUSTOM)
    print("custom TM valid:", custom.isValid(), custom.description(), "| as string in an expression:", end=" ")

    gpkg = DATA / "kalteng_boundaries.gpkg"
    kab = QgsVectorLayer(f"{gpkg}|layername=kabupaten", "kabupaten", "ogr")
    try:
        print(evaluate(kab, f"area(transform(make_point(113.3, -2), 'EPSG:4326', 'PROJ:{CUSTOM}'))"))
        CUST = f"'PROJ:{CUSTOM}'"
    except AssertionError as err:
        print("fails", err)
        CUST = None
    print(f"kabupaten: {kab.featureCount()} features, CRS {kab.crs().authid()}, extent {kab.extent().toString(4)}")
    zone = "floor((%s + 180) / 6) + 1"
    rows, total = [], {}
    keys = {"ell": "$area / 1000000",
            "49S": f"area(transform($geometry, 'EPSG:4326', '{s49}')) / 1000000",
            "50S": f"area(transform($geometry, 'EPSG:4326', '{s50}')) / 1000000",
            "49N": f"area(transform($geometry, 'EPSG:4326', '{n49}')) / 1000000"}
    if CUST:
        keys["TM"] = f"area(transform($geometry, 'EPSG:4326', {CUST})) / 1000000"
    for f in kab.getFeatures():
        v = {k: evaluate(kab, t, f) for k, t in keys.items()}
        for k in v:
            total[k] = total.get(k, 0) + v[k]
        west, east = evaluate(kab, zone % "x_min($geometry)", f), evaluate(kab, zone % "x_max($geometry)", f)
        e114 = evaluate(kab, "area(intersection($geometry, geom_from_wkt('POLYGON((114 -5, 117 -5, 117 2, 114 2, 114 -5))'))) / area($geometry) * 100", f)
        n0 = evaluate(kab, "area(intersection($geometry, geom_from_wkt('POLYGON((110 0, 117 0, 117 2, 110 2, 110 0))'))) / area($geometry) * 100", f)
        print(f"  {f['kab_bps']} {f['kabupaten']:19s} x {evaluate(kab, 'x_min($geometry)', f):.3f} to {evaluate(kab, 'x_max($geometry)', f):.3f}, "
              f"y {evaluate(kab, 'y_min($geometry)', f):.3f} to {evaluate(kab, 'y_max($geometry)', f):.3f}, zones {west}-{east}, "
              f"east of 114E {e114:5.1f}%, north of 0 {n0:5.1f}% | ell {v['ell']:9.2f} | "
              + " | ".join(f"{k} {v[k]:9.2f} ({100 * (v[k] / v['ell'] - 1):+.3f}%)" for k in v if k != "ell"))
    print("  province: " + " | ".join(f"{k} {total[k]:.2f}" + ("" if k == "ell" else f" ({100 * (total[k] / total['ell'] - 1):+.3f}%)") for k in total))
    for t in ("aggregate(@layer, 'min', x_min($geometry))", "aggregate(@layer, 'max', x_max($geometry))",
              "aggregate(@layer, 'min', y_min($geometry))", "aggregate(@layer, 'max', y_max($geometry))"):
        print(f"  {t} = {evaluate(kab, t):.4f}")
    whole = "aggregate(@layer, 'collect', $geometry)"
    print(f"  province east of 114 E (planar degrees): {evaluate(kab, f'area(intersection({whole}, geom_from_wkt(\'POLYGON((114 -5, 117 -5, 117 2, 114 2, 114 -5))\'))) / area({whole}) * 100'):.2f}%; "
          f"north of the equator: {evaluate(kab, f'area(intersection({whole}, geom_from_wkt(\'POLYGON((110 0, 117 0, 117 2, 110 2, 110 0))\'))) / area({whole}) * 100'):.2f}%")

    # northings of the north and south tips in the S and N zones
    for code in (s49, n49):
        ymax = evaluate(kab, f"aggregate(@layer, 'max', y_max(transform($geometry, 'EPSG:4326', '{code}')))")
        ymin = evaluate(kab, f"aggregate(@layer, 'min', y_min(transform($geometry, 'EPSG:4326', '{code}')))")
        xmin = evaluate(kab, f"aggregate(@layer, 'min', x_min(transform($geometry, 'EPSG:4326', '{code}')))")
        xmax = evaluate(kab, f"aggregate(@layer, 'max', x_max(transform($geometry, 'EPSG:4326', '{code}')))")
        print(f"  in {code}: easting {xmin:,.0f} to {xmax:,.0f}; northing {ymin:,.0f} to {ymax:,.0f}")

    # scale factor at points across the province
    for code in (s49, s50) + ((CUSTOM,) if CUST else ()):
        c = QgsCoordinateReferenceSystem.fromProj(code) if code.startswith("+") else QgsCoordinateReferenceSystem(code)
        out = []
        for lon in (110.73, 111.0, 113.3, 114.0, 115.85):
            f = c.factors(QgsPoint(lon, -1.5))
            out.append(f"{lon}: k {f.meridionalScale():.5f} area {f.arealScale():.5f}")
        print(f"  scale in {c.description() or 'custom TM'}: " + "; ".join(out))

    # a length: Palangka Raya to Pangkalan Bun, centroids of the two kabupaten
    da = QgsDistanceArea()
    da.setSourceCrs(kab.crs(), QgsProject.instance().transformContext())
    da.setEllipsoid("EPSG:7030")
    pts = {f["kabupaten"]: f.geometry().pointOnSurface().asPoint() for f in kab.getFeatures()}
    a, b = pts["Kota Palangkaraya"], pts["Kotawaringin Barat"]
    line = f"make_line(make_point({a.x()}, {a.y()}), make_point({b.x()}, {b.y()}))"
    ell = da.measureLine(a, b)
    out = [f"ellipsoid {ell / 1000:.3f} km"]
    for code in (s49, s50):
        z = evaluate(kab, f"length(transform({line}, 'EPSG:4326', '{code}'))")
        out.append(f"{code} {z / 1000:.3f} km ({100 * (z / ell - 1):+.3f}%)")
    print("  point on surface Kota Palangkaraya to Kotawaringin Barat: " + "; ".join(out))
    print("  degree sizes at 2 S, 113 E: one degree of longitude "
          f"{da.measureLine(QgsPointXY(113, -2), QgsPointXY(114, -2)) / 1000:.3f} km, of latitude "
          f"{da.measureLine(QgsPointXY(113, -2.5), QgsPointXY(113, -1.5)) / 1000:.3f} km")

    # against BPS: Luas Daerah menurut Kabupaten/Kota 2024, from Kepmendagri 100.1.1-6117/2022 (ledger)
    bps = {"6201": 9480.30, "6202": 15543.80, "6203": 17033.60, "6204": 6267.10, "6205": 9984.80, "6206": 3311.20,
           "6207": 7632.40, "6208": 15215.20, "6209": 20382.30, "6210": 9650.90, "6211": 9305.80, "6212": 3212.50,
           "6213": 23575.30, "6271": 2848.70}
    print(f"  BPS sum {sum(bps.values()):.2f}")
    for f in kab.getFeatures():
        ell = evaluate(kab, "$area / 1000000", f)
        b = bps[f["kab_bps"]]
        print(f"  BPS {f['kabupaten']:19s} {b:9.2f}  $area {ell:9.2f}  diff {ell - b:+8.2f} km2 ({100 * (ell / b - 1):+.3f}%)")
    tb = sum(bps.values())
    print(f"  province vs BPS: $area {total['ell']:.2f} ({100 * (total['ell'] / tb - 1):+.3f}%), 49S {total['49S']:.2f} "
          f"({100 * (total['49S'] / tb - 1):+.3f}%), 50S {total['50S']:.2f} ({100 * (total['50S'] / tb - 1):+.3f}%)")
    deg = sum(evaluate(kab, "area($geometry)", f) for f in kab.getFeatures())
    print(f"  in square degrees: {deg:.4f}")

    # the kecamatan and desa as in the file
    for name in ("kecamatan", "desa", "provinsi"):
        lay = QgsVectorLayer(f"{gpkg}|layername={name}", name, "ogr")
        print(f"{name}: {lay.featureCount()} features")

    # SiPongi: semicolons, a dot for thousands and a comma for decimals
    path = DATA / "sipongi_luas_kebakaran.csv"
    for opts in ("", "&decimalPoint=,"):
        uri = path.as_uri() + "?type=csv&delimiter=;&detectTypes=yes&geomType=none" + opts
        sp = QgsVectorLayer(uri, "sipongi", "delimitedtext")
        print(f"sipongi {opts or 'default'}: {sp.featureCount()} rows; fields " + " | ".join(f"{f.name()} {f.typeName()}" for f in sp.fields()))
    conv = "to_real(replace(replace(\"luas_ha\", '.', ''), ',', '.'))"
    sp = QgsVectorLayer(path.as_uri() + "?type=csv&delimiter=;&detectTypes=yes&geomType=none", "sipongi", "delimitedtext")
    years = {}
    prov19 = {}
    empty = 0
    for f in sp.getFeatures():
        v = evaluate(sp, conv, f)
        if v is None:
            empty += 1
            continue
        years[f["tahun"]] = years.get(f["tahun"], 0) + v
        if f["tahun"] == 2019:
            prov19[f["provinsi"]] = v
    print(f"  empty luas_ha: {empty}; national total per year:", {y: round(t, 2) for y, t in sorted(years.items())})
    print("  years by total:", [y for y, _ in sorted(years.items(), key=lambda kv: -kv[1])])
    top = sorted(prov19.items(), key=lambda kv: -kv[1])[:6]
    print("  2019 top provinces:", [(p, round(v, 2), f"{100 * v / years[2019]:.1f}%") for p, v in top])
    kt = {f["tahun"]: evaluate(sp, conv, f) for f in sp.getFeatures(QgsFeatureRequest(QgsExpression("\"provinsi\" = 'Kalimantan Tengah'")))}
    print("  Kalimantan Tengah per year:", {y: v for y, v in sorted(kt.items())})
    for t in ("to_real('9.158,45')", "to_real('913,27')", "to_real('913.27')"):
        e = QgsExpression(t)
        v = e.evaluate(QgsExpressionContext())
        print(f"  {t} -> {v!r} error {e.evalErrorString()!r}")
    # the province area in ha against the burned area
    print(f"  Kalteng burned 2019 as share of the province ($area): {100 * kt[2019] / (total['ell'] * 100):.2f}%")

    # project variables the chapter sets, used in an expression
    variables = {"season_start": "2019-07-01", "season_end": "2019-11-30", "utc_offset_h": 7}
    print("  days in season:", evaluate(kab, "day(to_date(@season_end) - to_date(@season_start)) + 1", variables=variables))


main()
app.exitQgis()
