"""Chapter 5 (and 13): the unit of ST-DBSCAN's time window when the algorithm is run from Python.

Three points 1 m apart in EPSG:9489, at 00:00, 01:00 and 06:00 the next day (30 hours) UTC, clustered with
minimum size 2 and distance 10 m. The dialog shows EPS2 in hours; processing.run takes the number in milliseconds.
Run with: python-qgis.bat qgis/check_ch05_eps2.py     Result of 2026-12-19 in ledger L29.
"""
import sys
from pathlib import Path

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsPointXY, QgsVectorLayer
from qgis.PyQt.QtCore import QDate, QDateTime, Qt, QTime

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402
Processing.initialize()

m = QgsVectorLayer("Point?crs=EPSG:9489&field=t:datetime", "m", "memory")
for i, h in enumerate((0, 1, 30)):
    f = QgsFeature(m.fields())
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(500000 + i, 9800000)))
    f.setAttributes([QDateTime(QDate(2019, 9, 1), QTime(0, 0), Qt.TimeSpec.UTC).addSecs(h * 3600)])
    m.dataProvider().addFeature(f)
for eps2 in (1, 30, 3599999, 3600000, 108000000):
    out = processing.run("native:stdbscanclustering", {"INPUT": m, "DATETIME_FIELD": "t", "MIN_SIZE": 2, "EPS": 10,
                                                       "EPS2": eps2, "DBSCAN*": False, "FIELD_NAME": "C",
                                                       "SIZE_FIELD_NAME": "S", "OUTPUT": "memory:"})["OUTPUT"]
    print("EPS2", eps2, "-> clusters of the three points:", [f["C"] for f in out.getFeatures()])
