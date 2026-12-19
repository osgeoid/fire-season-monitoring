# QGIS Advanced: Automated Fire Season Monitoring

A tutorial by [OSGeo Indonesia](https://osgeo.id/): an advanced course in QGIS, end to end, on one real question.
**What did the satellites see in the 2019 fire season of Kalimantan Tengah, where and when did it burn, what burned
and where did the smoke go, and can QGIS report it every day by itself?** The reader loads a year of satellite
hotspots at the scale of hundreds of thousands of rows, groups them into fire events, lays them over peat, maps burn
scars from Sentinel-2, follows the smoke downwind with ERA5 wind, and ends with a chain that makes a bulletin every day
with no one at the keyboard, tiles for the web, and a review of the season. No plugins: only what QGIS installs.
Bahasa Indonesia: [README.id.md](README.id.md).

**Read it at [osgeo.id/fire-season-monitoring](https://osgeo.id/fire-season-monitoring/)**, in English or Bahasa
Indonesia.

**Both editions are complete**: 18 chapters in five parts, 60 minutes to 2.5 hours each, about 26.5 hours in all. The
Indonesian edition is translated from the English and is waiting for review. Each chapter starts where the one before
ends:

| Part | | Chapter | Bahasa Indonesia |
|---|---|---|---|
| I. Data at scale | 1 | [The question and the project](en/01-question-and-project.qmd) | Pertanyaan dan proyeknya |
|  | 2 | [A season of hotspots](en/02-season-of-hotspots.qmd) | Satu musim titik panas |
|  | 3 | [What a hotspot is](en/03-what-a-hotspot-is.qmd) | Apa itu titik panas |
| II. Space and time | 4 | [Hotspots through time](en/04-hotspots-through-time.qmd) | Titik panas dari waktu ke waktu |
|  | 5 | [From hotspots to fire events](en/05-hotspots-to-fire-events.qmd) | Dari titik panas ke kejadian kebakaran |
|  | 6 | [Describing fire events](en/06-describing-fire-events.qmd) | Mendeskripsikan kejadian kebakaran |
|  | 7 | [Fire on peat](en/07-fire-on-peat.qmd) | Api di lahan gambut |
| III. Imagery and climate | 8 | [Finding Sentinel-2](en/08-finding-sentinel-2.qmd) | Mencari Sentinel-2 |
|  | 9 | [Burn scars](en/09-burn-scars.qmd) | Bekas terbakar |
|  | 10 | [Wind and rain as meshes](en/10-wind-and-rain-as-meshes.qmd) | Angin dan hujan sebagai mesh |
|  | 11 | [Where the smoke goes](en/11-where-the-smoke-goes.qmd) | Ke mana asap pergi |
| IV. Automation | 12 | [Models that decide](en/12-models-that-decide.qmd) | Model yang mengambil keputusan |
|  | 13 | [Python in QGIS](en/13-python-in-qgis.qmd) | Python di QGIS |
|  | 14 | [Without the window](en/14-without-the-window.qmd) | Tanpa jendela |
|  | 15 | [The daily bulletin](en/15-daily-bulletin.qmd) | Buletin harian |
| V. Sharing and limits | 16 | [Tiles for the web](en/16-tiles-for-the-web.qmd) | Tile untuk web |
|  | 17 | [When it gets slow](en/17-when-it-gets-slow.qmd) | Ketika menjadi lambat |
|  | 18 | [A season in review](en/18-season-in-review.qmd) | Tinjauan satu musim |

The tutorial is written in English first; the Indonesian edition is translated from it, with the names of the QGIS
interface left in English as they appear in the pictures.

## Who it is for

Users who know QGIS well: who can join, filter, write an expression and build a simple model, and want to make QGIS
work at scale and on its own. Analysts of disaster, forestry and environment agencies, and students of remote sensing
and geography. If the field calculator and Processing are new to you, start with
[QGIS Intermediate: Health Accessibility](https://osgeo.id/health-accessibility/).

## What it is, and is not

- **A course, not a fire report.** The maps teach a method on open data. A hotspot is a pixel in which a sensor saw
  heat, not a mapped fire, and the counts are not an official assessment of the 2019 fires.
- **One season, one product.** Every chapter works on the same province and season and builds on the chapter before
  it.
- **Every chapter ends with a check**: a number the reader should get, reached a second way.
- **Every number has a source.** Every number in the text was measured by a script in QGIS 4.4.0 or cited to a
  primary source, and every picture was taken by a script in a fresh QGIS profile.
- **No plugins.** Only what QGIS installs.

## Following the chapters

1. **Install [QGIS](https://qgis.org/) 4.4.** The chapters were made with QGIS 4.4.0 on Windows 11.
2. **Download this repository** (on GitHub: **Code > Download ZIP**). The data of the chapters is in `sample-data/`;
   only the Sentinel-2 images of Chapters 8 and 9 are read from the web, at the time of use.
3. **Open the chapter pages** on the website, or the `.qmd` files in `en/`, and follow them in QGIS, in order: each
   chapter starts from the project `kalteng.qgz` as the chapter before it saved it.
4. **Check each chapter's Checkpoint** before going on. If a number differs, the Troubleshooting table of the chapter
   lists the usual causes; otherwise, please open an issue.

## Where the numbers come from

Every number and fact in the chapters comes from a row of [`ledger.md`](ledger.md), published as the sources page of
the website. Each row says how a fact was measured, with which script and when, or where and when it was read.

## Repository layout

| Path | What it holds |
|---|---|
| `en/`, `id/` | the chapters and the home pages, in English and Bahasa Indonesia |
| `tutorial.yml` | chapter titles, summaries, parts and order in both languages; menus and chapter tables are built from it |
| `ledger.md` | the source ledger |
| `sample-data/` | the data of the chapters and the scripts that made and measured them (`make_*.py`, `check_sample.py`, `check_era5.py`, `rank_provinces.py`) |
| `qgis/` | the scripts behind the numbers and pictures: `check_chNN.py` measures what a chapter states (run with the Python of QGIS); `shoot.py` starts QGIS with a clean profile and runs `shots_chNN.py` in it to take the screenshots; `model_ch12.py` builds the two models of Chapter 12; `fire_season_script.py` is the Processing script of Chapter 13; `prepare_firms.py`, `daily.py` and `daily.bat` are the daily chain of Chapters 14 and 15, and `bulletin_ch15.py` builds its print layout |
| `figures/` | `hero.py`, which draws the image at the top of the home pages from `sample-data/`; `annotate.py`, which marks some of the screenshots that `qgis/shoot.py` writes to `figures/raw/` and writes them to `en/images/` and `id/images/`; the notes of each screenshot run, `figures/raw/chNN-checks.txt` |
| `tools/` | the site tools (`site.py`, `prepare.py`, `check_site.py`, `check_size.py`), and `translations.py` |
| `.github/workflows/` | `publish.yml`, which renders the chapters and publishes the site |
| `_quarto.yml`, `index.qmd`, `assets/` | the website, in the structure and style of [osgeo.id](https://osgeo.id/) |

To build the website yourself: `python tools/site.py render` (Quarto 1.11 or later and Python with `pyyaml`; add
`--outside <folder>` when the repository sits in a cloud-synced folder), or `python tools/site.py preview` while
writing. It must end with `check_site: ok`.

## Contributing

Corrections and translations are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Questions and corrections:
[issues](https://github.com/osgeoid/fire-season-monitoring/issues).

## Licence and citation

Code under the [Mozilla Public License 2.0](LICENSE); text and figures under [CC BY 4.0](LICENSE-CONTENT.md). The
data keep their own terms, listed on the home page and the sources page. To cite the tutorial, use
[CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

Maintained by Benny Istanto for OSGeo Indonesia.
