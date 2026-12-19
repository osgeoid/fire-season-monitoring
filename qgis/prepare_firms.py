"""Prepare FIRMS detections (Chapter 14): one FIRMS VIIRS CSV, as downloaded, into the season's detections layer.

The CSV becomes points; each gets t_utc, date_wib and hour_wib as in Chapter 3 and the kabupaten it falls in; points
outside the area are dropped; the rest are appended to a layer in a GeoPackage, skipping detections it already has
(the 24-hour files of two days overlap). The first run creates the layer.
"""
from pathlib import Path

from qgis.core import (QgsFeature, QgsFeatureRequest, QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException,
                       QgsProcessingOutputNumber, QgsProcessingParameterFeatureSource, QgsProcessingParameterFile,
                       QgsProcessingParameterNumber, QgsProcessingParameterString, QgsProcessingUtils, QgsVectorLayer)
import processing

UTC = ("to_datetime(format_date(\"acq_date\", 'yyyy-MM-dd') || 'T'"
       " || left(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':'"
       " || right(lpad(to_string(\"acq_time\"), 4, '0'), 2) || ':00Z')")


def key(f):
    """What makes a detection the same detection in two files."""
    d = f["acq_date"]
    d = d.toString("yyyy-MM-dd") if hasattr(d, "toString") else str(d)[:10]
    return (str(f["satellite"]), d, int(f["acq_time"]), round(float(f["latitude"]), 5), round(float(f["longitude"]), 5))


class PrepareFirms(QgsProcessingAlgorithm):
    CSV = "csv"
    AREA = "area"
    OFFSET = "utc_offset_h"
    GPKG = "season_gpkg"
    LAYER = "layer_name"

    def name(self):
        return "preparefirms"

    def displayName(self):
        return "Prepare FIRMS detections"

    def group(self):
        return "fire_season"

    def groupId(self):
        return "fire_season"

    def shortHelpString(self):
        return ("A FIRMS VIIRS CSV into the season's detections: t_utc, date_wib, hour_wib and kabupaten as in "
                "Chapter 3, only the points inside the area, appended to a GeoPackage layer without duplicates.")

    def createInstance(self):
        return PrepareFirms()

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFile(self.CSV, "FIRMS CSV", extension="csv"))
        self.addParameter(QgsProcessingParameterFeatureSource(self.AREA, "Area (with a field kabupaten)",
                                                              [QgsProcessing.SourceType.TypeVectorPolygon]))
        self.addParameter(QgsProcessingParameterNumber(self.OFFSET, "Local time, hours from UTC",
                                                       QgsProcessingParameterNumber.Type.Integer, 7))
        self.addParameter(QgsProcessingParameterFile(self.GPKG, "Season GeoPackage",
                                                     behavior=QgsProcessingParameterFile.Behavior.File,
                                                     extension="gpkg"))
        self.addParameter(QgsProcessingParameterString(self.LAYER, "Layer in the GeoPackage", "detections"))
        self.addOutput(QgsProcessingOutputNumber("ROWS", "Rows in the CSV"))
        self.addOutput(QgsProcessingOutputNumber("IN_AREA", "Detections in the area"))
        self.addOutput(QgsProcessingOutputNumber("ADDED", "Detections added"))
        self.addOutput(QgsProcessingOutputNumber("ALREADY", "Detections already in the layer"))

    def processAlgorithm(self, parameters, context, feedback):
        csv = Path(self.parameterAsFile(parameters, self.CSV, context))
        offset = self.parameterAsInt(parameters, self.OFFSET, context)
        gpkg = Path(self.parameterAsFile(parameters, self.GPKG, context))
        name = self.parameterAsString(parameters, self.LAYER, context)
        points = QgsVectorLayer(f"{csv.as_uri()}?type=csv&delimiter=,&xField=longitude&yField=latitude"
                                f"&crs=EPSG:4326&spatialIndex=yes", csv.stem, "delimitedtext")
        if not points.isValid():
            raise QgsProcessingException(f"Cannot read {csv} as a CSV of points")
        rows = points.featureCount()
        feedback.pushInfo(f"{csv.name}: {rows} rows")

        def run(alg, params):
            return processing.run(alg, params, context=context, feedback=feedback, is_child_algorithm=True)["OUTPUT"]

        lay = run("native:fieldcalculator", {"INPUT": points, "FIELD_NAME": "t_utc", "FIELD_TYPE": 5,
                                             "FORMULA": UTC, "OUTPUT": "TEMPORARY_OUTPUT"})
        lay = run("native:fieldcalculator", {"INPUT": lay, "FIELD_NAME": "date_wib", "FIELD_TYPE": 3, "OUTPUT": "TEMPORARY_OUTPUT",
                                             "FORMULA": f"to_date(\"t_utc\" + make_interval(hours:={offset}))"})
        lay = run("native:fieldcalculator", {"INPUT": lay, "FIELD_NAME": "hour_wib", "FIELD_TYPE": 1, "OUTPUT": "TEMPORARY_OUTPUT",
                                             "FORMULA": f"hour(\"t_utc\" + make_interval(hours:={offset}))"})
        lay = run("native:reprojectlayer", {"INPUT": lay, "TARGET_CRS": "EPSG:9489", "OUTPUT": "TEMPORARY_OUTPUT"})
        lay = run("native:joinattributesbylocation", {"INPUT": lay, "PREDICATE": [5], "JOIN": parameters[self.AREA],
                                                      "JOIN_FIELDS": ["kabupaten"], "METHOD": 1,
                                                      "DISCARD_NONMATCHING": True, "PREFIX": "",
                                                      "OUTPUT": "TEMPORARY_OUTPUT"})
        new = QgsProcessingUtils.mapLayerFromString(lay, context)
        in_area = new.featureCount()
        feedback.pushInfo(f"{in_area} detections inside the area")

        target = QgsVectorLayer(f"{gpkg.as_posix()}|layername={name}", name, "ogr") if gpkg.exists() else None
        if target is None or not target.isValid():
            # first run: the layer is the day's detections
            run("native:savefeatures", {"INPUT": new, "LAYER_NAME": name, "ACTION_ON_EXISTING_FILE": 1 if gpkg.exists() else 0,
                                        "OUTPUT": str(gpkg)})
            feedback.pushInfo(f"created {gpkg.name}|{name} with {in_area} detections")
            return {"ROWS": rows, "IN_AREA": in_area, "ADDED": in_area, "ALREADY": 0}

        have = {key(f) for f in target.getFeatures(QgsFeatureRequest().setSubsetOfAttributes(
            ["satellite", "acq_date", "acq_time", "latitude", "longitude"], target.fields()))}
        add, already = [], 0
        for f in new.getFeatures():
            if key(f) in have:
                already += 1
                continue
            g = QgsFeature(target.fields())
            g.setGeometry(f.geometry())
            for fld in target.fields():
                if fld.name() != "fid" and new.fields().indexOf(fld.name()) >= 0:
                    g[fld.name()] = f[fld.name()]
            add.append(g)
            have.add(key(f))
        if add and not target.dataProvider().addFeatures(add):
            raise QgsProcessingException(f"Could not append to {gpkg.name}|{name}: {target.dataProvider().lastError()}")
        feedback.pushInfo(f"appended {len(add)} detections to {gpkg.name}|{name}; {already} were already there")
        return {"ROWS": rows, "IN_AREA": in_area, "ADDED": len(add), "ALREADY": already}
