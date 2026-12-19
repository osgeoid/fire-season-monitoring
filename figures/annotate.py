"""Put marks on the screenshots of QGIS, and save them as the figures of the chapters.

  python figures/annotate.py ch01

The screenshots are in figures/raw/, made by `python qgis/shoot.py ch01`. Next to a picture of the main window is a
.json file that says where its parts are, so a mark sits on its part even when a later QGIS version moves it. The
marks are lines, numbers and letters only, without words, so the same figure serves the English and the Indonesian
chapter; the words are in the caption.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "figures" / "raw"
OUT = [ROOT / "en" / "images", ROOT / "id" / "images"]
MARK, BLUE, INK, EDGE = "#b3261e", "#1f5fbf", "#ffffff", "#8a8a8a"   # marks, second line, mark text, picture border
FONT = "C:/Windows/Fonts/segoeuib.ttf"


def mark(draw, x, y, text, r=15):
    draw.ellipse([x - r, y - r, x + r, y + r], fill=MARK, outline=INK, width=2)
    draw.text((x, y - 1), text, fill=INK, font=ImageFont.truetype(FONT, int(r * 1.25)), anchor="mm")


def save(image, name):
    image = image.convert("RGB")
    ImageDraw.Draw(image).rectangle([0, 0, image.width - 1, image.height - 1], outline=EDGE)
    for folder in OUT:
        folder.mkdir(parents=True, exist_ok=True)
        image.save(folder / name, optimize=True)
    print(f"{name}: {image.width} x {image.height}")


def plain(*names):
    for name in names:
        save(Image.open(RAW / f"{name}.png"), f"{name}.png")


def extent(chapter, picture):
    """The canvas extent a scenario wrote into figures/raw/chNN-checks.txt, as xmin ymin xmax ymax."""
    for line in (RAW / f"{chapter}-checks.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{picture} canvas extent:"):
            return [float(v) for v in line.split(":", 1)[1].split()]
    raise SystemExit(f"no canvas extent of {picture} in {chapter}-checks.txt")


def ch01():
    """114 E (red) and the equator (blue) on the map of the province; the other pictures go in as they are."""
    plain("01-sipongi", "01-zone", "01-areas", "01-project-crs", "01-save-as", "01-variables", "01-check")
    # The canvas is in EPSG:4326 when the picture is taken, so a meridian is a vertical line and the equator a
    # horizontal one.
    x0, y0, x1, y1 = extent("ch01", "01-kalteng")
    image = Image.open(RAW / "01-kalteng.png").convert("RGB")
    x, y, w, h = json.loads((RAW / "01-kalteng.json").read_text(encoding="utf-8"))["canvas"]
    draw = ImageDraw.Draw(image)
    px = x + (114.0 - x0) / (x1 - x0) * w
    py = y + (y1 - 0.0) / (y1 - y0) * h
    draw.line([px, y + 4, px, y + h - 4], fill=MARK, width=3)
    draw.line([x + 4, py, x + w - 4, py], fill=BLUE, width=3)
    save(image, "01-kalteng.png")


def ch02():
    plain(*sorted(p.stem for p in RAW.glob("02-*.png")))


def ch03():
    plain(*sorted(p.stem for p in RAW.glob("03-*.png")))



def ch04():
    plain(*sorted(p.stem for p in RAW.glob("04-*.png")))


def ch05():
    plain(*sorted(p.stem for p in RAW.glob("05-*.png")))


def ch06():
    plain(*sorted(p.stem for p in RAW.glob("06-*.png")))


def ch07():
    plain(*sorted(p.stem for p in RAW.glob("07-*.png")))


def ch08():
    plain(*sorted(p.stem for p in RAW.glob("08-*.png")))


def ch09():
    plain(*sorted(p.stem for p in RAW.glob("09-*.png")))


def ch10():
    plain(*sorted(p.stem for p in RAW.glob("10-*.png")))


def ch11():
    plain(*sorted(p.stem for p in RAW.glob("11-*.png")))


def ch12():
    plain(*sorted(p.stem for p in RAW.glob("12-*.png")))


def ch13():
    plain(*sorted(p.stem for p in RAW.glob("13-*.png")))


def ch14():
    plain(*sorted(p.stem for p in RAW.glob("14-*.png")))


def ch15():
    plain(*sorted(p.stem for p in RAW.glob("15-*.png")))


def ch16():
    plain(*sorted(p.stem for p in RAW.glob("16-*.png")))


def ch17():
    plain(*sorted(p.stem for p in RAW.glob("17-*.png")))


def ch18():
    plain(*sorted(p.stem for p in RAW.glob("18-*.png")))


if __name__ == "__main__":
    for name in sys.argv[1:]:
        globals()[name]()
