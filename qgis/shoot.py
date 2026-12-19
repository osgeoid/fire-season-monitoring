"""Take the screenshots of a chapter: start the real QGIS with a clean profile and run a scenario in it.

  python qgis/shoot.py ch01            runs qgis/shots_ch01.py, pictures go to figures/raw/

QGIS starts with a new, empty user profile in a temporary folder, so the pictures show what a reader sees
after a fresh install, and the author's own profile is never touched. The profile is seeded with two
settings: the drives of this computer are hidden from the Browser panel (their names are private), and the
news on the welcome page is switched off (it changes every week). QGIS starts in the temporary folder, because the
GRASS log prints the folder it runs in, and the folder of this repository holds the name of the user.

Plain Python is enough for this file; the scenario itself runs inside QGIS.
"""
import os
import shutil
import string
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OSGEO4W = Path(os.environ.get("OSGEO4W_ROOT", Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "OSGeo4W"))
QGIS = OSGEO4W / "bin" / "qgis-bin.exe"

SEED = """[browser]
hiddenPaths={drives}

[app]
news-feed\\items\\httpsfeedqgisorg\\disabled=true

[locale]
overrideFlag=true
userLocale=en_US
globalLocale=en_US
"""


def main() -> None:
    name = sys.argv[1]
    scenario = HERE / f"shots_{name}.py"
    assert scenario.exists(), scenario
    out = HERE.parent / "figures" / "raw"
    out.mkdir(parents=True, exist_ok=True)
    profiles = Path(tempfile.mkdtemp(prefix="qgis-shots-"))
    ini = profiles / "profiles" / "default" / "QGIS" / "QGIS4.ini"
    ini.parent.mkdir(parents=True)
    drives = ", ".join(f"{d}:/" for d in string.ascii_uppercase if Path(f"{d}:/").exists())
    ini.write_text(SEED.format(drives=drives), encoding="utf-8")
    env = dict(os.environ, SHOT_OUT=str(out), SHOT_LIB=str(HERE), SHOT_WORK=str(profiles / "work"), SHOT_NAME=name)
    (profiles / "work").mkdir()
    try:
        subprocess.run([str(QGIS), "--nologo", "--noversioncheck", "--profiles-path", str(profiles),
                        "--code", str(scenario)], env=env, cwd=str(profiles), timeout=int(os.environ.get("SHOT_TIMEOUT", "300")), check=True)
    finally:
        shutil.rmtree(profiles, ignore_errors=True)
    log = out / f"{name}.log"
    print(log.read_text(encoding="utf-8") if log.exists() else "no log written: the scenario did not finish")


if __name__ == "__main__":
    main()
