# Serah terima pekerjaan

[Beranda](../../README.md) · [Indeks](../README.md) · [Keputusan](keputusan.md) · [Rencana](rencana.md)

## Posisi terakhir — 19 Desember 2026

| Bagian | Kondisi |
| --- | --- |
| Tahap | Tahap 1 sampai 5 lulus pengujian lokal. [README](../../README.md) memuat langkah penyiapan. [Panduan lingkungan](../operasi/lingkungan.md) memuat versi dan perintah tanpa Make. |
| Masukan | [Data.xlsx](../../Data/Data.xlsx) dibaca dari server. Teks sel menjadi URL sumber. B34 dilaporkan dan dilewati. [Inventaris](../sumber/inventaris.md) memuat pembanding. |
| Hasil | [API](../../backend/openapi.json) dan [halaman Sumber](../../frontend/src/features/sources/SourcesPage.tsx) mendukung impor, daftar dan penambahan URL. Kunci unik PostgreSQL mencegah duplikasi. |
| Pemantauan | Layanan lokal `eproc-autofetch.service` aktif dan diaktifkan untuk mulai otomatis. DeepSeek hanya untuk usulan aturan dengan anggaran Rp1.000 per bulan. |
| Bukti | [Uji URL baru](pengujian.md#uji-url-baru) lulus dengan domain simulasi. [Pemeriksaan nyata](../sumber/hasil-2026-12-19.md) mencatat 7.700 paket pada 54 sumber: 16 lengkap, 30 parsial, 7 memerlukan akses dan 1 gagal. |
| Batas | Belum ada verifikasi dua siklus pada domain nyata baru tanpa adaptor. Pengujian akun vendor asli dan kesiapan VPS masih terbuka. |
| Koordinasi | Ikuti [papan tugas](../agents/task-board.md) dan [commit atomik berbahasa Inggris](commit.md). Gunakan GPT Sol untuk subagen sesuai preferensi pengguna. Jika Sol tidak tersedia, sampaikan keterbatasan sebelum mengganti model. |
| Langkah berikutnya | Uji URL publik baru tanpa adaptor, lalu perluas penemuan daftar JSON dan uji pemulihan saat struktur halaman berubah. Lihat [rencana](rencana.md). |

## Bukti tahap 5

Pada 17 Desember 2026, `make lint`, `make test` dan `make e2e` lulus di Linux. Hasilnya 181 tes backend, 26 tes frontend dan 12 tes browser. Tidak ada panggilan ke penyedia AI. Basis data pengembangan perlu `make setup` untuk migrasi 0006 dan 0007.

| Uji | Hasil dan revisi |
| --- | --- |
| U-13 | `2e25469`. [Tes adaptor](../../backend/tests/ai/test_providers.py) menjalankan masukan yang sama pada simulasi dan format DeepSeek. Hasil rusak, versi asing, rujukan palsu dan kolom tambahan ditolak. |
| U-14 | `0ccf379`, `c1f0a2c`. [Tes antrean](../../backend/tests/ai/test_analysis.py) memeriksa kuota habis, gangguan, batas anggaran, pergantian bulan, panggilan terputus dan penggunaan ulang hasil. Pencarian tetap berjalan selama analisis tertunda. |
| U-15 | `5fa81c9`. [Tes aturan](../../backend/tests/ai/test_source_rules.py) memastikan rahasia sintetis tidak terkirim, usulan diuji pada detail dan aturan lama bertahan setelah usulan gagal. |
| U-16 | Seluruh pemeriksaan berjalan tanpa kunci API. Salinan bersih diulang pada tahap 6. |

## Bukti tahap 4

Pada 17 Desember 2026, `make lint`, `make test` dan `make e2e` lulus di Linux. Hasilnya 121 tes backend, 23 tes frontend dan 11 tes browser. Semua akun dan portal adalah simulasi. Tidak ada akun vendor nyata yang diuji. Basis data pengembangan perlu `make setup` untuk migrasi 0005 dan `make password` sebelum login.

| Uji | Hasil dan revisi |
| --- | --- |
| U-11 | `aa51d67`, `b47a8b4`. [Tes akses](../../backend/tests/test_portal_access.py) melewati antrean, crawler dan API untuk portal publik, detail terkunci, portal terkunci penuh, sesi kedaluwarsa, OTP serta penyambungan ulang. Data lama bertahan. [Browser](../../tests/test_access_e2e.py) menghubungkan dan memutus akun di lebar 375 piksel. |
| U-12 | `9158aa3`, `b47a8b4`. [Tes login](../../backend/tests/test_auth.py) memeriksa semua rute tanpa sesi. Dua portal hanya menerima cookie masing-masing. Pemutusan saat pemeriksaan berjalan menghentikan pemakaian pada permintaan berikutnya. |

## Bukti tahap 3

Pada 17 Desember 2026, `make lint`, `make test` dan `make e2e` lulus di Linux. Hasilnya 106 tes backend, 19 tes frontend dan 9 tes browser. Basis data pengujian memakai PostgreSQL sementara. Uji browser menjalankan Chrome lokal. Seluruh isi portal berasal dari data sintetis.

| Uji | Hasil dan revisi |
| --- | --- |
| U-07 | `faa4424`, `7448411`, `5ea6b06`, `f16b200`, `00ab15a`. Dependensi serta format hasil terkunci. [Uji penemuan](../../backend/tests/scraping/test_discovery.py) membaca dua halaman, dua paket, jadwal dan teks PDF. Detail menampilkan tautan resmi. |
| U-08 | `a4c1f2c`, `825ed4a`. [Chrome](../../backend/tests/scraping/test_browser.py) membaca tabel setelah permintaan JavaScript. Perulangan dan dokumen rusak menghasilkan cakupan parsial. Halaman tanpa indikator kosong gagal. |
| U-09 | `cb7ad74`, `8fc7e8b`, `2e80847`, `2fc5080`. [Jam simulasi](../../backend/tests/test_jobs.py) menghasilkan empat pemeriksaan tiap sumber dalam 24 jam. Dua pekerja tidak mengambil sumber yang sama. [Uji integrasi](../../backend/tests/test_pipeline.py) melewati pendaftaran URL, antrean, penelusuran, pencarian, dan kegagalan berikutnya. Browser membuka rincian cakupan. |
| U-10 | `830e60d`. Sebanyak 33 [tes transport](../../backend/tests/scraping/test_transport.py) memeriksa pembatasan tujuan, pengalihan, alamat DNS, batas waktu, ukuran dan diagnosis tanpa koneksi eksternal. |

Lihat [batas implementasi](../sumber/pengambilan.md) untuk mekanisme pengulangan pekerjaan yang terputus dan batas cakupan dokumen. Penerimaan ini tidak mengukur kapasitas VPS atau keberhasilan pada 54 portal asli.

## Bukti tahap 2

Pada 17 Desember 2026, `make lint`, `make test` dan `make e2e` lulus di Linux dengan PostgreSQL sementara dan Chrome. Total 45 tes backend, 18 tes frontend serta 9 tes browser termasuk regresi tahap 1. Build termasuk dalam uji browser. [Simulasi lokal](../../backend/app/demo.py) menjalankan tiga pemeriksaan untuk masing-masing dari dua sumber. Tidak ada kunjungan ke portal nyata atau penggunaan API berbayar.

| Skenario | Bukti |
| --- | --- |
| U-03 | Lulus. Semua 18 paket dapat dicari, termasuk paket tanpa harga. Detail menandai HPS yang belum diketahui. Tautan contoh menuju beranda portal. [Tes pembaca](../../backend/tests/scraping/test_table.py) memeriksa tautan detail dari HTML. |
| U-04 | Lulus. [Tes penyimpanan](../../backend/tests/test_demo.py) memastikan perubahan jadwal menghasilkan dua versi untuk satu paket dalam tiga pemeriksaan. |
| U-05 dan U-06 | Lulus. [Tes API](../../backend/tests/test_tenders.py) dan browser memisahkan paket berjudul sama, mempertahankan data setelah kegagalan dan menampilkan alasan tutup pada tahap selesai maupun evaluasi setelah tenggat. |
| U-20 dan U-21 | Lulus. [Tes browser](../../tests/test_tenders_e2e.py) memulihkan pencarian, filter, urutan dan halaman kedua setelah membuka dan memuat ulang detail. Tema terang dan gelap, navigasi papan ketik serta lebar 375 dan 1280 piksel diuji. |

| Commit | Hasil yang diperiksa |
| --- | --- |
| `7d259d2` | Migrasi 0002 serta contoh kontrak pencarian dan detail. |
| `6e05933`, `fb7581c`, `80eda99` | Selectolax, pembacaan tabel dan pemeliharaan bukti pada nilai rusak. Ada 21 tes pembaca. |
| `3fd4c8c`, `b06c288` | Isolasi PostgreSQL dan pencarian versi. Kontrak sesuai dengan OpenAPI, HPS di atas Rp3 miliar terbaca. |
| `5f2fe37` | Pengulangan sampel lokal menghasilkan 18 paket berlabel contoh. |
| `d309b23`, `994f239` | Detail riwayat dan daftar dengan pencarian global. Tes React dan build lulus. |
| `d7398a9` | Panduan sampel, kontrak dan penyimpanan. Tautan relatif diperiksa. |
| `75b9fe4` | Alur Playwright dari impor hingga navigasi tender lulus. |

## Bukti tahap 1

Uji menggunakan Linux dengan [versi alat yang tercatat](../operasi/lingkungan.md). Gunakan `make setup`, `make lint`, `make test` dan `make e2e` dari akar proyek. Pengujian browser membuat build dan memakai PostgreSQL sementara yang kosong. Tidak diperlukan akun vendor atau kunci AI.

| Skenario | Bukti |
| --- | --- |
| U-01 | Lulus. [Uji browser](../../tests/test_sources_e2e.py) memeriksa 54 sumber baru pada impor pertama serta 0 baru dan 54 yang sudah ada pada impor kedua. Kedua hasil memuat galat sel B34 nomor 33. Seluruh URL sesuai teks workbook. ID tetap sama. |
| U-02 | Lulus. [Uji API](../../backend/tests/test_sources.py) memeriksa pengajuan ulang nomor 19, 23, 31, 40 dan 48. Browser memeriksa kelima tautan dan pengajuan ulang nomor 19 melalui formulir. URL baru dengan parameter dan fragmen tersimpan. URL berawalan FTP ditolak. |
| U-16 | Lulus dari arsip Git `15edde0` dengan basis data baru, tanpa kunci API atau riwayat sesi. Penyiapan memakai cache paket, image lokal dan Chrome yang sudah terpasang. Lint dan build berhasil. Hasil akhir mencakup 17 uji backend, 12 uji frontend dan satu uji browser. Daftar di lingkungan baru kosong sebelum impor. |

Di lingkungan pengembangan, 54 sumber tetap tersimpan setelah PostgreSQL dan aplikasi dimulai ulang. Impor ulang menghasilkan 0 sumber baru, 54 sudah ada dan satu galat B34.

Saat uji backend dijalankan dengan `strace -f -e trace=connect`, satu-satunya tujuan IP adalah PostgreSQL di loopback. Uji browser memblokir permintaan halaman ke origin lain. Setelah pembatasan resolusi nama diterapkan, uji Playwright tetap lulus. Jejak sistem menunjukkan percobaan koneksi IPv6 latar belakang Chrome yang gagal dengan `ENETUNREACH`. Tidak teramati koneksi eksternal yang berhasil pada putaran ini.

Pemeriksaan tampilan halaman Sumber meliputi lebar 320 sampai 1360 piksel, navigasi, pergantian tema, pencarian dan pagination. Pengujian U-20 dan U-21 untuk alur tender tercatat pada tahap 2.

### Riwayat implementasi

| Commit | Hasil yang diperiksa |
| --- | --- |
| `65f0700` | PostgreSQL pengembangan memakai volume persisten. PostgreSQL uji memakai penyimpanan sementara dan port terpisah. |
| `659e71d` | Skema OpenAPI tiga operasi sesuai keluaran FastAPI. |
| `13425af` | Migrasi Alembic 0001, impor dan penambahan manual. Uji mencakup permintaan bersamaan serta pembatalan transaksi yang gagal. |
| `a8df151` | Klien pengujian Starlette memakai HTTPX2. Seluruh 17 pengujian backend lulus tanpa peringatan lama. |
| `e2b3831` | Daftar dan impor di React. Build dan 11 pengujian frontend lulus pada revisi ini. |
| `75baaf4` | Formulir URL dan penyorotan sumber lama. Total 12 pengujian frontend lulus, termasuk [uji interaksi](../../frontend/src/features/sources/SourcesPage.test.tsx). |
| `f7d08d3` | Alur Playwright menguji kedua jalur masuk sampai data tersimpan. |
| `1a896fa` | Perintah Make, proses web dan isolasi basis data uji. Uji browser memakai build statis agar bisa berjalan saat Vite pengembangan aktif. |
| `15edde0` | Petunjuk penyiapan dan pengujian dari salinan bersih. |
| `3cba353` | Panduan teknis merujuk skema, migrasi dan lockfile aktual. |
| `b8677e4` | Pembatasan resolusi nama di Chromium. Alur impor dan tambah URL tetap lulus. |

## Memulai sesi dengan alat apa pun

1. Baca halaman ini, [kebutuhan](../produk/kebutuhan.md), dan [keputusan](keputusan.md). Periksa keadaan berkas aktual serta perubahan lokal pengguna.
2. Cocokkan tugas yang diminta dengan [rencana](rencana.md) dan [skenario penerimaan](pengujian.md). Baca kontrak teknis yang relevan. Kerjakan hanya cakupan permintaan saat itu.
3. Gunakan jalur relatif dari akar repositori. Simpan contoh masukan yang aman, instruksi pemasangan, perintah, dan hasil yang diperlukan untuk mengulang pekerjaan tanpa fasilitas khusus suatu agen.
4. Saat menyiapkan proyek, dokumentasikan versi yang dibutuhkan, cara memasang dependensi, menjalankan aplikasi, menguji tanpa internet, dan membersihkan data uji. Bedakan target Makefile yang direncanakan dari perintah yang sudah bisa dijalankan.
5. Perbarui posisi terakhir setelah memeriksa hasil. Jelaskan perbedaan antara rancangan, yang sudah berjalan lokal, dan yang sudah diuji terhadap portal nyata.

## Format pembaruan

Salin bagian berikut untuk mencatat pekerjaan yang substansial. Simpan bukti ringkas yang dapat dipakai pengembang berikutnya tanpa membuka sesi sebelumnya.

```markdown
### Tanggal dan tujuan

- Kebutuhan dan tahap terkait
- Perubahan beserta jalur berkas relatif
- Hash dan tujuan tiap commit yang sudah dibuat, beserta hasil verifikasinya
- Keputusan baru dan alasan
- Perintah verifikasi, lingkungan, ID uji dan hasil aktual
- Bagian yang belum diuji atau masih terhambat
- Langkah berikutnya dan hasil yang diharapkan
```
