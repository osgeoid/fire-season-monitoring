"""Measure what Chapter 13 says: Python console jobs a model cannot do, and the Processing script
qgis/fire_season_script.py against the model fire_season of Chapter 12.

1. The console: detections per day with a Counter, the same count as an aggregate expression.
2. The console: ST-DBSCAN over a grid of distances and time windows (a model iterates over features, not values).
3. The script on the province: the same events, peat and splits as the model (needs FIRE_WORK/ch12 from check_ch12).
4. The script with no detections: the warning, and no outputs.
5. Cancelling: the script stops between steps.

Needs hotspots_snpp, hotspots_noaa20 and viirs_test (= viirs_season of Chapter 5) in FIRE_WORK/kalteng.gpkg.
Run with: python-qgis.bat -u qgis/check_ch13.py
"""
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from qgis.core import (QgsApplication, QgsExpression, QgsExpressionContext, QgsExpressionContextUtils,
                       QgsProcessingContext, QgsProcessingFeedback, QgsProcessingOutputLayerDefinition, QgsProject,
                       QgsRasterLayer, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
HERE = Path(os.environ.get("CHECK_HERE", Path(sys.argv[0]).resolve().parent))
sys.path.insert(0, str(HERE))
from fire_season_script import FireSeason  # noqa: E402

ROOT = HERE.parent
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = WORK / "kalteng.gpkg"
OUT = WORK / "ch13"
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.*"):
    f.unlink()
P = QgsProject.instance()


def lay(name):
    return QgsVectorLayer(f"{GPKG.as_posix()}|layername={name}", name, "ogr")


class Log(QgsProcessingFeedback):
    def __init__(self, cancel_at=None):
        super().__init__()
        self.lines, self.progress, self.cancel_at = [], [], cancel_at
        # setProgress is not virtual from Python: listen to the signal instead
        self.progressChanged.connect(self._progress)

    def pushInfo(self, info):
        self.lines.append(("info", info))

    def pushWarning(self, warning):
        self.lines.append(("warning", warning))

    def reportError(self, error, fatalError=False):
        self.lines.append(("error", error))

    def _progress(self, p):
        self.progress.append(p)
        if self.cancel_at is not None and p >= self.cancel_at:
            self.cancel()


season = lay("viirs_test")
season.setName("viirs_season")
P.addMapLayer(season)
print(f"viirs_season: {season.featureCount()} detections")

# --- 1. Detections per day, in the console ---------------------------------------------------------------------
t = time.perf_counter()
per_day = Counter(f["date_wib"].toString("yyyy-MM-dd") for f in season.getFeatures())
took = time.perf_counter() - t
print(f"Counter over date_wib: {len(per_day)} days in {took:.1f} s; top 5 {per_day.most_common(5)}; "
      f"days with none: {153 - len(per_day)}")
e = QgsExpression("aggregate('viirs_season', 'count', \"fid\", filter:=\"date_wib\" = to_date('2019-09-14'))")
ctx = QgsExpressionContext(QgsExpressionContextUtils.globalProjectLayerScopes(season))
print(f"aggregate() for 2019-09-14: {e.evaluate(ctx)}; Counter: {per_day['2019-09-14']}")

# --- 2. A grid of settings, in the console ---------------------------------------------------------------------
print("ST-DBSCAN over distance x time window (events, detections in events, noise, seconds):")
grid = {}
for eps in (500, 750, 1000):
    for hours in (24, 48, 72):
        t = time.perf_counter()
        r = processing.run("native:stdbscanclustering", {
            "INPUT": season, "DATETIME_FIELD": "t_utc", "MIN_SIZE": 5, "EPS": eps, "EPS2": hours * 3600000,
            "DBSCAN*": False, "FIELD_NAME": "CLUSTER_ID", "SIZE_FIELD_NAME": "CLUSTER_SIZE", "OUTPUT": "memory:"})
        ids = [f["CLUSTER_ID"] for f in r["OUTPUT"].getFeatures()]
        events = len({i for i in ids if i is not None and str(i) != "NULL"})
        noise = sum(1 for i in ids if i is None or str(i) == "NULL")
        grid[(eps, hours)] = (events, len(ids) - noise, noise, time.perf_counter() - t)
        print(f"  {eps} m, {hours} h: {events} events, {len(ids) - noise} in events, {noise} noise, "
              f"{time.perf_counter() - t:.1f} s; NUM_CLUSTERS output {r.get('NUM_CLUSTERS')}")

# --- 3. The script on the province -----------------------------------------------------------------------------
snpp, noaa = lay("hotspots_snpp"), lay("hotspots_noaa20")
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")
for l in (snpp, noaa, kab, peat):
    P.addMapLayer(l)


def run_script(start="2019-07-01", end="2019-11-30", tag="province", cancel_at=None, layers=None):
    fb = Log(cancel_at)
    c = QgsProcessingContext()
    c.setProject(P)
    params = {"detections": layers or [snpp, noaa], "area": kab, "season_start": start, "season_end": end,
              "peat": peat}
    for k in ("fire_events", "events_on_peat", "events_off_peat", "detections_with_peat"):
        params[k] = QgsProcessingOutputLayerDefinition(str(OUT / f"{k}_{tag}.gpkg"))
    t = time.perf_counter()
    try:
        res = processing.run(FireSeason(), params, context=c, feedback=fb)
    except Exception as ex:  # noqa: BLE001
        res = {"error": str(ex)}
    return res, time.perf_counter() - t, fb


def count(path):
    p = Path(str(path)) if path else None
    return QgsVectorLayer(str(p), "x", "ogr").featureCount() if p and p.exists() else None


res, took, fb = run_script()
print(f"script on the province: {took:.1f} s; outputs {sorted(res)}")
for k in ("fire_events", "detections_with_peat", "events_on_peat", "events_off_peat"):
    print(f"  {k}: {count(res.get(k))}")
for lvl, msg in fb.lines:
    if lvl != "info" or "detections between" in msg or "fire events" in msg:
        print(f"  [{lvl}] {msg[:200]}")
print(f"  progress reported {len(fb.progress)} times, last {fb.progress[-1] if fb.progress else None}")
det = QgsVectorLayer(str(res["detections_with_peat"]), "d", "ogr")
print(f"  detections on peat (peat_1 = 1): {sum(1 for f in det.getFeatures() if f['peat_1'] == 1)}")

M = WORK / "ch12"


def rows(path, fields):
    lyr = QgsVectorLayer(str(path), "x", "ogr")
    return sorted(tuple(str(f[k]) for k in fields) for f in lyr.getFeatures())


keys = ["event", "n", "t_start", "t_end", "first_day", "last_day", "days", "kabupaten", "n_kab"]
for mine, theirs, flds in ((res["fire_events"], M / "events_province.gpkg", keys),
                           (res["events_on_peat"], M / "on_peat_province.gpkg", keys + ["peat_mean"]),
                           (res["events_off_peat"], M / "off_peat_province.gpkg", keys + ["peat_mean"])):
    a, b = rows(mine, flds), rows(theirs, flds)
    print(f"  {Path(str(mine)).name} vs model {theirs.name}: {len(a)} and {len(b)} rows, identical {a == b}")
ga = {f["event"]: f.geometry().asWkt(3) for f in QgsVectorLayer(str(res["fire_events"]), "a", "ogr").getFeatures()}
gb = {f["event"]: f.geometry().asWkt(3) for f in QgsVectorLayer(str(M / "events_province.gpkg"), "b", "ogr").getFeatures()}
print(f"  event outlines equal to 3 decimals: {sum(1 for k in ga if ga[k] == gb.get(k))} of {len(ga)}")
da = rows(res["detections_with_peat"], ["t_utc", "CLUSTER_ID", "peat_1"])
db = rows(M / "detections_province.gpkg", ["t_utc", "CLUSTER_ID", "peat_1"])
print(f"  detections with peat vs model: {len(da)} and {len(db)}, identical (t_utc, CLUSTER_ID, peat_1) {da == db}")

# --- 4. No detections --------------------------------------------------------------------------------------------
res0, took0, fb0 = run_script("2019-01-01", "2019-01-02", "empty")
print(f"script, 2019-01-01 to 2019-01-02: {took0:.1f} s; outputs {sorted(res0)}")
for lvl, msg in fb0.lines:
    print(f"  [{lvl}] {msg[:200]}")

# --- 5. Cancel -----------------------------------------------------------------------------------------------------
resc, tookc, fbc = run_script(tag="cancel", cancel_at=40)
print(f"script cancelled at 40%: {tookc:.1f} s; outputs {sorted(resc)}; last progress {fbc.progress[-1] if fbc.progress else None}; "
      f"files written: {sorted(p.name for p in OUT.glob('*_cancel.gpkg'))}")

# --- the script as the Toolbox sees it ---------------------------------------------------------------------------
alg = FireSeason()
alg.initAlgorithm()
print("parameters: " + "; ".join(f"{p.name()} '{p.description()}' {type(p).__name__}"
                                  f"{' advanced' if p.flags() & p.Flag.FlagAdvanced else ''}" for p in alg.parameterDefinitions()))
