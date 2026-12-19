# Licence of the tutorial text and figures

The code in this repository (the code cells of the chapters, `tools/`, `assets/*.lua` and the other
scripts) is under the Mozilla Public License 2.0 in [`LICENSE`](LICENSE).

The text of the chapters and pages, and the figures they contain, are under the
**Creative Commons Attribution 4.0 International licence (CC BY 4.0)**: you may share and adapt them for
any purpose, provided you give appropriate credit, link to the licence and say whether you made changes.

- Summary: <https://creativecommons.org/licenses/by/4.0/>
- Full legal text: <https://creativecommons.org/licenses/by/4.0/legalcode>

Suggested credit: "From *QGIS Advanced: Automated Fire Season Monitoring* by Benny Istanto, https://osgeo.id/fire-season-monitoring/,
CC BY 4.0."

The OSGeo Indonesia logo and emblem in `assets/brand/` and the fonts in `assets/fonts/` are not covered
by either licence: the fonts keep their own licences (the `OFL-*.txt` files next to them), and the logo
belongs to OSGeo Indonesia.

## Data in `sample-data/`

The data files keep the terms of their sources and are not covered by the two licences above.

`kalteng_boundaries.gpkg` is made from the administrative boundaries of Badan Informasi Geospasial (BIG), release
2026-06-01, simplified to about 22 m as one coverage (ledger L1). It may be used for **non-commercial purposes
only**, with credit to BIG; this is the maintainer's understanding of BIG's terms, because the files carry no
written licence (ledger L2). The CC BY 4.0 licence of the text, which also allows commercial use, does not extend
to this file. Boundaries with the status "Batas Indikatif" are not a legal reference. For any other use, get the
data from BIG and ask BIG.

`firms_modis_2019.csv`, `firms_viirs_snpp_2019.csv` and `firms_viirs_noaa20_2019.csv` are cut, unchanged, from the
active fire data of NASA's Fire Information for Resource Management System (FIRMS) (ledger L3), NASA open data
provided "as is" (ledger L4). We acknowledge the use of data and/or imagery from NASA's Fire Information for
Resource Management System (FIRMS) (https://earthdata.nasa.gov/firms), part of NASA's Land, Atmosphere Near
real-time Capability for Earth observations (LANCE) (https://earthdata.nasa.gov/lance) and NASA's Earth Science
Data and Information System (ESDIS). Products: MCD14ML (doi:10.5067/FIRMS/MODIS/MCD14ML), VNP14IMG
(doi:10.5067/VIIRS/VNP14IMG.002) and VJ114IMG (doi:10.5067/VIIRS/VJ114IMG.002).

`kalteng_peat_cifor.tif` is cut, unchanged, from the peat extent of Tropical and Subtropical Wetlands Distribution,
version 2.1, CIFOR (ledger L7), under CC BY 4.0 (ledger L8). Credit: Gumbricht, T., Román-Cuesta, R.M., Verchot,
L.V., Herold, M., Wittmann, F., Householder, E., Herold, N., Murdiyarso, D. (2025). Tropical and Subtropical
Wetlands Distribution, version 2.1. Center for International Forestry Research (CIFOR),
doi:10.17528/CIFOR/DATA.00058. It is a modelled map, not Indonesia's official peat map (ledger L9).

`sipongi_luas_kebakaran.csv` copies the burned area per province and year published by SiPongi, Kementerian
Kehutanan, as it stood on 18 December 2026 (ledger L10, L11). Source: SIPONGI KEMENHUT. No terms of use were found;
the figures are used here with credit, for teaching, and are not covered by the CC BY 4.0 of this tutorial.
SiPongi revises its figures, so newer values may differ.

`kalteng_era5_wind_2019.nc` and `kalteng_era5_rain_2019.nc` are cut from ERA5 hourly data on single levels
(ledger L12, L13), CC BY 4.0. Contains modified Copernicus Climate Change Service information 2019. Hersbach, H. et
al. (2020), The ERA5 global reanalysis, doi:10.1002/qj.3803; dataset doi:10.24381/cds.adbb2d47; read from the
ARCO-ERA5 copy of Google Research. Neither the European Commission nor ECMWF is responsible for any use of this
information.

`kalteng_population_2019.tif` is cut from WorldPop, Indonesia 2019, release R2025A (ledger L14, L15), CC BY 4.0,
DOI 10.5258/SOTON/WP00839.

`kalteng_landcover_2020.tif` is resampled from ESA WorldCover 2020 v100 (ledger L14, L15), CC BY 4.0: © ESA
WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium.
Zanaga, D. et al. (2021), ESA WorldCover 10 m 2020 v100, doi:10.5281/zenodo.5571936.

Sentinel-2 images are not in `sample-data/`: chapters 8 and 9 read them from Earth Search, the Element 84 copy
on AWS, at the time of use. Copernicus Sentinel data are free, full and open (ledger L34). The figures and numbers
of chapters 8 and 9 contain modified Copernicus Sentinel data 2019.
