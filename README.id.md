# Templat tutorial

Titik awal untuk tutorial dari [OSGeo Indonesia](https://osgeo.id/): situs web dwibahasa (Bahasa Indonesia
dan bahasa Inggris) berisi bab-bab berupa notebook Jupyter atau halaman biasa, dengan gaya osgeo.id, dan
diterbitkan melalui GitHub Pages. Penulis cukup menulis bab; templat mengurus menu, pengalih bahasa,
kotak-kotak, pemeriksaan, dan penerbitan.

English: [README.md](README.md). Lihat contohnya: [osgeo.id/tutorial-template](https://osgeo.id/tutorial-template/).

## Memulai sebuah tutorial

1. Di GitHub, pilih **Use this template > Create a new repository** (di organisasi osgeoid atau akun Anda sendiri).
2. Clone repositorinya, lalu siapkan sekali saja:

   ```bash
   python tools/init_tutorial.py
   ```

   Skrip ini menanyakan judul dalam kedua bahasa dan nama repositori, lalu menuliskannya di semua tempat
   yang memerlukannya. Tambahkan `--remove-examples` untuk menghapus dua bab contoh.
3. Buat environment: `conda env create -f environment.yml`, lalu tambahkan paket yang diperlukan bab-bab Anda.
4. Mulai sebuah bab: `python tools/new_chapter.py 01 data "Mengambil data" --lang id` (tanpa `--lang id`
   untuk menulis dalam bahasa Inggris lebih dulu). Nomornya adalah urutan bab dalam tutorial: pakai `01`
   jika bab contoh sudah dihapus, atau `03` jika masih ada.
5. Tulis babnya, jalankan dari atas ke bawah, dan lihat situsnya sambil bekerja: `python tools/site.py preview`.
6. Push. Di **Settings > Pages** repositori, atur **Source** menjadi **GitHub Actions** sekali saja; setelah
   itu setiap push ke `main` menerbitkan situsnya.

Alat-alat ini memerlukan Python dengan `pyyaml`, dan [Quarto](https://quarto.org/docs/get-started/) 1.11 atau
lebih baru di PATH.

## Isi templat

| Bagian | Fungsinya | Letaknya |
|---|---|---|
| Satu daftar bab | Judul dan urutan dalam kedua bahasa, dalam satu file. Menu, sidebar, dan tabel bab di halaman beranda dibuat dari file ini | `tutorial.yml`, `tools/prepare.py` |
| Bahasa yang belum tersedia | Bab yang baru ditulis dalam satu bahasa mendapat halaman di bahasa lainnya yang menyatakan hal itu dan menautkan ke versi yang ada, dan ditandai di menu | `tools/prepare.py`, `assets/i18n.lua` |
| Pengalih bahasa | Tombol EN/ID membuka bab yang sama dalam bahasa lainnya; alamat utama mengarahkan pembaca ke bahasa peramban mereka | `assets/i18n.lua`, `assets/html/lang-switcher.html`, `index.qmd` |
| Pelacakan terjemahan | Setiap terjemahan mencatat versi sumber yang diterjemahkannya. Jika sumbernya berubah, terjemahan itu ditandai usang dan halamannya menampilkan pemberitahuan | `tools/translations.py`, `assets/translation-status.lua` |
| Kotak dari teks biasa | Pembuka tebal ("**Tujuan pembelajaran.**", "**Sel lambat**", "**Lihat dulu sebelum lanjut.**" dan padanan bahasa Inggrisnya) menjadi kotak berwarna di situs; notebook tetap berisi teks biasa | `assets/callouts.lua` |
| Sekilas | Apa yang dibangun bab, apa yang diperlukan, berapa lama waktunya, dan tingkatnya, dari front matter, dalam bahasa halaman | `assets/glance.lua` |
| Ledger sumber | Setiap fakta yang tidak dihitung di dalam bab memiliki baris MEASURED atau CITED; "ledger L1" dalam teks menaut ke baris itu di halaman sumber | `ledger.md`, `assets/ledger-links.lua` |
| Kerangka bab | Bab baru dengan bagian-bagian standar, dalam salah satu bahasa | `tools/new_chapter.py` |
| Pemeriksaan | Tautan dan jangkar yang rusak, tautan bahasa yang hilang, gambar tanpa teks alternatif, notebook yang terlalu besar | `tools/check_site.py`, `tools/check_size.py` |
| Penerbitan | Merender, memeriksa, dan menerbitkan pada setiap push ke `main`; membangun dan memeriksa pull request tanpa menerbitkannya | `.github/workflows/publish.yml` |
| Tampilan osgeo.id | Huruf, warna, navbar, dan footer osgeo.id | `assets/` |
| Statistik pengunjung | Banner persetujuan dan Google Analytics osgeo.id, dimuat dari osgeo.id sendiri, sehingga satu pilihan berlaku untuk seluruh situs dan Analytics menampilkan total per tutorial. Dikelola di [osgeoid.github.io](https://github.com/osgeoid/osgeoid.github.io/blob/master/assets/js/consent.js); tidak perlu disiapkan. Hanya berjalan di osgeo.id, tidak di pratinjau | `_quarto.yml` (`include-after-body`) |

## Cara kerjanya

```
tutorial.yml        judul dan urutan bab                              (Anda sunting)
en/, id/            bab-bab: NN-nama.ipynb atau NN-nama.qmd           (Anda sunting)
ledger.md           sumber fakta dan angka                            (Anda sunting)
sample-data/        file kecil yang dibaca bab-bab                    (Anda sunting)
tools/prepare.py    menulis menu, halaman pengganti, halaman sumber   (berjalan sebelum setiap render)
tools/site.py       prepare + render + pemeriksaan                    (yang Anda jalankan)
assets/             tampilan dan perilaku situs                       (jarang disunting)
```

Situs web tidak pernah menjalankan kode: bab disimpan bersama keluarannya, dan Quarto hanya memformatnya.
Karena itu alur kerja penerbitan tidak memerlukan data maupun perangkat lunak bab-bab Anda.

## Bekerja di folder yang tersinkron ke cloud

Jika repositori berada di OneDrive, Dropbox, atau Google Drive, render di luar folder itu:
`python tools/site.py render --outside D:/build/tutorial-saya`. Saat merender, Quarto menulis ribuan file
kecil, dan klien sinkronisasi yang mengunggahnya pada waktu yang sama memperlambat keduanya. Dengan alasan
yang sama, simpan data dan keluaran besar di luar folder yang tersinkron.

## Kontribusi dan lisensi

Cara menulis, menerjemahkan, dan memeriksa dijelaskan di [CONTRIBUTING.id.md](CONTRIBUTING.id.md) dan di
Bab 2 contoh. Kode berlisensi [Mozilla Public License 2.0](LICENSE); teks dan gambar berlisensi [CC BY 4.0](LICENSE-CONTENT.md).
