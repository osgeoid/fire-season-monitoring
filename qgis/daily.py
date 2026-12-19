"""The daily chain of Chapters 14 and 15: fetch, prepare, run, tabulate, export. One log per day.

    python daily.py                  today (WIB): fetch the FIRMS 24-hour files, add them to the season, run, export
    python daily.py --day 2019-09-14 a day of the 2019 sample season: no fetch, the season layers of Chapter 3

Every GIS step is one qgis_process call with its parameters as JSON on standard input (no shell quoting). The chain
stops at the first step that fails, and the exit code says so: 0 done, 1 a step failed, 2 nothing to do.
Only the Python standard library is used, so any Python runs it; Task Scheduler runs daily.bat, which calls this.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

# --- settings: edit these for your computer ----------------------------------------------------------------------
HERE = Path(__file__).resolve().parent                       # the folder with the scripts
BASE = Path(os.environ.get("FIRE_DAILY", HERE.parent / "daily"))  # where the chain writes
QGIS_PROCESS = os.environ.get("QGIS_PROCESS",
                              r"C:\Users\benny\AppData\Local\Programs\OSGeo4W\bin\qgis_process-qgis.bat")
DATA = Path(os.environ.get("FIRE_DATA", HERE.parent / "sample-data"))
WORK_GPKG = Path(os.environ.get("FIRE_WORK", HERE.parent / "work")) / "kalteng.gpkg"   # Chapter 3's layers
AREA = f"{(DATA / 'kalteng_boundaries.gpkg').as_posix()}|layername=kabupaten"
PEAT = (DATA / "kalteng_peat_cifor.tif").as_posix()
FIRMS = "https://firms.modaps.eosdis.nasa.gov/data/active_fire"
LIVE_FILES = {"N20": "noaa-20-viirs-c2/csv/J1_VIIRS_C2_SouthEast_Asia_24h.csv",   # Suomi NPP ended 2 Nov 2026
              "N21": "noaa-21-viirs-c2/csv/J2_VIIRS_C2_SouthEast_Asia_24h.csv"}
LIVE_SEASON_START = "2026-07-01"
WIB = timezone(timedelta(hours=7))
# -------------------------------------------------------------------------------------------------------------------


STEP_LIMIT_S = int(os.environ.get("FIRE_STEP_LIMIT", 900))   # the longest step took about 45 s


class Chain:
    def __init__(self, day):
        self.day = day
        (BASE / "logs").mkdir(parents=True, exist_ok=True)
        self.log_path = BASE / "logs" / f"{day}.log"
        self.log = open(self.log_path, "a", encoding="utf-8")
        self.say(f"=== {datetime.now(WIB):%Y-%m-%d %H:%M:%S} WIB, bulletin for {day}, python {sys.version.split()[0]}")

    def say(self, text):
        self.log.write(text + "\n")
        self.log.flush()
        print(text, flush=True)

    def step(self, title, alg, inputs, project=None):
        """One qgis_process run. Returns its results, or stops the chain."""
        payload = {"inputs": inputs}
        if project:
            payload["project_path"] = str(project)
        self.say(f"--- {title}: qgis_process run {alg}")
        self.say("    inputs " + json.dumps(inputs, default=str))
        t = time.perf_counter()
        p = subprocess.Popen([QGIS_PROCESS, "run", alg, "-"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        try:
            stdout, stderr = p.communicate(json.dumps(payload), timeout=STEP_LIMIT_S)
        except subprocess.TimeoutExpired:
            # qgis_process runs under a .bat file: stop the whole tree, or the pipes stay open and this waits for ever
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            stdout, stderr = p.communicate()
            self.say(f"    no answer after {STEP_LIMIT_S} s: stopped")
        took = time.perf_counter() - t
        out = stdout[stdout.find("{"):] if "{" in stdout else ""
        try:
            res = json.loads(out)
        except ValueError:
            res = {}
        for line in stderr.splitlines():
            if line.strip() and "QStandardPaths" not in line and not line.startswith("Warning"):
                self.say(f"    stderr: {line[:300]}")
        log = res.get("log") or {}
        for kind, lines in log.items():       # info, warning, errors
            if kind != "info":
                for line in lines:
                    self.say(f"    {kind}: {line[:300]}")
        self.say(f"    exit code {p.returncode}, {took:.1f} s")
        if p.returncode != 0:
            self.say(f"FAILED at '{title}'")
            sys.exit(1)
        results = res.get("results", {})
        self.say("    results " + json.dumps(results, default=str)[:600])
        return results


def fetch(chain, folder):
    """The two 24-hour files of today, saved with the date in their names."""
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for sat, path in LIVE_FILES.items():
        url = f"{FIRMS}/{path}"
        target = folder / f"{chain.day}_{Path(path).name}"
        t = time.perf_counter()
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(target, "wb") as f:
                shutil.copyfileobj(r, f)
                modified = r.headers.get("Last-Modified")
        except OSError as e:
            chain.say(f"--- fetch {sat}: FAILED, {e}")
            sys.exit(1)
        rows = sum(1 for _ in open(target, encoding="utf-8")) - 1
        chain.say(f"--- fetch {sat}: {url} -> {target.name}, {target.stat().st_size:,} bytes, {rows} rows, "
                  f"last modified {modified}, {time.perf_counter() - t:.1f} s")
        files.append(target)
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", help="YYYY-MM-DD; a 2019 day uses the sample season, no day means today, live")
    ap.add_argument("--no-export", action="store_true", help="stop before the bulletin")
    ap.add_argument("--no-fetch", action="store_true", help="a live day again, from the season already prepared")
    a = ap.parse_args()
    day = a.day or datetime.now(WIB).strftime("%Y-%m-%d")
    c = Chain(day)
    today = BASE / "today"
    if today.exists():
        shutil.rmtree(today)
    today.mkdir(parents=True)
    scripts = HERE.as_posix()   # forward slashes: qgis_process reads a script path as Python text

    if day.startswith("2019"):
        season_start = "2019-07-01"
        detections = [f"{WORK_GPKG.as_posix()}|layername=hotspots_snpp", f"{WORK_GPKG.as_posix()}|layername=hotspots_noaa20"]
    else:
        season_start = LIVE_SEASON_START
        season = BASE / "season" / f"detections_{day[:4]}.gpkg"
        season.parent.mkdir(parents=True, exist_ok=True)
        for csv in ([] if a.no_fetch else fetch(c, BASE / "firms")):
            c.step(f"prepare {csv.name}", f"{scripts}/prepare_firms.py",
                   {"csv": csv.as_posix(), "area": AREA, "utc_offset_h": 7, "season_gpkg": season.as_posix(),
                    "layer_name": "detections"})
        detections = [f"{season.as_posix()}|layername=detections"]

    r = c.step("fire season", f"{scripts}/fire_season_script.py",
               {"detections": detections, "area": AREA, "season_start": season_start, "season_end": day, "peat": PEAT,
                "fire_events": (today / "fire_events.gpkg").as_posix(),
                "events_on_peat": (today / "events_on_peat.gpkg").as_posix(),
                "events_off_peat": (today / "events_off_peat.gpkg").as_posix(),
                "detections_with_peat": (today / "detections.gpkg").as_posix()})
    if not r:
        c.say(f"no detections between {season_start} and {day}: no bulletin")
        sys.exit(2)
    c.step("detections per day", "qgis:statisticsbycategories",
           {"INPUT": (today / "detections.gpkg").as_posix(), "VALUES_FIELD_NAME": "peat_1",
            "CATEGORIES_FIELD_NAME": ["date_wib"], "OUTPUT": (today / "per_day.gpkg").as_posix()})
    c.step("detections per day and kabupaten", "qgis:statisticsbycategories",
           {"INPUT": (today / "detections.gpkg").as_posix(), "VALUES_FIELD_NAME": "peat_1",
            "CATEGORIES_FIELD_NAME": ["date_wib", "kabupaten"], "OUTPUT": (today / "per_day_kab.gpkg").as_posix()})
    if a.no_export:
        c.say("=== done, no export")
        return
    (BASE / "bulletins").mkdir(exist_ok=True)
    pdf = BASE / "bulletins" / f"bulletin_{day}.pdf"
    c.step("bulletin", "native:atlaslayouttopdf",
           {"LAYOUT": "Daily bulletin", "COVERAGE_LAYER": "per_day",   # without it the filter is ignored
            "FILTER_EXPRESSION": f"\"date_wib\" = to_date('{day}')",
            "DPI": 200, "TEXT_FORMAT": 1, "OUTPUT": pdf.as_posix()}, project=(BASE / "bulletin.qgz").as_posix())
    c.say(f"=== done: {pdf} ({pdf.stat().st_size:,} bytes)" if pdf.exists() else "=== no PDF written")
    if not pdf.exists():
        sys.exit(1)


if __name__ == "__main__":
    main()
