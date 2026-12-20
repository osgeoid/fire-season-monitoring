# QGIS Tingkat Lanjut: Pemantauan Musim Kebakaran Otomatis

Tutorial dari [OSGeo Indonesia](https://osgeo.id/): kursus QGIS tingkat lanjut, dari awal sampai akhir, tentang satu
pertanyaan nyata. **Apa yang dilihat satelit pada musim kebakaran 2019 di Kalimantan Tengah, di mana dan kapan terjadi
kebakaran, apa yang terbakar dan ke mana asapnya pergi, dan dapatkah QGIS melaporkannya setiap hari dengan
sendirinya?** Pembaca memuat titik panas satelit selama setahun, ratusan ribu baris, mengelompokkannya menjadi kejadian
kebakaran, menumpangkannya pada gambut, memetakan bekas terbakar dari Sentinel-2, mengikuti asap searah angin ERA5, dan
mengakhirinya dengan rantai yang membuat buletin setiap hari tanpa ada yang duduk di depan keyboard, tile untuk web,
dan tinjauan satu musim. Tanpa plugin: hanya yang dipasang oleh QGIS.
English: [README.md](README.md).

**Baca di [osgeo.id/fire-season-monitoring](https://osgeo.id/fire-season-monitoring/)**, dalam bahasa Inggris atau
bahasa Indonesia.

**Kedua edisi sudah lengkap**: 18 bab dalam lima bagian, 60 menit sampai 2,5 jam per bab, sekitar 26,5 jam
seluruhnya. Edisi bahasa Indonesia diterjemahkan dari edisi bahasa Inggris dan menunggu ditinjau. Setiap bab dimulai
dari tempat bab sebelumnya berakhir:

| Bagian | | Bab | English |
|---|---|---|---|
| I. Data dalam skala besar | 1 | Pertanyaan dan proyeknya | [The question and the project](en/01-question-and-project.qmd) |
|  | 2 | Satu musim titik panas | [A season of hotspots](en/02-season-of-hotspots.qmd) |
|  | 3 | Apa itu titik panas | [What a hotspot is](en/03-what-a-hotspot-is.qmd) |
| II. Ruang dan waktu | 4 | Titik panas dari waktu ke waktu | [Hotspots through time](en/04-hotspots-through-time.qmd) |
|  | 5 | Dari titik panas ke kejadian kebakaran | [From hotspots to fire events](en/05-hotspots-to-fire-events.qmd) |
|  | 6 | Mendeskripsikan kejadian kebakaran | [Describing fire events](en/06-describing-fire-events.qmd) |
|  | 7 | Api di lahan gambut | [Fire on peat](en/07-fire-on-peat.qmd) |
| III. Citra dan iklim | 8 | Mencari Sentinel-2 | [Finding Sentinel-2](en/08-finding-sentinel-2.qmd) |
|  | 9 | Bekas terbakar | [Burn scars](en/09-burn-scars.qmd) |
|  | 10 | Angin dan hujan sebagai mesh | [Wind and rain as meshes](en/10-wind-and-rain-as-meshes.qmd) |
|  | 11 | Ke mana asap pergi | [Where the smoke goes](en/11-where-the-smoke-goes.qmd) |
| IV. Otomatisasi | 12 | Model yang mengambil keputusan | [Models that decide](en/12-models-that-decide.qmd) |
|  | 13 | Python di QGIS | [Python in QGIS](en/13-python-in-qgis.qmd) |
|  | 14 | Tanpa jendela | [Without the window](en/14-without-the-window.qmd) |
|  | 15 | Buletin harian | [The daily bulletin](en/15-daily-bulletin.qmd) |
| V. Berbagi dan batasan | 16 | Tile untuk web | [Tiles for the web](en/16-tiles-for-the-web.qmd) |
|  | 17 | Ketika menjadi lambat | [When it gets slow](en/17-when-it-gets-slow.qmd) |
|  | 18 | Tinjauan satu musim | [A season in review](en/18-season-in-review.qmd) |

Tutorial ini ditulis dalam bahasa Inggris lebih dahulu; edisi bahasa Indonesia diterjemahkan darinya, dengan nama
antarmuka QGIS tetap dalam bahasa Inggris seperti yang tampak di gambar.

## Untuk siapa

Pengguna yang sudah menguasai QGIS: yang bisa melakukan join, memfilter, menulis ekspresi, dan membangun model
sederhana, dan ingin membuat QGIS bekerja dalam skala besar dan dengan sendirinya. Analis di instansi kebencanaan,
kehutanan, dan lingkungan hidup, serta mahasiswa penginderaan jauh dan geografi. Jika field calculator dan Processing
masih baru bagi Anda, mulailah dengan
[QGIS Tingkat Menengah: Aksesibilitas Kesehatan](https://osgeo.id/health-accessibility/id/).

## Cakupan dan batasan

- **Kursus, bukan laporan kebakaran.** Peta-petanya mengajarkan sebuah metode dengan data terbuka. Titik panas adalah
  piksel tempat sensor melihat panas, bukan kebakaran yang dipetakan, dan angka-angkanya bukan penilaian resmi atas
  kebakaran 2019.
- **Satu musim, satu produk.** Setiap bab mengerjakan provinsi dan musim yang sama dan dibangun di atas bab
  sebelumnya.
- **Setiap bab diakhiri pemeriksaan**: sebuah angka yang seharusnya didapat pembaca, dicapai dengan cara kedua.
- **Setiap angka ada sumbernya.** Setiap angka dalam teks diukur dengan skrip di QGIS 4.4.0 atau dikutip dari sumber
  primer, dan setiap gambar diambil oleh skrip di profil QGIS yang baru.
- **Tanpa plugin.** Hanya yang dipasang oleh QGIS.

## Mengikuti bab-babnya

1. **Pasang [QGIS](https://qgis.org/) 4.4.** Bab-bab ini dibuat dengan QGIS 4.4.0 di Windows 11.
2. **Unduh repositori ini** (di GitHub: **Code > Download ZIP**). Data bab-babnya ada di `sample-data/`; hanya citra
   Sentinel-2 di Bab 8 dan 9 yang dibaca dari web, pada saat dipakai.
3. **Buka halaman bab** di situs web, atau file `.qmd` di `id/` atau `en/`, dan ikuti di QGIS secara berurutan: setiap bab
   dimulai dari proyek `kalteng.qgz` seperti yang disimpan bab sebelumnya.
4. **Periksa Checkpoint setiap bab** sebelum lanjut. Jika sebuah angka berbeda, tabel Pemecahan masalah di bab itu
   memuat penyebab yang biasa; jika tidak membantu, silakan buka issue.

## Asal angka

Setiap angka dan fakta dalam bab berasal dari satu baris di [`ledger.md`](ledger.md), yang diterbitkan sebagai
halaman sumber di situs web. Setiap baris menjelaskan bagaimana sebuah fakta diukur, dengan skrip apa dan kapan, atau
di mana dan kapan sumbernya dibaca.

## Isi repositori

| Lokasi | Isinya |
|---|---|
| `en/`, `id/` | bab-bab dan halaman beranda, dalam bahasa Inggris dan bahasa Indonesia |
| `tutorial.yml` | judul, ringkasan, bagian, dan urutan bab dalam kedua bahasa; menu dan tabel bab dibangun darinya |
| `ledger.md` | ledger sumber |
| `sample-data/` | data bab-bab ini dan skrip yang membuat dan mengukurnya (`make_*.py`, `check_sample.py`, `check_era5.py`, `rank_provinces.py`) |
| `qgis/` | skrip di balik angka dan gambar: `check_chNN.py` mengukur apa yang dinyatakan sebuah bab (dijalankan dengan Python dari QGIS); `shoot.py` menjalankan QGIS dengan profil bersih dan menjalankan `shots_chNN.py` di dalamnya untuk mengambil tangkapan layar; `model_ch12.py` membangun kedua model Bab 12; `fire_season_script.py` adalah skrip Processing Bab 13; `prepare_firms.py`, `daily.py`, dan `daily.bat` adalah rantai harian Bab 14 dan 15, dan `bulletin_ch15.py` membangun layout cetaknya |
| `figures/` | `hero.py`, yang menggambar citra di bagian atas halaman beranda dari `sample-data/`; `annotate.py`, yang menandai sebagian tangkapan layar yang ditulis `qgis/shoot.py` ke `figures/raw/` dan menulisnya ke `en/images/` dan `id/images/`; catatan setiap pengambilan tangkapan layar, `figures/raw/chNN-checks.txt` |
| `tools/` | skrip situs (`site.py`, `prepare.py`, `check_site.py`, `check_size.py`), dan `translations.py` |
| `.github/workflows/` | `publish.yml`, yang merender bab-bab dan menerbitkan situs |
| `_quarto.yml`, `index.qmd`, `assets/` | situs web, dengan struktur dan gaya [osgeo.id](https://osgeo.id/) |

Untuk membangun situs sendiri: `python tools/site.py render` (Quarto 1.11 atau lebih baru dan Python dengan `pyyaml`;
tambahkan `--outside <folder>` jika repositori berada di folder yang disinkronkan ke cloud), atau
`python tools/site.py preview` selama menulis. Hasilnya harus diakhiri dengan `check_site: ok`.

## Berkontribusi

Koreksi dan terjemahan sangat diterima: lihat [CONTRIBUTING.id.md](CONTRIBUTING.id.md). Pertanyaan dan koreksi:
[issues](https://github.com/osgeoid/fire-season-monitoring/issues).

## Lisensi dan sitasi

Kode berlisensi [Mozilla Public License 2.0](LICENSE); teks dan gambar berlisensi [CC BY 4.0](LICENSE-CONTENT.md).
Data mengikuti ketentuannya masing-masing, yang tercantum di halaman beranda dan halaman sumber. Untuk mengutip
tutorial ini, gunakan [CITATION.cff](CITATION.cff) ("Cite this repository" di GitHub).

Dikelola oleh Benny Istanto untuk OSGeo Indonesia.
