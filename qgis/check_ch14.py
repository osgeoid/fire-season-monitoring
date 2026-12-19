"""Measure what Chapter 14 says about running without the window.

1. qgis_process: version, how long a call takes to start, a script path with backslashes, JSON on standard input,
   an export that finds no atlas features (exit code and log).
2. prepare_firms.py on the 2019 NOAA-20 archive file against hotspots_noaa20 of Chapter 3.
3. The day the scheduled task ran (FIRE_DAILY/today, 2019-09-14) against the same algorithm run here, as the
   Processing dialog runs it.
4. The live files: columns against the archive files.

Plain Python with PyQGIS: python-qgis.bat -u qgis/check_ch14.py. Needs FIRE_WORK (kalteng.gpkg of Chapter 3) and
FIRE_DAILY (the folder of qgis/daily.py, after a run for 2019-09-14).
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsFeatureRequest, QgsProcessingContext, QgsProcessingFeedback,
                       QgsProcessingOutputLayerDefinition, QgsProject, QgsRasterLayer, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
HERE = Path(sys.argv[0]).resolve().parent
sys.path.insert(0, str(HERE))
from fire_season_script import FireSeason  # noqa: E402
from prepare_firms import PrepareFirms  # noqa: E402

ROOT = HERE.parent
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
DAILY = Path(os.environ["FIRE_DAILY"])
LIVE = Path(os.environ.get("FIRE_LIVE", DAILY / "firms"))
OUT = WORK / "ch14"
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.*"):
    f.unlink()
QP = os.environ.get("QGIS_PROCESS", r"C:\Users\benny\AppData\Local\Programs\OSGeo4W\bin\qgis_process-qgis.bat")
P = QgsProject.instance()


def qp(*args, stdin=None):
    t = time.perf_counter()
    p = subprocess.run([QP, *args], input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace")
    err = [l for l in p.stderr.splitlines() if l.strip() and "QStandardPaths" not in l and not l.startswith("Warning")]
    return p.returncode, time.perf_counter() - t, p.stdout, err


# --- 1. qgis_process ----------------------------------------------------------------------------------------------
code, took, out, err = qp("--version")
print(f"qgis_process --version: exit {code}, {took:.1f} s; {out.splitlines()[0] if out else err[:1]}")
code, took, out, err = qp("list")
n_alg = sum(1 for l in out.splitlines() if l.startswith("\t"))
print(f"qgis_process list: exit {code}, {took:.1f} s, {n_alg} algorithm lines")
for path in (str(HERE / "fire_season_script.py"), (HERE / "fire_season_script.py").as_posix(),
             str(HERE / "prepare_firms.py")):
    code, took, out, err = qp("help", path)
    print(f"qgis_process help {path!r}: exit {code}, {took:.1f} s; first line {(out.splitlines() or err or [''])[0][:80]!r}"
          f"{'; stderr ' + err[0][:100] if err else ''}")
code, took, out, err = qp("run", "native:atlaslayouttopdf", "-", stdin=json.dumps({
    "project_path": (DAILY / "bulletin.qgz").as_posix(),
    "inputs": {"LAYOUT": "Daily bulletin", "FILTER_EXPRESSION": "\"date_wib\" = to_date('2019-01-01')",
               "COVERAGE_LAYER": "per_day", "OUTPUT": (OUT / "none.pdf").as_posix()}}))
res = json.loads(out[out.find("{"):]) if "{" in out else {}
print(f"export with no matching day: exit {code}, {took:.1f} s, log {res.get('log')}, results {res.get('results')}, "
      f"file written {(OUT / 'none.pdf').exists()}")
code, took, out, err = qp("run", "native:atlaslayouttopdf", "-", stdin=json.dumps({
    "project_path": (DAILY / "bulletin.qgz").as_posix(),
    "inputs": {"LAYOUT": "Daily bulletin", "FILTER_EXPRESSION": "\"date_wib\" = to_date('2019-09-14')",
               "OUTPUT": (OUT / "nocoverage.pdf").as_posix(), "DPI": 50}}))
res = json.loads(out[out.find("{"):]) if "{" in out else {}
print(f"export with a filter but no COVERAGE_LAYER: exit {code}, {took:.1f} s, log {res.get('log')}")

# --- 2. prepare_firms.py on the 2019 archive file -----------------------------------------------------------------
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
P.addMapLayer(kab)
ctx = QgsProcessingContext()
ctx.setProject(P)
fb = QgsProcessingFeedback()
gpkg = OUT / "season_2019.gpkg"
t = time.perf_counter()
r = processing.run(PrepareFirms(), {"csv": str(DATA / "firms_viirs_noaa20_2019.csv"), "area": kab, "utc_offset_h": 7,
                                    "season_gpkg": str(gpkg), "layer_name": "detections"}, context=ctx, feedback=fb)
print(f"prepare_firms on firms_viirs_noaa20_2019.csv: {time.perf_counter() - t:.1f} s; {r}")
r2 = processing.run(PrepareFirms(), {"csv": str(DATA / "firms_viirs_noaa20_2019.csv"), "area": kab, "utc_offset_h": 7,
                                     "season_gpkg": str(gpkg), "layer_name": "detections"}, context=ctx, feedback=fb)
print(f"  the same file again: {r2}")
mine = QgsVectorLayer(f"{gpkg.as_posix()}|layername=detections", "mine", "ogr")
ch3 = QgsVectorLayer(f"{(WORK / 'kalteng.gpkg').as_posix()}|layername=hotspots_noaa20", "ch3", "ogr")
ch3_in = [f for f in ch3.getFeatures(QgsFeatureRequest().setFilterExpression('"kabupaten" IS NOT NULL'))]
types = {}
for f in mine.getFeatures():
    types[f["type"]] = types.get(f["type"], 0) + 1
print(f"  prepared: {mine.featureCount()} detections, by type {dict(sorted(types.items()))}; Chapter 3 (type 0, "
      f"in a kabupaten): {len(ch3_in)}")


def rowkey(f):
    return (f["t_utc"].toString("yyyy-MM-ddThh:mm"), f["date_wib"].toString("yyyy-MM-dd"), f["hour_wib"],
            f["kabupaten"], round(f["latitude"], 5), round(f["longitude"], 5))


a = sorted(rowkey(f) for f in mine.getFeatures(QgsFeatureRequest().setFilterExpression('"type" = 0')))
b = sorted(rowkey(f) for f in ch3_in)
print(f"  type 0 rows (t_utc, date_wib, hour_wib, kabupaten, lat, lon): {len(a)} and {len(b)}, identical {a == b}")

# --- 3. the scheduled day against the dialog ------------------------------------------------------------------------
today = DAILY / "today"
work = WORK / "kalteng.gpkg"
snpp = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_snpp", "s", "ogr")
noaa = QgsVectorLayer(f"{work.as_posix()}|layername=hotspots_noaa20", "n", "ogr")
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")
params = {"detections": [snpp, noaa], "area": kab, "season_start": "2019-07-01", "season_end": "2019-09-14", "peat": peat}
for k in ("fire_events", "events_on_peat", "events_off_peat", "detections_with_peat"):
    params[k] = QgsProcessingOutputLayerDefinition(str(OUT / f"{k}.gpkg"))
t = time.perf_counter()
res = processing.run(FireSeason(), params, context=ctx, feedback=fb)
print(f"fire season to 2019-09-14, in this process: {time.perf_counter() - t:.1f} s")
keys = ["event", "n", "t_start", "t_end", "first_day", "last_day", "days", "kabupaten", "n_kab"]
for mine_p, theirs, flds in ((res["fire_events"], today / "fire_events.gpkg", keys),
                             (res["events_on_peat"], today / "events_on_peat.gpkg", keys + ["peat_mean"]),
                             (res["events_off_peat"], today / "events_off_peat.gpkg", keys + ["peat_mean"]),
                             (res["detections_with_peat"], today / "detections.gpkg", ["t_utc", "CLUSTER_ID", "peat_1"])):
    la, lb = QgsVectorLayer(str(mine_p), "a", "ogr"), QgsVectorLayer(str(theirs), "b", "ogr")
    ra = sorted(tuple(str(f[k]) for k in flds) for f in la.getFeatures())
    rb = sorted(tuple(str(f[k]) for k in flds) for f in lb.getFeatures())
    print(f"  {theirs.name} (scheduled) vs here: {len(rb)} and {len(ra)} rows, identical {ra == rb}")

# --- 4. live files against the archive ------------------------------------------------------------------------------
arch = next(csv.reader(open(DATA / "firms_viirs_noaa20_2019.csv", encoding="utf-8")))
for f in sorted(LIVE.glob("*.csv")):
    rows = list(csv.DictReader(open(f, encoding="utf-8")))
    head = list(rows[0].keys()) if rows else []
    conf = {}
    for x in rows:
        conf[x["confidence"]] = conf.get(x["confidence"], 0) + 1
    print(f"{f.name}: {len(rows)} rows; columns not in the archive {[c for c in head if c not in arch]}, archive columns "
          f"missing {[c for c in arch if c not in head]}; acq_time {rows[0]['acq_time']!r}; version {rows[0]['version']!r}; "
          f"confidence {conf}")
print(f"archive confidence values: {sorted({x['confidence'] for x in csv.DictReader(open(DATA / 'firms_viirs_noaa20_2019.csv', encoding='utf-8'))})}")
