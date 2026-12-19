"""Chapter 3: how many S-NPP detections in the province have a NOAA-20 detection within 375 m on the same WIB date and
pass, by a virtual-layer join (the route the chapter shows after Join attributes by nearest).

Needs the GeoPackage that qgis/check_ch03.py leaves in FIRE_WORK (default: <temp>/fire-season-monitoring).
Run with: python-qgis.bat -u qgis/check_ch03_pairs.py
Result of 2026-12-19 in ledger L25.
"""
import os
import tempfile
import time
from pathlib import Path

from qgis.core import QgsApplication, QgsProject, QgsVectorLayer

app = QgsApplication([], False)
app.initQgis()
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
G = (WORK / "kalteng.gpkg").as_posix()
P = QgsProject.instance()
for name in ("hotspots_snpp", "hotspots_noaa20"):
    P.addMapLayer(QgsVectorLayer(f"{G}|layername={name}", name, "ogr"))
Q = ("SELECT count(DISTINCT a.fid) AS n FROM hotspots_snpp AS a JOIN hotspots_noaa20 AS b "
     "ON b._search_frame_ = ST_Expand(a.geometry, 375) AND a.date_wib = b.date_wib AND a.daynight = b.daynight "
     "AND ST_Distance(a.geometry, b.geometry) <= 375 WHERE a.kabupaten IS NOT NULL")
t = time.perf_counter()
vl = QgsVectorLayer(f"?query={Q}", "pairs", "virtual")
print("S-NPP detections in the province with a NOAA-20 detection within 375 m, same WIB date and pass:",
      vl.isValid(), [f.attributes() for f in vl.getFeatures()], f"({time.perf_counter() - t:.1f} s)")
