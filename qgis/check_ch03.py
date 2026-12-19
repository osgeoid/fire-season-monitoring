"""Measure what Chapter 3 says: three sensors side by side, confidence, day and night, UTC to WIB, the same fire twice.

  python-qgis.bat qgis/check_ch03.py

Uses kalteng.gpkg as check_ch02.py leaves it (runs check_ch02 first if the hotspots are not there), adds the NOAA-20
and MODIS hotspots as Chapter 3 does, then counts with the chapter's expressions and Processing tools.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_ch02 as c2  # noqa: E402  (starts QGIS and Processing)

from qgis.core import (QgsExpression, QgsExpressionContext, QgsExpressionContextUtils, QgsFeatureRequest, QgsField,  # noqa: E402
                       QgsSpatialIndex, QgsVectorLayer)
from qgis.PyQt.QtCore import QMetaType  # noqa: E402
import processing  # noqa: E402

# the instant of the pass, in UTC: an ISO 8601 text with a Z, so QGIS does not take it for the computer's own time
UTC = ("to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || 'T'\n"
       "  || left(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':'\n"
       "  || right(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':00Z')")
DATE_WIB = "to_date(\"t_utc\" + make_interval(hours:=@utc_offset_h))"
HOUR_WIB = "hour(\"t_utc\" + make_interval(hours:=@utc_offset_h))"
# the tempting way: a local time with no zone, which the GeoPackage stores converted from the computer's zone
NAIVE = ("to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || ' ' || lpad(to_string(\"acq_time\"), 4, '0'), "
         "'yyyy-MM-dd hhmm') + make_interval(hours:=@utc_offset_h)")


def layer(name):
    lay = QgsVectorLayer(f"{c2.GPKG}|layername={name}", name, "ogr")
    return lay if lay.isValid() else None


def add_fields(lay):
    """As Chapter 3 does: t_utc, date_wib and hour_wib, real fields from the field calculator (and, on S-NPP only, the
    naive local time t_naive, to show what the GeoPackage makes of it)."""
    pr = lay.dataProvider()
    want = [("t_utc", QMetaType.Type.QDateTime), ("date_wib", QMetaType.Type.QDate), ("hour_wib", QMetaType.Type.Int)]
    if lay.name() == "hotspots_snpp":
        want.append(("t_naive", QMetaType.Type.QDateTime))
    new = [QgsField(n, t) for n, t in want if lay.fields().indexOf(n) < 0]
    if new:
        pr.addAttributes(new)
        lay.updateFields()
    lay.startEditing()
    for name, text in (("t_utc", UTC), ("date_wib", DATE_WIB), ("hour_wib", HOUR_WIB), ("t_naive", NAIVE)):
        idx = lay.fields().indexOf(name)
        if idx < 0:
            continue
        e = QgsExpression(text)
        ctx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(lay))
        e.prepare(ctx)
        for f in lay.getFeatures():
            ctx.setFeature(f)
            v = e.evaluate(ctx)
            assert not e.hasEvalError(), (text, e.evalErrorString())
            lay.changeAttributeValue(f.id(), idx, v)
        assert lay.commitChanges(), lay.commitErrors()
        lay.startEditing()
    lay.rollBack()


def main():
    c2.U = QgsExpressionContextUtils
    QgsExpressionContextUtils.setProjectVariables(c2.PROJECT, {"season_start": "2019-07-01", "season_end": "2019-11-30",
                                                               "utc_offset_h": 7})
    if layer("hotspots_snpp") is None:
        c2.main()
    kab = layer("kabupaten")
    c2.PROJECT.addMapLayer(kab)
    layers = {"snpp": layer("hotspots_snpp")}
    for key, name in (("noaa20", "firms_viirs_noaa20_2019.csv"), ("modis", "firms_modis_2019.csv")):
        raw = c2.csv_layer(name, "&spatialIndex=yes")
        raw.setSubsetString('"type" = 0')
        joined = processing.run("native:joinattributesbylocation", {
            "INPUT": raw, "PREDICATE": [5], "JOIN": kab, "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
            "DISCARD_NONMATCHING": False, "PREFIX": "", "OUTPUT": "memory:"})["OUTPUT"]
        layers[key] = c2.save(joined, f"hotspots_{key}")
        print(f"hotspots_{key}: {layers[key].featureCount()} saved (type 0)")
    for key, lay in layers.items():
        c2.PROJECT.addMapLayer(lay)
        add_fields(lay)
        f0 = next(lay.getFeatures(QgsFeatureRequest(QgsExpression("\"daynight\" = 'N'"))))
        print(f"{key}: first night row acq_date {f0['acq_date'].toString('yyyy-MM-dd')} acq_time {f0['acq_time']!r} -> t_utc "
              f"{f0['t_utc'].toString('yyyy-MM-dd hh:mm')} ({f0['t_utc'].timeSpec().name}) date_wib {f0['date_wib'].toString('yyyy-MM-dd')} "
              f"hour_wib {f0['hour_wib']}" + (f"; naive local {f0['t_naive'].toString('yyyy-MM-dd hh:mm')} ({f0['t_naive'].timeSpec().name})"
                                              if lay.fields().indexOf("t_naive") >= 0 else ""))
    import sqlite3
    con = sqlite3.connect(f"file:{c2.GPKG}?mode=ro", uri=True)
    print("  as stored in the GeoPackage:", con.execute("SELECT acq_date, acq_time, t_utc, date_wib, hour_wib, t_naive FROM hotspots_snpp "
                                                         "WHERE daynight = 'N' LIMIT 2").fetchall())
    con.close()

    inside = {}
    for key, lay in layers.items():
        rows = [f for f in lay.getFeatures(QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL')))]
        inside[key] = rows
        conf, dn, hours_utc, hours_wib, moved, area = {}, {}, {}, {}, {"D": 0, "N": 0}, []
        for f in rows:
            conf[f["confidence"] if key != "modis" else ("l" if f["confidence"] < 30 else "h" if f["confidence"] >= 80 else "n")] = \
                conf.get(f["confidence"] if key != "modis" else ("l" if f["confidence"] < 30 else "h" if f["confidence"] >= 80 else "n"), 0) + 1
            dn[f["daynight"]] = dn.get(f["daynight"], 0) + 1
            h = int(f["acq_time"]) // 100
            hours_utc[h] = hours_utc.get(h, 0) + 1
            hw = f["hour_wib"]
            hours_wib[hw] = hours_wib.get(hw, 0) + 1
            if f["date_wib"] != f["acq_date"]:
                moved[f["daynight"]] += 1
            area.append(f["scan"] * f["track"])
        area.sort()
        n = len(rows)
        print(f"{key}: {n} in Kalimantan Tengah; confidence {dict(sorted(conf.items()))}; day/night {dn}")
        print(f"   hours UTC {dict(sorted(hours_utc.items()))}")
        print(f"   hours WIB {dict(sorted(hours_wib.items()))}")
        print(f"   WIB date differs from UTC date: {moved} (of D {dn.get('D', 0)}, N {dn.get('N', 0)})")
        print(f"   pixel scan x track, km2: min {area[0]:.3f} median {area[n // 2]:.3f} mean {sum(area) / n:.3f} max {area[-1]:.3f}; "
              f"share > 2x the smallest {sum(1 for a in area if a > 2 * area[0]) / n * 100:.1f}%")
        season = sum(1 for f in rows if 7 <= f["date_wib"].month() <= 11)
        print(f"   in the season by WIB date: {season} ({100 * season / n:.1f}%)")
    if True:
        m = inside["modis"]
        raw = {}
        for f in m:
            raw[f["confidence"] // 10 * 10] = raw.get(f["confidence"] // 10 * 10, 0) + 1
        print("modis confidence by tens:", dict(sorted(raw.items())))
        e = ("CASE WHEN \"confidence\" < 30 THEN 'low' WHEN \"confidence\" < 80 THEN 'nominal' ELSE 'high' END")
        cnt = {}
        ctx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(layers["modis"]))
        ex = QgsExpression(e)
        for f in m:
            ctx.setFeature(f)
            v = ex.evaluate(ctx)
            cnt[v] = cnt.get(v, 0) + 1
        print("modis classes by CASE:", cnt)

    # the same fire seen twice: an S-NPP detection with a NOAA-20 detection within 375 m on the same WIB date and pass
    def pairs(a, b, dist):
        idx = QgsSpatialIndex()
        geo = {}
        for f in inside[b]:
            idx.addFeature(f)
            geo[f.id()] = f
        hit = 0
        for f in inside[a]:
            p = f.geometry().asPoint()
            from qgis.core import QgsRectangle
            for i in idx.intersects(QgsRectangle(p.x() - dist, p.y() - dist, p.x() + dist, p.y() + dist)):
                g = geo[i]
                if g["date_wib"] == f["date_wib"] and g["daynight"] == f["daynight"] and g.geometry().distance(f.geometry()) <= dist:
                    hit += 1
                    break
        return hit
    for a, b, d in (("snpp", "noaa20", 375), ("noaa20", "snpp", 375), ("snpp", "noaa20", 750), ("modis", "snpp", 1000), ("snpp", "modis", 1000)):
        h = pairs(a, b, d)
        print(f"same fire twice: {a} with a {b} detection within {d} m, same WIB date and pass: {h} of {len(inside[a])} = {100 * h / len(inside[a]):.1f}%")

    # Join attributes by nearest, as the chapter does it, then the filter
    r = processing.run("native:joinbynearest", {"INPUT": layers["snpp"], "INPUT_2": layers["noaa20"], "FIELDS_TO_COPY": ["date_wib", "daynight"],
                                                 "DISCARD_NONMATCHING": False, "PREFIX": "n20_", "NEIGHBORS": 1,
                                                 "MAX_DISTANCE": 375, "OUTPUT": "memory:"})
    j = r["OUTPUT"]
    sub = [f for f in j.getFeatures(QgsFeatureRequest(QgsExpression('"kabupaten" IS NOT NULL')))]
    same = sum(1 for f in sub if f["n20_date_wib"] == f["date_wib"] and f["n20_daynight"] == f["daynight"])
    near = sum(1 for f in sub if f["n20_date_wib"] is not None and str(f["n20_date_wib"]) != "NULL")
    print(f"join by nearest (1 neighbour, 375 m): rows {j.featureCount()}, in Kalteng {len(sub)}, with a neighbour {near}, "
          f"same WIB date and pass {same} = {100 * same / len(sub):.1f}%")

    # the check: hotspots per sensor and per day, by Statistics by categories and by a virtual layer
    for key, lay in layers.items():
        sel = processing.run("native:extractbyexpression", {"INPUT": lay, "EXPRESSION": '"kabupaten" IS NOT NULL',
                                                            "OUTPUT": "memory:"})["OUTPUT"]
        r = processing.run("qgis:statisticsbycategories", {"INPUT": sel, "VALUES_FIELD_NAME": None,
                                                            "CATEGORIES_FIELD_NAME": ["date_wib"], "OUTPUT": "memory:"})
        st = r["OUTPUT"]
        counts = sorted(((f["date_wib"], f["count"]) for f in st.getFeatures()), key=lambda kv: -kv[1])
        print(f"statistics by categories, {key} in Kalteng: {st.featureCount()} days, sum {sum(c for _, c in counts)}, "
              f"top {[(str(d), c) for d, c in counts[:3]]}; fields {[f.name() for f in st.fields()]}")
    q = ("SELECT date_wib, count(*) AS n FROM hotspots_snpp WHERE kabupaten IS NOT NULL GROUP BY date_wib ORDER BY n DESC")
    vl = QgsVectorLayer(f"?query={q}", "per_day", "virtual")
    rows = [(f["date_wib"], f["n"]) for f in vl.getFeatures()]
    print(f"virtual layer per WIB day, S-NPP in Kalteng: {len(rows)} days, sum {sum(n for _, n in rows)}, top {[(str(d), n) for d, n in rows[:5]]}")
    q2 = ("SELECT 'snpp' AS sensor, count(*) AS n FROM hotspots_snpp WHERE kabupaten IS NOT NULL UNION ALL "
          "SELECT 'noaa20', count(*) FROM hotspots_noaa20 WHERE kabupaten IS NOT NULL UNION ALL "
          "SELECT 'modis', count(*) FROM hotspots_modis WHERE kabupaten IS NOT NULL")
    vl2 = QgsVectorLayer(f"?query={q2}", "per_sensor", "virtual")
    print("virtual layer per sensor:", [(f["sensor"], f["n"]) for f in vl2.getFeatures()])
    # per day by python, WIB and UTC
    for key in layers:
        wib, utc = {}, {}
        for f in inside[key]:
            wib[f["date_wib"].toString("yyyy-MM-dd")] = wib.get(f["date_wib"].toString("yyyy-MM-dd"), 0) + 1
            utc[f["acq_date"].toString("yyyy-MM-dd")] = utc.get(f["acq_date"].toString("yyyy-MM-dd"), 0) + 1
        tw, tu = max(wib.items(), key=lambda kv: kv[1]), max(utc.items(), key=lambda kv: kv[1])
        print(f"{key}: days with detections WIB {len(wib)}, UTC {len(utc)}; busiest WIB {tw}, busiest UTC {tu}; "
              f"days whose count differs between WIB and UTC dates {sum(1 for d in set(wib) | set(utc) if wib.get(d, 0) != utc.get(d, 0))}")
    print(f"size of kalteng.gpkg: {c2.GPKG.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
    c2.app.exitQgis()
