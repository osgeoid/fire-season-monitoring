"""Chapter 10, section 6: the dasarian sums per kabupaten from the CSV of Export time series values, by the route the
chapter gives (Delimited text without geometry, Field Calculator, Statistics by categories), against
qgis/check_ch10.py, which reads the rain from the mesh in Python.

Needs work2/ch10/rain_points.csv from qgis/check_ch10.py. Run with: python-qgis.bat -u qgis/check_ch10_csv.py
"""
import os
import sys
import tempfile
from pathlib import Path

from qgis.core import QgsApplication, QgsVectorLayer

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
CSV = WORK / "ch10" / "rain_points.csv"
uri = f"file:///{CSV.as_posix()}?delimiter=,&detectTypes=yes&geomType=none"
t = QgsVectorLayer(uri, "rain_points", "delimitedtext")
print(f"CSV as a table: valid {t.isValid()}, {t.featureCount()} rows, fields "
      f"{[(f.name(), f.typeName()) for f in t.fields()]}")
DAS = ("format_date(to_datetime(\"time\"), 'MM') || ' ' || CASE WHEN day(to_datetime(\"time\")) <= 10 THEN 'I' "
       "WHEN day(to_datetime(\"time\")) <= 20 THEN 'II' ELSE 'III' END")
print("dasarian expression:", DAS)
d = processing.run("native:fieldcalculator", {"INPUT": t, "FIELD_NAME": "dasarian", "FIELD_TYPE": 2, "FIELD_LENGTH": 8,
                                              "FIELD_PRECISION": 0, "FORMULA": DAS, "OUTPUT": "memory:"})["OUTPUT"]
grp = [f.name() for f in t.fields()][-1]
st = processing.run("qgis:statisticsbycategories", {"INPUT": d, "VALUES_FIELD_NAME": grp,
                                                    "CATEGORIES_FIELD_NAME": ["fid", "dasarian"], "OUTPUT": "memory:"})["OUTPUT"]
print(f"Statistics by categories: {st.featureCount()} rows, fields {st.fields().names()}")
rows = {}
for f in st.getFeatures():
    rows.setdefault(int(f["fid"]), {})[f["dasarian"]] = f["sum"]
ORDER = [f"{m:02d} {p}" for m in range(7, 12) for p in ("I", "II", "III")]
for fid in sorted(rows):
    sums = [rows[fid][k] for k in ORDER]
    onset = next((ORDER[i] for i in range(len(ORDER) - 2) if all(x >= 50 for x in sums[i:i + 3])), "none")
    print(f"point fid {fid}: Jul-Nov {sum(sums):.0f} mm; dasarian < 50 mm {sum(1 for x in sums if x < 50)}; "
          f"onset {onset}; {' '.join(f'{x:.1f}' for x in sums)}")
