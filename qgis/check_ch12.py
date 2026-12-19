"""Measure what Chapter 12 says: the two models of qgis/model_ch12.py give Part II's numbers, the branch decides, and
iterating over the kabupaten changes the events.

1. Save fire_events.model3 and fire_season.model3 in a models folder, register them, list their inputs and outputs.
2. fire_events alone on the merged detections: Duration input against a plain Number input (ledger L29).
3. fire_season on the province: events, detections on peat, events on and off peat, against Chapters 5-7.
4. The branch: a season with no detections.
5. Iterate over features: the area run once per kabupaten.

Needs hotspots_snpp and hotspots_noaa20 in FIRE_WORK/kalteng.gpkg (qgis/check_ch03.py).
Run with: python-qgis.bat -u qgis/check_ch12.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsProcessingModelAlgorithm, QgsProcessingContext, QgsProcessingFeedback, QgsProcessingOutputLayerDefinition,
                       QgsProject, QgsRasterLayer, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
import model_ch12 as mc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = WORK / "kalteng.gpkg"
OUT = WORK / "ch12"
MODELS = OUT / "models"
MODELS.mkdir(parents=True, exist_ok=True)
for f in list(OUT.glob("*.*")) + list(MODELS.glob("*")):
    f.unlink()
P = QgsProject.instance()


class Log(QgsProcessingFeedback):
    def __init__(self):
        super().__init__()
        self.lines = []

    def reportError(self, error, fatalError=False):
        self.lines.append(("error", error))

    def pushWarning(self, warning):
        self.lines.append(("warning", warning))

    def pushInfo(self, info):
        self.lines.append(("info", info))


def lay(name):
    return QgsVectorLayer(f"{GPKG.as_posix()}|layername={name}", name, "ogr")


# --- 1. Register --------------------------------------------------------------------------------------------------
# Headless there is no Processing settings page, so the models folder cannot be set (the MODELS_FOLDER setting is
# registered by the Processing plugin of the QGIS window). Load the saved files and add them to the model provider.
prov = QgsApplication.processingRegistry().providerById("model")
# the inner model as Chapter 12 builds it, without the step that Chapter 17 adds (check_ch17_model.py)
for build, name in ((lambda: mc.build_inner(safe_hull=False), "fire_events"), (mc.build_outer, "fire_season")):
    assert build().toFile(str(MODELS / f"{name}.model3"))
    loaded = QgsProcessingModelAlgorithm()
    assert loaded.fromFile(str(MODELS / f"{name}.model3"))
    prov.addAlgorithm(loaded)
    print(f"model:{name} registered: {QgsApplication.processingRegistry().algorithmById(f'model:{name}') is not None}")
for mid in ("model:fire_events", "model:fire_season"):
    a = QgsApplication.processingRegistry().algorithmById(mid)
    print(f"{mid}: '{a.displayName()}' group '{a.group()}', {len(a.childAlgorithms())} steps; inputs "
          f"{[(p.name(), p.description(), p.type()) for p in a.parameterDefinitions() if not p.isDestination()]}; "
          f"outputs {[(p.name(), p.description()) for p in a.destinationParameterDefinitions()]}")
    ok, errs = a.validate() if hasattr(a, "validate") else (True, [])
    print(f"  validate: {ok} {errs}")
    print(f"  file {(MODELS / (mid.split(':')[1] + '.model3')).stat().st_size:,} bytes")

snpp, noaa = lay("hotspots_snpp"), lay("hotspots_noaa20")
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")
for l in (snpp, noaa, kab, peat):
    P.addMapLayer(l)
print(f"inputs: hotspots_snpp {snpp.featureCount()}, hotspots_noaa20 {noaa.featureCount()}, kabupaten {kab.featureCount()}")

# --- 3. The outer model on the province --------------------------------------------------------------------------
def run_outer(area, start="2019-07-01", end="2019-11-30", tag="province"):
    fb = Log()
    ctx = QgsProcessingContext()
    ctx.setProject(P)
    params = {"snpp_detections": snpp, "noaa20_detections": noaa, "area": area, "season_start": start,
              "season_end": end, "peat": peat,
              "fire_events": QgsProcessingOutputLayerDefinition(str(OUT / f"events_{tag}.gpkg")),
              "detections_with_peat": QgsProcessingOutputLayerDefinition(str(OUT / f"detections_{tag}.gpkg")),
              "events_on_peat": QgsProcessingOutputLayerDefinition(str(OUT / f"on_peat_{tag}.gpkg")),
              "events_off_peat": QgsProcessingOutputLayerDefinition(str(OUT / f"off_peat_{tag}.gpkg"))}
    t = time.perf_counter()
    try:
        res = processing.run("model:fire_season", params, context=ctx, feedback=fb)
    except Exception as e:
        res = {"error": str(e)}
    return res, time.perf_counter() - t, fb


def count(path):
    p = Path(str(path))
    if not p.exists():
        return None
    return QgsVectorLayer(str(p), "x", "ogr").featureCount()


res, took, fb = run_outer(kab)
print(f"fire_season on the province: {took:.1f} s; outputs {sorted(res)}")
for k in ("fire_events", "detections_with_peat", "events_on_peat", "events_off_peat"):
    print(f"  {k}: {count(res.get(k))}")
cr = res.get("CHILD_RESULTS", {})
print(f"  steps that ran: {sorted(cr)}; count step: { {k: v for k, v in cr.get('count', {}).items() if k in ('COUNT', 'EMPTY', 'FILLED')} }; "
      f"branch: {cr.get('branch')}")
for lvl, msg in fb.lines:
    if lvl != "info":
        print(f"  [{lvl}] {msg[:200]}")
det = QgsVectorLayer(str(res["detections_with_peat"]), "d", "ogr")
print(f"  detections with peat: fields {det.fields().names()[-4:]}; on peat {sum(1 for f in det.getFeatures() if f['peat_1'] == 1)}")
ev = QgsVectorLayer(str(res["fire_events"]), "e", "ogr")
big = sorted((f["n"], f["event"]) for f in ev.getFeatures())[-3:]
print(f"  largest events (n, event): {big}; detections in events {sum(f['n'] for f in ev.getFeatures())}; "
      f"fields {ev.fields().names()}; geometry {ev.wkbType()}")
for lvl, msg in fb.lines:
    if lvl != "info" or "COUNT" in msg or "Branch" in msg or "condition" in msg.lower():
        print(f"  [{lvl}] {msg[:200]}")
print(f"  steps that ran: {sorted(res.get('CHILD_RESULTS', {}))}")


# --- 4. The branch: a season with no detections ---------------------------------------------------------------------
# the branch without its dependency on the count
nodep = mc.build_outer(branch_dependency=False)
ctxn = QgsProcessingContext(); ctxn.setProject(P)
rn = processing.run(nodep, {"snpp_detections": snpp, "noaa20_detections": noaa, "area": kab, "season_start": "2019-07-01",
                            "season_end": "2019-11-30", "peat": peat, "fire_events": "memory:", "detections_with_peat": "memory:",
                            "events_on_peat": "memory:", "events_off_peat": "memory:"}, context=ctxn, feedback=Log())
print(f"fire_season without the branch's dependency on the count: steps that ran {sorted(rn.get('CHILD_RESULTS', {}))}; "
      f"outputs {sorted(k for k in rn if not k.startswith('CHILD'))}")
res2, took2, fb2 = run_outer(kab, "2019-01-01", "2019-01-02", "empty")
print(f"fire_season with the season 1 to 2 January 2019: {took2:.1f} s; outputs {sorted(res2)}; "
      f"steps that ran {sorted(res2.get('CHILD_RESULTS', {}))}")
for k in ("fire_events", "events_on_peat"):
    print(f"  {k}: {res2.get(k)} -> exists {Path(str(res2.get(k))).exists() if res2.get(k) else None}")
for lvl, msg in fb2.lines:
    if lvl != "info" or "detections" in msg.lower() or "skip" in msg.lower():
        print(f"  [{lvl}] {msg[:220]}")

# --- 2. The inner model alone: Duration against Number ------------------------------------------------------------
merged = processing.run("native:mergevectorlayers", {"LAYERS": [
    processing.run("native:extractbyexpression", {"INPUT": l, "EXPRESSION": mc.SEASON.replace("@season_start", "'2019-07-01'")
                                                  .replace("@season_end", "'2019-11-30'"), "OUTPUT": "memory:"})["OUTPUT"]
    for l in (snpp, noaa)], "CRS": "EPSG:9489", "OUTPUT": "memory:"})["OUTPUT"]
inarea = processing.run("native:extractbylocation", {"INPUT": merged, "PREDICATE": [6], "INTERSECT": kab, "OUTPUT": "memory:"})["OUTPUT"]
inarea = processing.run("native:deletecolumn", {"INPUT": inarea, "COLUMN": ["fid"], "OUTPUT": "memory:"})["OUTPUT"]
print(f"merged season detections {merged.featureCount()}; within a kabupaten {inarea.featureCount()}; "
      f"with kabupaten not NULL {sum(1 for f in merged.getFeatures() if f['kabupaten'])}")
for as_number in (False, True):
    m = mc.build_inner(window_as_number=as_number, safe_hull=False)
    t = time.perf_counter()
    try:
        r = processing.run(m, {"detections": inarea, "distance_m": 750, "time_window": 48, "minimum_cluster_size": 5,
                               "clustered_detections": str(OUT / f"cl_{as_number}.gpkg"), "fire_events": str(OUT / f"ev_{as_number}.gpkg")})
        got = f"events {count(r['fire_events'])}"
    except Exception as e:
        got = f"error: {str(e)[:200]}"
    cl = QgsVectorLayer(str(OUT / f"cl_{as_number}.gpkg"), "c", "ogr")
    ids = [f["CLUSTER_ID"] for f in cl.getFeatures()] if cl.isValid() else []
    print(f"fire_events alone, time window {'as a Number' if as_number else 'as a Duration'} given 48: "
          f"{time.perf_counter() - t:.1f} s, {got}; clusters in the ST-DBSCAN output "
          f"{len(set(i for i in ids if i is not None))}, noise {sum(1 for i in ids if i is None)}")
w = mc.build_inner(safe_hull=False)
d = w.parameterDefinition("time_window")
print(f"Duration input: default {d.defaultValue()} ({d.defaultValue() / 3600000:g} hours), unit {d.defaultUnit()}")
r = processing.run(w, {"detections": inarea, "distance_m": 750, "time_window": 48 * 3600000, "minimum_cluster_size": 5,
                       "clustered_detections": str(OUT / "cl_ms.gpkg"), "fire_events": str(OUT / "ev_ms.gpkg")})
print(f"fire_events alone with 172800000: events {count(r['fire_events'])}")

# --- 5. Iterate over the kabupaten ---------------------------------------------------------------------------------
from processing.gui.AlgorithmExecutor import executeIterating  # noqa: E402
ctx = QgsProcessingContext()
ctx.setProject(P)
params = {"snpp_detections": snpp, "noaa20_detections": noaa, "area": kab.id(), "season_start": "2019-07-01",
          "season_end": "2019-11-30", "peat": peat,
          "fire_events": QgsProcessingOutputLayerDefinition(str(OUT / "it_events.gpkg")),
          "detections_with_peat": QgsProcessingOutputLayerDefinition(str(OUT / "it_detections.gpkg")),
          "events_on_peat": QgsProcessingOutputLayerDefinition(str(OUT / "it_on.gpkg")),
          "events_off_peat": QgsProcessingOutputLayerDefinition(str(OUT / "it_off.gpkg"))}
t = time.perf_counter()
ok = executeIterating(QgsApplication.processingRegistry().algorithmById("model:fire_season"), params, "area", ctx, Log())
took = time.perf_counter() - t
files = sorted(OUT.glob("it_events*.gpkg"))
dets = sorted(OUT.glob("it_detections*.gpkg"))
on = sorted(OUT.glob("it_on*.gpkg"))
n_ev = sum(count(f) for f in files)
n_det = sum(sum(x["n"] for x in QgsVectorLayer(str(f), "x", "ogr").getFeatures()) for f in files)
print(f"Iterate over the area (kabupaten): ok {ok}, {took:.1f} s, {len(files)} event files {[f.name for f in files[:3]]}")
print(f"  events summed over the 14 runs {n_ev} (one run: {count(res['fire_events'])}); detections in events "
      f"{n_det}; on-peat events {sum(count(f) for f in on)}")
