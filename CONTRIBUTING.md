# Contributing

Thank you for helping. Corrections, new chapters and translations are all welcome, in English or Bahasa
Indonesia. Bahasa Indonesia: [CONTRIBUTING.id.md](CONTRIBUTING.id.md).

For a small fix (a typo, a broken link), edit the file on GitHub and open a pull request. For anything
larger, open an issue first so the work is not done twice.

## Set up

```bash
git clone https://github.com/osgeoid/fire-season-monitoring.git
cd fire-season-monitoring
conda env create -f environment.yml
conda activate fire-season-monitoring
python tools/site.py preview
```

You also need [Quarto](https://quarto.org/docs/get-started/) 1.11 or later on your PATH. `preview` opens
the site in your browser and reloads it as you save.

## Write or change a chapter

- Start a new chapter as `en/NN-name.qmd` and add its slug, title and summary to `tutorial.yml`.
- Follow the shape of the existing chapters (Chapter 7 is a typical one): front matter with `glance`, learning
  objectives, numbered sections, a section "Check: ..." that reaches a number a second way, a checkpoint at the end,
  troubleshooting, what comes next.
- **Use plain titles.** The titles of the tutorial, chapters, sections, maps and charts name the subject or the
  method: "Burn scars", not "Scars on the land". No poetic titles, metaphors or wordplay. File names follow the
  title.
- **Measure it or cite it.** Every number and fact comes from a row of `ledger.md`, cited in the text as
  "ledger L1". A measured row names its script, usually `qgis/check_chNN.py`. Add the row first, then the sentence.
- The check scripts run with the Python of QGIS, which has PyQGIS (on Windows, OSGeo4W's
  `python-qgis.bat qgis/check_chNN.py`). They write to the folder named by the variable `FIRE_WORK` (by default
  `fire-season-monitoring` in the system's temporary folder), and most need the GeoPackage `kalteng.gpkg` that
  `qgis/check_ch03.py` writes there, so run them in chapter order. The models of Chapter 12, the script of
  Chapter 13 and the layout of Chapter 15 are built by `qgis/model_ch12.py`, `qgis/fire_season_script.py` and
  `qgis/bulletin_ch15.py`, which the checks and the screenshots both use: change them there.
- Screenshots are taken by script in a clean QGIS profile: `python qgis/shoot.py chNN` runs `qgis/shots_chNN.py`,
  then `python figures/annotate.py chNN` writes `en/images/` and `id/images/`. Give every figure alternative text
  (`fig-alt`). `python figures/hero.py` draws the image at the top of the home pages.
- Keep data out of the repository, apart from the small files in `sample-data/` and the scripts that made them.

## Correct or extend the translation

The Indonesian chapters are in `id/`, with the same file names as the English ones in `en/`. Keep the conventions of
the existing chapters: QGIS menu and tool names in English and in bold, as on the screen; numbers in the text with a
decimal comma and a thousands dot (181.386 deteksi; 48,1%); times in the text with a dot (pukul 00.32 WIB);
`ledger Lnn` as it is.

1. `python tools/translations.py` lists every chapter and the state of its translation: current, stale, unstamped or
   missing.
2. To correct a sentence, edit the chapter in `id/` directly.
3. To bring a stale translation up to date, compare the English with its previous version (`git log -p` on the file
   lists its changes; start from those made after the last stamp), update the translation, then record which version
   you translated: `python tools/translations.py stamp id/NN-name`.

A new chapter is started with `python tools/translations.py start id/NN-name`, which copies the English, translated in
place and stamped as above. Add its Indonesian title and summary to `tutorial.yml`.

## Before opening a pull request

```bash
python tools/site.py render
```

This prepares the generated pages, checks notebook sizes, renders the site and checks it. It should end
with `check_site: ok`. The same checks run on GitHub for every pull request.

## Files you should not edit

`tools/prepare.py` writes these before every render, and they are not committed: `_nav.yml`,
`_translation-status.json`, `en/_chapters.md`, `id/_chapters.md`, `en/untranslated/`,
`id/untranslated/`, `en/sources.qmd`, `id/sources.qmd`. Edit `tutorial.yml` and `ledger.md` instead.
