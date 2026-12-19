"""Chapter 17, section 8: the hull fix in the models of Chapter 12.

python-qgis.bat -u qgis/check_ch17_model.py before
    fire_season with fire_events as Chapter 12 builds it (no Geometry by expression step), on the five provinces of
    Kalimantan for 2019 (size C): does it stop at the convex hull, as the script did?
python-qgis.bat -u qgis/check_ch17_model.py after
    fire_events with the step (qgis/model_ch12.py, the default): Kalimantan Tengah July to November (size B) against
    Chapter 13's outputs, row by row, then size C against the fixed script's outputs of check_ch17_more.py.

A model provider will not take a second algorithm with the same id, so each mode is its own run.
Needs FIRE_WORK with kalteng.gpkg (Chapter 3), ch13/*_province.gpkg (check_ch13.py) and ch17/C_*.gpkg
(check_ch17_more.py).
"""
import os
import sys
import tempfile
import time
from pathlib import Path

from qgis.core import (QgsApplication, QgsProcessingContext, QgsProcessingFeedback, QgsProcessingModelAlgorithm,
                       QgsProcessingOutputLayerDefinition, QgsProject, QgsRasterLayer, QgsVectorLayer)

app = QgsApplication([], False)
app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
HERE = Path(sys.argv[0]).resolve().parent
sys.path.insert(0, str(HERE))
from processing.core.Processing import Processing  # noqa: E402
import processing  # noqa: E402

Processing.initialize()
import model_ch12 as mc  # noqa: E402
from fire_season_script import SAFE_HULL  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else "after"
assert MODE in ("before", "after"), MODE
DATA = HERE.parent / "sample-data"
WORK = Path(os.environ.get("FIRE_WORK", Path(tempfile.gettempdir()) / "fire-season-monitoring"))
GPKG = WORK / "kalteng.gpkg"
OUT = WORK / "ch17" / f"model_{MODE}"
MODELS = OUT / "models"
MODELS.mkdir(parents=True, exist_ok=True)
for f in list(OUT.glob("*.*")) + list(MODELS.glob("*")):
    f.unlink()
P = QgsProject.instance()
print(f"mode {MODE}; model_ch12.SAFE_HULL equal to fire_season_script.SAFE_HULL: {mc.SAFE_HULL == SAFE_HULL}")


class Log(QgsProcessingFeedback):
    def __init__(self):
        super().__init__()
        self.lines = []

    def reportError(self, error, fatalError=False):
        self.lines.append(("error", error))

    def pushWarning(self, warning):
        self.lines.append(("warning", warning))


prov = QgsApplication.processingRegistry().providerById("model")
for build, name in ((lambda: mc.build_inner(safe_hull=(MODE == "after")), "fire_events"), (mc.build_outer, "fire_season")):
    assert build().toFile(str(MODELS / f"{name}.model3"))
    loaded = QgsProcessingModelAlgorithm()
    assert loaded.fromFile(str(MODELS / f"{name}.model3"))
    prov.addAlgorithm(loaded)
inner = QgsApplication.processingRegistry().algorithmById("model:fire_events")
print("fire_events steps, in order of their place on the canvas: " + "; ".join(
    f"{c.description()} ({c.algorithmId()}) <- {[s.outputChildId() or s.parameterName() for v in c.parameterSources().values() for s in v if s.outputChildId()]}"
    for c in sorted(inner.childAlgorithms().values(), key=lambda c: c.position().y())))

snpp = QgsVectorLayer(f"{GPKG.as_posix()}|layername=hotspots_snpp", "hotspots_snpp", "ogr")
noaa = QgsVectorLayer(f"{GPKG.as_posix()}|layername=hotspots_noaa20", "hotspots_noaa20", "ogr")
kab = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") + "|layername=kabupaten", "kabupaten", "ogr")
kalimantan = QgsVectorLayer(str(DATA / "kalteng_boundaries.gpkg") +
                            "|layername=provinsi|subset=\"provinsi\" LIKE 'Kalimantan%'", "kalimantan", "ogr")
peat = QgsRasterLayer(str(DATA / "kalteng_peat_cifor.tif"), "peat")
KEYS = ["event", "n", "t_start", "t_end", "first_day", "last_day", "days", "kabupaten", "n_kab", "area", "perimeter"]
OUTS = ("fire_events", "events_on_peat", "events_off_peat", "detections_with_peat")


def run_model(area, start, end, tag):
    fb = Log()
    ctx = QgsProcessingContext()
    ctx.setProject(P)
    params = {"snpp_detections": snpp, "noaa20_detections": noaa, "area": area, "season_start": start,
              "season_end": end, "peat": peat}
    for k in OUTS:
        params[k] = QgsProcessingOutputLayerDefinition(str(OUT / f"{tag}_{k}.gpkg"))
    t = time.perf_counter()
    try:
        res, err = processing.run("model:fire_season", params, context=ctx, feedback=fb), None
    except Exception as e:
        res, err = {}, str(e)
    took = time.perf_counter() - t
    counts = {k: QgsVectorLayer(str(res[k]), "x", "ogr").featureCount() for k in OUTS if k in res}
    print(f"\nfire_season, {tag}: {took:.1f} s; " + (f"stopped: {err}" if err else
                                                     ", ".join(f"{k} {v:,}" for k, v in counts.items())), flush=True)
    for lvl, msg in fb.lines:
        print(f"  [{lvl}] {msg[:240]}")
    return res


def compare(res, ref):
    for k in OUTS:
        flds = ["t_utc", "CLUSTER_ID", "peat_1"] if k == "detections_with_peat" else KEYS + (["peat_mean"] if "peat" in k else [])
        la, lb = QgsVectorLayer(str(res[k]), "a", "ogr"), QgsVectorLayer(str(ref[k]), "b", "ogr")
        ra = sorted(tuple(str(f[x]) for x in flds) for f in la.getFeatures())
        rb = sorted(tuple(str(f[x]) for x in flds) for f in lb.getFeatures())
        extra = ""
        if k == "fire_events":
            ga = {f["event"]: f.geometry().asWkt(3) for f in la.getFeatures()}
            gb = {f["event"]: f.geometry().asWkt(3) for f in lb.getFeatures()}
            extra = f"; outlines equal to 3 decimals {sum(ga[e] == gb.get(e) for e in ga):,} of {len(ga):,}"
        print(f"  {k}: {len(ra):,} rows, reference {len(rb):,}, identical {ra == rb}{extra}")


if MODE == "before":
    run_model(kalimantan, "2019-01-01", "2019-12-31", "C")
else:
    res = run_model(kab, "2019-07-01", "2019-11-30", "B")
    print("  against Chapter 13 (ch13/*_province.gpkg):")
    compare(res, {k: WORK / "ch13" / f"{k}_province.gpkg" for k in OUTS})
    res = run_model(kalimantan, "2019-01-01", "2019-12-31", "C")
    print("  against the fixed script at size C (ch17/C_*.gpkg):")
    compare(res, {k: WORK / "ch17" / f"C_{k}.gpkg" for k in OUTS})
    ev = QgsVectorLayer(str(res["fire_events"]), "e", "ogr")
    for f in ev.getFeatures('"event" = 2150'):
        print(f"  event 2150: {f['n']} detections, outline {f.geometry().area():,.1f} m2, {f.geometry().wkbType()}")
