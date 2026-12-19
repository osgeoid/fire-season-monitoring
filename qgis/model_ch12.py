"""The two models of Chapter 12, built in code exactly as the chapter builds them in the Model Designer.

fire_events  (inner): detections -> ST-DBSCAN -> clustered detections -> one row per event -> a polygon for every
                      event (Geometry by expression, added in Chapter 17) -> convex hull
fire_season  (outer): two VIIRS layers, an area, a season and a peat map -> season filter, merge, area,
                      count -> Conditional branch -> fire_events (a model inside a model) -> peat at each detection
                      -> peat share per event -> Feature filter: events on peat and events off peat

Used by qgis/check_ch12.py and qgis/shots_ch12.py. Importing it starts nothing.
"""
from qgis.PyQt.QtCore import QPointF, Qt
from qgis.core import (Qgis, QgsProcessing, QgsProcessingModelAlgorithm, QgsProcessingModelChildAlgorithm,
                       QgsProcessingModelChildDependency, QgsProcessingModelChildParameterSource,
                       QgsProcessingModelOutput, QgsProcessingModelParameter, QgsProcessingParameterDateTime,
                       QgsProcessingParameterDuration, QgsProcessingParameterFeatureSource,
                       QgsProcessingParameterNumber, QgsProcessingParameterRasterLayer)

S = QgsProcessingModelChildParameterSource
GROUP = "fire_season"
SEASON = '"date_wib" >= to_date(@season_start) AND "date_wib" <= to_date(@season_end)'
# the same expression as SAFE_HULL in fire_season_script.py: the hull of each event, or 1 m around it when the hull is
# a line or a point (Chapter 17)
SAFE_HULL = "with_variable('h', convex_hull($geometry), if(geometry_type(@h) = 'Polygon', @h, buffer(@h, 1)))"


def _param(m, defn, x, y):
    # the Model Designer names an input after its description (QgsModelDesignerDialog::autoGenerateParameterName)
    assert defn.name() == QgsProcessingModelAlgorithm.safeName(defn.description()).lower(), defn.name()
    p = QgsProcessingModelParameter(defn.name())
    p.setPosition(QPointF(x, y))
    p.setLinksCollapsed(Qt.Edge.BottomEdge, True)
    m.addModelParameter(defn, p)


def _child(m, cid, alg, desc, x, y, outputs=(), depends=(), add=True, config=None, **sources):
    c = QgsProcessingModelChildAlgorithm(alg)
    if config:
        # Conditional branch and Feature filter keep their conditions in the step's configuration, not in parameters
        c.setConfiguration(config)
    c.setChildId(cid)
    c.setDescription(desc)
    c.setPosition(QPointF(x, y))
    c.setLinksCollapsed(Qt.Edge.TopEdge, True)
    c.setLinksCollapsed(Qt.Edge.BottomEdge, True)
    for k, v in sources.items():
        c.addParameterSources(k, v if isinstance(v, list) else [v])
    outs = {}
    for name, child_output, label in outputs:
        o = QgsProcessingModelOutput(name, label)
        o.setChildId(cid)
        o.setChildOutputName(child_output)
        o.setPosition(QPointF(x + 270, y + 45))
        outs[name] = o
    if outs:
        c.setModelOutputs(outs)
    deps = []
    for d in depends:
        dep = QgsProcessingModelChildDependency(d[0], d[1]) if isinstance(d, tuple) else QgsProcessingModelChildDependency(d)
        deps.append(dep)
    if deps:
        c.setDependencies(deps)
    if add:
        m.addChildAlgorithm(c)
    return c


def build_inner(window_as_number=False, safe_hull=True):
    """fire_events. window_as_number: the time window as a plain Number input (the trap of ledger L29).

    safe_hull=False: the model as Chapter 12 builds it, without the Geometry by expression step that Chapter 17 adds
    before the convex hull (an event whose detections lie on one line has a line for a hull, which stops the model)."""
    m = QgsProcessingModelAlgorithm("fire_events", GROUP)
    _param(m, QgsProcessingParameterFeatureSource("detections", "Detections", [QgsProcessing.SourceType.TypeVectorPoint]), 120, 60)
    _param(m, QgsProcessingParameterNumber("distance_m", "Distance m", QgsProcessingParameterNumber.Type.Double, 750), 360, 60)
    if window_as_number:
        _param(m, QgsProcessingParameterNumber("time_window", "Time window", QgsProcessingParameterNumber.Type.Double, 48), 600, 60)
    else:
        # a Duration input holds milliseconds whatever unit it shows: 48 hours is 172,800,000 (a default of 48 shows
        # in the dialog as 0.000013 hours)
        d = QgsProcessingParameterDuration("time_window", "Time window", 48 * 3600000)
        d.setDefaultUnit(Qgis.TemporalUnit.Hours)
        _param(m, d, 600, 60)
    _param(m, QgsProcessingParameterNumber("minimum_cluster_size", "Minimum cluster size", QgsProcessingParameterNumber.Type.Integer, 5), 840, 60)
    m.setParameterOrder(["detections", "distance_m", "time_window", "minimum_cluster_size"])
    _child(m, "stdbscan", "native:stdbscanclustering", "ST-DBSCAN clustering", 360, 200,
           outputs=[("clustered_detections", "OUTPUT", "Clustered detections")],
           INPUT=S.fromModelParameter("detections"), DATETIME_FIELD=S.fromStaticValue("t_utc"),
           MIN_SIZE=S.fromModelParameter("minimum_cluster_size"), EPS=S.fromModelParameter("distance_m"),
           EPS2=S.fromModelParameter("time_window"), **{"DBSCAN*": S.fromStaticValue(False)},
           FIELD_NAME=S.fromStaticValue("CLUSTER_ID"), SIZE_FIELD_NAME=S.fromStaticValue("CLUSTER_SIZE"))
    _child(m, "in_events", "native:extractbyexpression", "Detections in an event", 360, 320,
           INPUT=S.fromChildOutput("stdbscan", "OUTPUT"), EXPRESSION=S.fromStaticValue('"CLUSTER_ID" IS NOT NULL'))
    aggs = [("first_value", '"CLUSTER_ID"', "event", 2), ("count", '"CLUSTER_ID"', "n", 2),
            ("minimum", '"t_utc"', "t_start", 16), ("maximum", '"t_utc"', "t_end", 16),
            ("minimum", '"date_wib"', "first_day", 14), ("maximum", '"date_wib"', "last_day", 14),
            ("count_distinct", '"date_wib"', "days", 2),
            ("majority", '"kabupaten"', "kabupaten", 10), ("count_distinct", '"kabupaten"', "n_kab", 2)]
    _child(m, "aggregate", "native:aggregate", "One row per event", 360, 440,
           INPUT=S.fromChildOutput("in_events", "OUTPUT"), GROUP_BY=S.fromStaticValue('"CLUSTER_ID"'),
           AGGREGATES=S.fromStaticValue([{"aggregate": a, "input": i, "name": n, "type": t, "length": 0, "precision": 0}
                                         for a, i, n, t in aggs]))
    hull_input, hull_y = "aggregate", 560
    if safe_hull:
        _child(m, "polygon", "native:geometrybyexpression", "A polygon for every event", 360, 560,
               INPUT=S.fromChildOutput("aggregate", "OUTPUT"), OUTPUT_GEOMETRY=S.fromStaticValue(0),
               WITH_Z=S.fromStaticValue(False), WITH_M=S.fromStaticValue(False),
               EXPRESSION=S.fromStaticValue(SAFE_HULL))
        hull_input, hull_y = "polygon", 680
    _child(m, "hull", "native:convexhull", "Outline of each event", 360, hull_y,
           outputs=[("fire_events", "OUTPUT", "Fire events")],
           INPUT=S.fromChildOutput(hull_input, "OUTPUT"))
    m.updateDestinationParameters()
    return m


def build_outer(branch_dependency=True):
    """fire_season. Needs model:fire_events registered (saved in the models folder).

    branch_dependency=False: the Conditional branch without its dependency on the count (the check runs it once)."""
    m = QgsProcessingModelAlgorithm("fire_season", GROUP)
    _param(m, QgsProcessingParameterFeatureSource("snpp_detections", "S-NPP detections", [QgsProcessing.SourceType.TypeVectorPoint]), 120, 60)
    _param(m, QgsProcessingParameterFeatureSource("noaa20_detections", "NOAA-20 detections", [QgsProcessing.SourceType.TypeVectorPoint]), 340, 60)
    _param(m, QgsProcessingParameterFeatureSource("area", "Area", [QgsProcessing.SourceType.TypeVectorPolygon]), 560, 60)
    _param(m, QgsProcessingParameterDateTime("season_start", "Season start", Qgis.ProcessingDateTimeParameterDataType.Date, "2019-07-01"), 780, 60)
    _param(m, QgsProcessingParameterDateTime("season_end", "Season end", Qgis.ProcessingDateTimeParameterDataType.Date, "2019-11-30"), 1000, 60)
    _param(m, QgsProcessingParameterRasterLayer("peat", "Peat"), 1220, 60)
    _child(m, "snpp", "native:extractbyexpression", "S-NPP in the season", 120, 190,
           INPUT=S.fromModelParameter("snpp_detections"), EXPRESSION=S.fromStaticValue(SEASON))
    _child(m, "noaa20", "native:extractbyexpression", "NOAA-20 in the season", 340, 190,
           INPUT=S.fromModelParameter("noaa20_detections"), EXPRESSION=S.fromStaticValue(SEASON))
    _child(m, "merge", "native:mergevectorlayers", "Both satellites", 230, 290,
           LAYERS=[S.fromChildOutput("snpp", "OUTPUT"), S.fromChildOutput("noaa20", "OUTPUT")],
           CRS=S.fromStaticValue("EPSG:9489"))
    _child(m, "in_area", "native:extractbylocation", "Detections in the area", 230, 390,
           INPUT=S.fromChildOutput("merge", "OUTPUT"), PREDICATE=S.fromStaticValue([6]),
           INTERSECT=S.fromModelParameter("area"))
    _child(m, "drop_fid", "native:deletecolumn", "Drop fid", 230, 490,
           INPUT=S.fromChildOutput("in_area", "OUTPUT"), COLUMN=S.fromStaticValue(["fid"]))
    _child(m, "count", "native:basicstatisticsforfields", "Count detections", 560, 490,
           INPUT_LAYER=S.fromChildOutput("drop_fid", "OUTPUT"), FIELD_NAME=S.fromStaticValue("t_utc"))
    # the branch reads @Count_detections_COUNT but takes no input from that step: without this dependency the model
    # may run it first, both conditions see no value, and nothing after the branch runs
    _child(m, "branch", "native:condition", "Any detections", 560, 590, depends=["count"] if branch_dependency else [],
           config={"conditions": [{"name": "detections", "expression": "@Count_detections_COUNT > 0"},
                                  {"name": "no detections", "expression": "@Count_detections_COUNT = 0"}]})
    _child(m, "warn", "native:raisewarning", "Warn: no detections", 860, 690, depends=[("branch", "no detections")],
           MESSAGE=S.fromExpression("'No VIIRS detections between ' || to_string(@season_start) || ' and ' || "
                                    "to_string(@season_end) || ' in this area'"))
    _child(m, "events", "model:fire_events", "fire_events", 230, 690, depends=[("branch", "detections")],
           outputs=[("fire_events", "fire_events", "Fire events")],
           detections=S.fromChildOutput("drop_fid", "OUTPUT"), distance_m=S.fromStaticValue(750),
           time_window=S.fromStaticValue(48 * 3600000), minimum_cluster_size=S.fromStaticValue(5))
    _child(m, "sample", "native:rastersampling", "Peat at each detection", 230, 790,
           outputs=[("detections_with_peat", "OUTPUT", "Detections with peat")],
           INPUT=S.fromChildOutput("events", "clustered_detections"), RASTERCOPY=S.fromModelParameter("peat"),
           COLUMN_PREFIX=S.fromStaticValue("peat_"))
    _child(m, "share", "qgis:statisticsbycategories", "Peat share per event", 230, 890,
           INPUT=S.fromChildOutput("sample", "OUTPUT"), VALUES_FIELD_NAME=S.fromStaticValue("peat_1"),
           CATEGORIES_FIELD_NAME=S.fromStaticValue(["CLUSTER_ID"]))
    _child(m, "join", "native:joinattributestable", "Join the share to the events", 230, 990,
           INPUT=S.fromChildOutput("events", "fire_events"), FIELD=S.fromStaticValue("event"),
           INPUT_2=S.fromChildOutput("share", "OUTPUT"), FIELD_2=S.fromStaticValue("CLUSTER_ID"),
           FIELDS_TO_COPY=S.fromStaticValue(["mean"]), METHOD=S.fromStaticValue(1),
           DISCARD_NONMATCHING=S.fromStaticValue(False), PREFIX=S.fromStaticValue("peat_"))
    filt = _child(m, "filter", "native:filter", "On peat or not", 230, 1090, add=False,
                  INPUT=S.fromChildOutput("join", "OUTPUT"),
                  config={"outputs": [{"name": "on_peat", "expression": '"peat_mean" >= 0.5', "isModelOutput": True},
                                      {"name": "off_peat", "expression": '"peat_mean" < 0.5', "isModelOutput": True}]})
    outs = {}
    for name, label in (("on_peat", "Events on peat"), ("off_peat", "Events off peat")):
        o = QgsProcessingModelOutput(f"events_{name}", label)
        o.setChildId("filter")
        o.setChildOutputName(f"OUTPUT_{name}")
        o.setPosition(QPointF(120 + (0 if name == "on_peat" else 300), 1200))
        outs[f"events_{name}"] = o
    filt.setModelOutputs(outs)
    m.addChildAlgorithm(filt)
    m.updateDestinationParameters()
    # Reorder Model Inputs: the dialog lists the inputs in this order, not alphabetically
    m.setParameterOrder(["snpp_detections", "noaa20_detections", "area", "season_start", "season_end", "peat"])
    return m
