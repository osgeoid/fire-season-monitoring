"""Chapter 5, section 1: does Merge vector layers keep every point when its inputs are GeoPackage layers with their
own fid, and the output is written into the GeoPackage? Tries the routes a reader might take.
Run with: python-qgis.bat -u qgis/check_ch05_merge.py      (needs FIRE_WORK with the GeoPackage of qgis/check_ch03.py)
"""
import os
import sys
import tempfile
from pathlib import Path

from qgis.core import QgsApplication, QgsVectorLayer

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
import processing  # noqa: E402
from processing.core.Processing import Processing  # noqa: E402
Processing.initialize()

WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = (WORK / "kalteng.gpkg").as_posix()


def layer(name):
    lay = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    assert lay.isValid(), name
    return lay


def n(lay):
    return sum(1 for _ in lay.getFeatures())


a, b = layer("hotspots_snpp"), layer("hotspots_noaa20")
print("inputs:", n(a), n(b), "sum", n(a) + n(b))

out = processing.run("native:mergevectorlayers", {"LAYERS": [a, b], "CRS": "EPSG:9489",
                                                  "OUTPUT": f"ogr:dbname='{GPKG}' table=\"viirs_merge_a\" (geom)"})["OUTPUT"]
print("A, merged straight into the GeoPackage:", n(QgsVectorLayer(out, "a", "ogr")))

mem = processing.run("native:mergevectorlayers", {"LAYERS": [a, b], "CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
fids = [f["fid"] for f in mem.getFeatures()]
print("B, merged to a temporary layer:", mem.featureCount(), "; fid values", len(fids), "distinct", len(set(fids)))

dropped = processing.run("native:deletecolumn", {"INPUT": mem, "COLUMN": ["fid"], "OUTPUT": "memory:"})["OUTPUT"]
out = processing.run("native:extractbyexpression", {"INPUT": dropped, "EXPRESSION": "true",
                                                    "OUTPUT": f"ogr:dbname='{GPKG}' table=\"viirs_merge_c\" (geom)"})["OUTPUT"]
print("C, temporary merge, fid dropped, then into the GeoPackage:", n(QgsVectorLayer(out, "c", "ogr")))

try:
    out = processing.run("native:extractbyexpression", {"INPUT": mem, "EXPRESSION": "true",
                                                        "OUTPUT": f"ogr:dbname='{GPKG}' table=\"viirs_merge_d\" (geom)"})["OUTPUT"]
    print("D, temporary merge with fid, then into the GeoPackage:", n(QgsVectorLayer(out, "d", "ogr")))
except Exception as e:
    print("D, temporary merge with fid, then into the GeoPackage: fails:", str(e).splitlines()[-1][:160])

shp = Path(tempfile.mkdtemp()) / "viirs.gpkg"
out = processing.run("native:mergevectorlayers", {"LAYERS": [a, b], "CRS": "EPSG:9489", "OUTPUT": str(shp)})["OUTPUT"]
print("E, merged into a new GeoPackage file:", n(QgsVectorLayer(out, "e", "ogr")))

s_a = processing.run("native:extractbyexpression", {"INPUT": a, "EXPRESSION": '"kabupaten" IS NOT NULL', "OUTPUT": "memory:"})["OUTPUT"]
s_b = processing.run("native:extractbyexpression", {"INPUT": b, "EXPRESSION": '"kabupaten" IS NOT NULL', "OUTPUT": "memory:"})["OUTPUT"]
out = processing.run("native:mergevectorlayers", {"LAYERS": [s_a, s_b], "CRS": "EPSG:9489",
                                                  "OUTPUT": f"ogr:dbname='{GPKG}' table=\"viirs_merge_f\" (geom)"})["OUTPUT"]
print("F, province extracts (temporary) merged into the GeoPackage:", n(QgsVectorLayer(out, "f", "ogr")), "of", n(s_a) + n(s_b))
