"""Chapter 3, the time-zone trap: one night pass (acq_date 2019-03-24, acq_time 1756 UTC) given WIB fields two ways on a
GeoPackage layer through the edit buffer, as the field calculator does, then read back.

  t_naive: the local text '2019-03-24 1756' made a datetime, plus 7 hours. Has no zone, so the GeoPackage driver
           takes it for the computer's own time and stores it converted to UTC.
  t_utc:   the ISO text '2019-03-24T17:56:00Z'. Has a zone, so it is stored as it is, on every computer.

Run once per computer time zone; the TZ variable stands in for the Windows setting:
  set TZ=UTC
  python-qgis.bat qgis/check_ch03_tz.py <folder for the test GeoPackage>
Results of 2026-12-19 are in ledger L25.
"""
import sys
import os
import sqlite3
from qgis.core import (QgsApplication, QgsCoordinateTransformContext, QgsExpression, QgsExpressionContext,
                       QgsExpressionContextUtils, QgsFeature, QgsField, QgsGeometry, QgsPointXY, QgsVectorFileWriter,
                       QgsVectorLayer)
from qgis.PyQt.QtCore import QMetaType, QDateTime
app = QgsApplication([], False); app.initQgis()
d = sys.argv[1]; os.makedirs(d, exist_ok=True)
p = d + "/t.gpkg"
if os.path.exists(p): os.remove(p)
m = QgsVectorLayer("Point?crs=EPSG:4326&field=acq_date:date&field=acq_time:integer", "m", "memory")
f = QgsFeature(m.fields()); f.setAttributes([QgsExpression("to_date('2019-03-24')").evaluate(QgsExpressionContext()), 1756])
f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(113, -2))); m.dataProvider().addFeature(f)
o = QgsVectorFileWriter.SaveVectorOptions(); o.driverName = "GPKG"; o.layerName = "h"
QgsVectorFileWriter.writeAsVectorFormatV3(m, p, QgsCoordinateTransformContext(), o)
g = QgsVectorLayer(p + "|layername=h", "h", "ogr")
NAIVE = "to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || ' ' || lpad(to_string(\"acq_time\"), 4, '0'), 'yyyy-MM-dd hhmm') + make_interval(hours:=7)"
UTC = "to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || 'T' || left(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':' || right(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':00Z')"
fields = [("t_naive", NAIVE, QMetaType.Type.QDateTime), ("t_utc", UTC, QMetaType.Type.QDateTime),
          ("date_naive", f"to_date({NAIVE})", QMetaType.Type.QDate), ("date_wib", f"to_date({UTC} + make_interval(hours:=7))", QMetaType.Type.QDate),
          ("hour_wib", f"hour({UTC} + make_interval(hours:=7))", QMetaType.Type.Int)]
g.dataProvider().addAttributes([QgsField(n, t) for n, _, t in fields]); g.updateFields()
g.startEditing()
for n, ex, _ in fields:
    c = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(g)); r = next(g.getFeatures()); c.setFeature(r)
    g.changeAttributeValue(r.id(), g.fields().indexOf(n), QgsExpression(ex).evaluate(c))
g.commitChanges()
r = next(g.getFeatures())
c = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(g)); c.setFeature(r)
print("zone", QDateTime.currentDateTime().offsetFromUtc() / 3600, "h")
print(" stored:", sqlite3.connect(p).execute("select t_naive, t_utc, date_naive, date_wib, hour_wib from h").fetchall())
print(" read back: to_date(t_naive)", QgsExpression('to_date("t_naive")').evaluate(c), "hour(t_naive)", QgsExpression('hour("t_naive")').evaluate(c))
