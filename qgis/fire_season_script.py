"""Fire season: the model fire_season of Chapter 12 as a Processing script (Chapter 13).

VIIRS detections in a season and an area -> fire events (ST-DBSCAN) -> peat at each detection -> peat share per event
-> events on peat and events off peat. The detections need the fields t_utc, date_wib and kabupaten of Chapter 3.

Save it in the Processing scripts folder (Processing Toolbox > Scripts > Add Script to Toolbox...) and it appears
under Scripts > fire_season. It also runs from the command line: qgis_process run <this file> -- ... (Chapter 14).
"""
from qgis.core import (QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException, QgsProcessingMultiStepFeedback,
                       QgsProcessingParameterDateTime, QgsProcessingParameterDuration,
                       QgsProcessingParameterFeatureSource, QgsProcessingParameterMultipleLayers,
                       QgsProcessingParameterNumber, QgsProcessingParameterRasterLayer,
                       QgsProcessingParameterVectorDestination, QgsProcessingParameterDefinition, QgsProcessingUtils, Qgis)
import processing


SAFE_HULL = "with_variable('h', convex_hull($geometry), if(geometry_type(@h) = 'Polygon', @h, buffer(@h, 1)))"


class FireSeason(QgsProcessingAlgorithm):
    DETECTIONS = "detections"
    AREA = "area"
    START = "season_start"
    END = "season_end"
    PEAT = "peat"
    DISTANCE = "distance_m"
    WINDOW = "time_window"
    MIN_SIZE = "minimum_cluster_size"
    EVENTS = "fire_events"
    ON_PEAT = "events_on_peat"
    OFF_PEAT = "events_off_peat"
    WITH_PEAT = "detections_with_peat"

    def name(self):
        return "fireseason"

    def displayName(self):
        return "Fire season"

    def group(self):
        return "fire_season"

    def groupId(self):
        return "fire_season"

    def shortHelpString(self):
        return ("VIIRS detections in a season and an area, clustered into fire events with ST-DBSCAN; each event "
                "gets the share of its detections on peat, and the events are split into on peat (share 0.5 or more) "
                "and off peat. The detections need the fields t_utc, date_wib and kabupaten.")

    def createInstance(self):
        return FireSeason()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterMultipleLayers(
            self.DETECTIONS, "VIIRS detections, one layer per satellite", QgsProcessing.SourceType.TypeVectorPoint))
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.AREA, "Area", [QgsProcessing.SourceType.TypeVectorPolygon]))
        self.addParameter(QgsProcessingParameterDateTime(
            self.START, "Season start", Qgis.ProcessingDateTimeParameterDataType.Date, "2019-07-01"))
        self.addParameter(QgsProcessingParameterDateTime(
            self.END, "Season end", Qgis.ProcessingDateTimeParameterDataType.Date, "2019-11-30"))
        self.addParameter(QgsProcessingParameterRasterLayer(self.PEAT, "Peat"))
        # the clustering settings of Chapter 5, under Advanced Parameters
        advanced = [
            QgsProcessingParameterNumber(self.DISTANCE, "Distance m", QgsProcessingParameterNumber.Type.Double, 750, minValue=1),
            QgsProcessingParameterDuration(self.WINDOW, "Time window", 48 * 3600000, minValue=0),
            QgsProcessingParameterNumber(self.MIN_SIZE, "Minimum cluster size", QgsProcessingParameterNumber.Type.Integer, 5, minValue=1),
        ]
        advanced[1].setDefaultUnit(Qgis.TemporalUnit.Hours)
        for p in advanced:
            p.setFlags(p.flags() | QgsProcessingParameterDefinition.Flag.FlagAdvanced)
            self.addParameter(p)
        self.addParameter(QgsProcessingParameterVectorDestination(self.EVENTS, "Fire events"))
        self.addParameter(QgsProcessingParameterVectorDestination(self.ON_PEAT, "Events on peat"))
        self.addParameter(QgsProcessingParameterVectorDestination(self.OFF_PEAT, "Events off peat"))
        self.addParameter(QgsProcessingParameterVectorDestination(self.WITH_PEAT, "Detections with peat"))

    def processAlgorithm(self, parameters, context, feedback):
        layers = self.parameterAsLayerList(parameters, self.DETECTIONS, context)
        if not layers:
            raise QgsProcessingException("No detection layers given")
        start = self.parameterAsDateTime(parameters, self.START, context).date().toString("yyyy-MM-dd")
        end = self.parameterAsDateTime(parameters, self.END, context).date().toString("yyyy-MM-dd")
        steps = QgsProcessingMultiStepFeedback(9, feedback)

        def run(step, alg, params):
            """One step: a child algorithm, its progress shown as one ninth of the bar. None if cancelled."""
            if feedback.isCanceled():
                return None
            steps.setCurrentStep(step)
            return processing.run(alg, params, context=context, feedback=steps, is_child_algorithm=True)

        season = f'"date_wib" >= to_date(\'{start}\') AND "date_wib" <= to_date(\'{end}\')'
        in_season = []
        for lay in layers:
            r = run(0, "native:extractbyexpression", {"INPUT": lay, "EXPRESSION": season, "OUTPUT": "TEMPORARY_OUTPUT"})
            if r is None:
                return {}
            in_season.append(r["OUTPUT"])
        r = run(1, "native:mergevectorlayers", {"LAYERS": in_season, "CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        r = run(2, "native:extractbylocation", {"INPUT": r["OUTPUT"], "PREDICATE": [6],
                                                "INTERSECT": parameters[self.AREA], "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        r = run(3, "native:deletecolumn", {"INPUT": r["OUTPUT"], "COLUMN": ["fid"], "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        detections = r["OUTPUT"]
        n = QgsProcessingUtils.mapLayerFromString(detections, context).featureCount()
        feedback.pushInfo(f"{n} detections between {start} and {end} in the area")
        if n == 0:
            # the Conditional branch of Chapter 12 is an if
            feedback.pushWarning(f"No VIIRS detections between {start} and {end} in this area")
            return {}

        r = run(4, "native:stdbscanclustering", {
            "INPUT": detections, "DATETIME_FIELD": "t_utc", "MIN_SIZE": self.parameterAsInt(parameters, self.MIN_SIZE, context),
            "EPS": self.parameterAsDouble(parameters, self.DISTANCE, context),
            "EPS2": self.parameterAsDouble(parameters, self.WINDOW, context), "DBSCAN*": False,
            "FIELD_NAME": "CLUSTER_ID", "SIZE_FIELD_NAME": "CLUSTER_SIZE", "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        clustered = r["OUTPUT"]
        r = run(5, "native:extractbyexpression", {"INPUT": clustered, "EXPRESSION": '"CLUSTER_ID" IS NOT NULL',
                                                  "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        aggs = [("first_value", '"CLUSTER_ID"', "event", 2), ("count", '"CLUSTER_ID"', "n", 2),
                ("minimum", '"t_utc"', "t_start", 16), ("maximum", '"t_utc"', "t_end", 16),
                ("minimum", '"date_wib"', "first_day", 14), ("maximum", '"date_wib"', "last_day", 14),
                ("count_distinct", '"date_wib"', "days", 2),
                ("majority", '"kabupaten"', "kabupaten", 10), ("count_distinct", '"kabupaten"', "n_kab", 2)]
        r = run(5, "native:aggregate", {"INPUT": r["OUTPUT"], "GROUP_BY": '"CLUSTER_ID"', "OUTPUT": "TEMPORARY_OUTPUT",
                                        "AGGREGATES": [{"aggregate": a, "input": i, "name": nm, "type": t, "length": 0,
                                                        "precision": 0} for a, i, nm, t in aggs]})
        if r is None:
            return {}
        # a hull must be a polygon: an event whose detections lie on one line (or one point) gets 1 m around its
        # hull; every other hull stays as it is (Chapter 17)
        r = run(6, "native:geometrybyexpression", {"INPUT": r["OUTPUT"], "OUTPUT_GEOMETRY": 0, "WITH_Z": False,
                                                   "WITH_M": False, "EXPRESSION": SAFE_HULL, "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        r = run(6, "native:convexhull", {"INPUT": r["OUTPUT"], "OUTPUT": parameters[self.EVENTS]})
        if r is None:
            return {}
        events = r["OUTPUT"]
        feedback.pushInfo(f"{QgsProcessingUtils.mapLayerFromString(events, context).featureCount()} fire events")

        r = run(7, "native:rastersampling", {"INPUT": clustered, "RASTERCOPY": parameters[self.PEAT],
                                             "COLUMN_PREFIX": "peat_", "OUTPUT": parameters[self.WITH_PEAT]})
        if r is None:
            return {}
        with_peat = r["OUTPUT"]
        r = run(7, "qgis:statisticsbycategories", {"INPUT": with_peat, "VALUES_FIELD_NAME": "peat_1",
                                                   "CATEGORIES_FIELD_NAME": ["CLUSTER_ID"], "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        r = run(8, "native:joinattributestable", {"INPUT": events, "FIELD": "event", "INPUT_2": r["OUTPUT"],
                                                  "FIELD_2": "CLUSTER_ID", "FIELDS_TO_COPY": ["mean"], "METHOD": 1,
                                                  "DISCARD_NONMATCHING": False, "PREFIX": "peat_",
                                                  "OUTPUT": "TEMPORARY_OUTPUT"})
        if r is None:
            return {}
        # one step, two outputs: the features that match, and the ones that do not (the Feature filter of Chapter 12)
        r = run(8, "native:extractbyexpression", {"INPUT": r["OUTPUT"], "EXPRESSION": '"peat_mean" >= 0.5',
                                                  "OUTPUT": parameters[self.ON_PEAT],
                                                  "FAIL_OUTPUT": parameters[self.OFF_PEAT]})
        if r is None:
            return {}
        return {self.EVENTS: events, self.WITH_PEAT: with_peat, self.ON_PEAT: r["OUTPUT"], self.OFF_PEAT: r["FAIL_OUTPUT"]}
