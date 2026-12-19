# Pengambilan tender

[Indeks](../README.md) · [Inventaris](inventaris.md) · [Model data](../teknis/model-data.md) · [Keamanan](../operasi/keamanan.md)

## 1. Masukkan sumber

Impor dan formulir URL menggunakan validasi yang sama. Untuk berkas awal, baca kolom `No` dan `Link Eproc` dari `List tender`. Abaikan baris kosong, baca URL dari teks sel, dan laporkan kesalahan per baris. Simpan nomor asal untuk audit. Jangan mengeksekusi rumus atau instruksi di sel.

Pertahankan URL asli yang aman. Untuk mendeteksi duplikat, rapikan spasi luar serta kapitalisasi skema dan nama host. Pertahankan jalur, parameter yang bermakna, dan fragmen rute. Satu domain dapat memuat beberapa daftar berbeda. Impor ulang tidak boleh menimpa konfigurasi yang sudah lolos uji.

## 2. Temukan dan validasi daftar

Untuk domain baru, utamakan URL daftar publik. Jika yang tersedia hanya beranda, pekerja dapat mengikuti tautan seperti `Open tenders` atau `Daftar Lelang`. Pembaca tabel mengenali kolom berdasarkan label, misalnya `Tender ID` dan `Kode Paket`, sehingga urutan kolom boleh berubah. [Uji URL baru](../pengembangan/pengujian.md#uji-url-baru) menunjukkan contoh dua siklus.

Browser dapat membaca daftar yang muncul setelah JavaScript berjalan. Jika data hanya tersedia lewat API JSON dengan struktur yang belum dikenal, pembaca generik belum dapat memetakannya secara otomatis. Portal tertentu sudah memiliki pembaca API khusus.

1. Periksa alamat dan tujuan pengalihan sesuai [aturan akses](../operasi/keamanan.md). Gunakan akses publik terlebih dahulu.
2. Cari pola yang sudah dikenal, data terstruktur yang diizinkan, atau tautan seperti “Daftar Lelang”, “Pengadaan” dan “Procurement”. Bedakan daftar peluang, berita pemenang, dan pengumuman pembatalan.
3. Bila halaman memerlukan JavaScript, gunakan browser dalam sesi terisolasi. Batasi kedalaman, waktu, halaman, dan domain yang dikunjungi. Catat jika batas menghentikan penelusuran.
4. Untuk struktur baru, AI boleh mengusulkan aturan pembacaan dari sampel yang sudah disaring. Hanya terima aturan deklaratif yang dapat divalidasi, seperti lokasi kolom, tautan detail, dan cara berpindah halaman.
5. Bandingkan hasil dengan sampel sumber. Periksa judul, identitas paket, tautan, tanggal dan setidaknya satu detail jika tersedia. Uji halaman kedua jika ada. Daftar kosong memerlukan indikator kosong yang jelas. Bila tanpa contoh paket, tandai ekstraksi detail belum teruji.
6. Simpan versi aturan yang lolos. Jika gagal, simpan diagnosis dan versi terakhir yang berfungsi. Hindari perubahan otomatis yang menghapus data lama.

## 3. Tangani akses vendor

| Kondisi | Perilaku aplikasi |
| --- | --- |
| Daftar dan detail publik | Ambil keduanya tanpa akun. |
| Daftar publik, sebagian detail terkunci | Simpan data publik dan tandai detail terbatas. Lanjutkan pemeriksaan daftar. |
| Seluruh portal meminta akun | Tampilkan “Perlu akun” beserta tautan resmi. Lanjutkan setelah pengguna menghubungkan akun yang sah. |
| Sesi kedaluwarsa atau verifikasi interaktif | Hentikan bagian yang membutuhkan autentikasi. Minta pengguna menyelesaikan login di portal resmi. |
| Akses ditolak atau otomasi tidak diizinkan | Hentikan akses otomatis untuk bagian tersebut dan catat alasan. |

Sesi akun dipakai sesuai [aturan akses tahap 4](../operasi/keamanan.md). Halaman terkunci memerlukan dua permintaan karena akses publik dicoba dahulu, sehingga cakupan satu pemeriksaan bisa lebih kecil. Halaman login yang baru muncul setelah JavaScript berjalan, login di host berbeda dan cookie yang diperbarui portal selama pemeriksaan belum didukung penuh.

Tidak ada akun vendor saat awal proyek. Gunakan simulasi untuk pengujian login. Klaim keberhasilan akses nyata hanya setelah pemeriksaan dengan akun yang diizinkan.

## 4. Jalankan siklus enam jam

`make autofetch` membaca ulang Excel saat mulai dan memeriksa antrean setiap 30 detik. Lihat `make coverage` untuk hasil terakhir tiap sumber. Jika layanan systemd terpasang, `journalctl --user -u eproc-autofetch.service` menampilkan host, status HTTP halaman awal, hasil pembacaan, dan jumlah paket. HTTP 200 bisa berisi halaman verifikasi atau kerangka aplikasi yang belum memuat daftar.

PLN dan Vale menggunakan umpan JSON publik hingga lima halaman per daftar. PLN memiliki daftar KHS dan non-KHS. Jika satu daftar gagal, paket yang sudah terbaca tetap disimpan dengan status `partial`. Vale perlu mengembalikan `List: []` dan `Count: 0` untuk mengonfirmasi daftar kosong.

InJourney Airports memeriksa lima halaman terbaru dan hingga 15 halaman arsip yang bergilir setiap enam jam. Dari daftar gabungan, hanya pengumuman tender umum yang disimpan. Untuk 150 halaman, satu putaran arsip memerlukan sepuluh siklus jika urutan dan jumlah halaman tetap serta semua permintaan berhasil.

Untuk ANTAM, pekerja membaca [Pengumuman Tender](https://eproc.antam.com/escmextranet/eprocannounce.aspx) dari portal vendor resmi tanpa meneruskan sesi pengguna. Daftar kosong hanya terkonfirmasi jika bagian lelang dan prakualifikasi sama-sama menyatakan tidak ada data. ANTAM menyebutkan bahwa sebagian lelang tidak diumumkan di situs itu.

Pengadaan.com menampilkan hingga 50 baris per halaman. Setiap enam jam, pekerja membaca lima halaman terbaru dan hingga 15 halaman arsip yang bergilir. Pada 4.990 halaman, diperlukan 333 siklus (sekitar 83 hari) untuk satu putaran jika isi dan urutan daftar tetap serta semua permintaan berhasil. Pekerja mencocokkan ID dan judul sebelum mengambil metode dan lokasi dari detail.

InJourney Airports menyediakan PDF melalui tautan sementara. Pekerja menyimpan teks yang terbaca dan memakai alamat daftar sebagai tautan tetap. Pengadaan.com dan InJourney dibatasi hingga 200 detail dalam 140 detik sejak pengambilan dimulai. Sebagian arsip dan lampiran masih bisa terlewat. Untuk PLN, pekerja juga membaca persyaratan kontrak, kualifikasi penyedia, dan tanggal pengumuman jika tersedia.

UI, PAL Jaya, dan Lamong Energi memuat bagian daftar berikutnya melalui formulir publik. Pekerja memeriksa tujuan, posisi awal, dan ukuran halaman sebelum mengirim permintaan. Bagian yang digabungkan dihitung sebagai satu halaman pada laporan. Di Universitas Terbuka, penolakan permintaan data oleh server membatalkan konfirmasi daftar kosong meskipun halaman awal memberikan HTTP 200.

Pada tabel dan daftar artikel, pekerja mendahulukan lima baris pertama dan lima detail yang belum terbaca. Setiap delapan siklus (sekitar dua hari), hingga tiga detail lama mendapat giliran sebelum sisa antrean yang belum terbaca. Giliran ini berputar agar perubahan pada paket lama tetap bisa ditemukan saat antrean panjang. Batas waktu dan jumlah permintaan dapat menunda pemeriksaan sebagian paket.

Jika ada lebih dari 75 baris yang belum terbaca, 15 teratas tetap diprioritaskan dan titik awal sisanya bergeser 20 baris tiap siklus. Paket yang akan atau sedang membuka pendaftaran selalu masuk antrean baca. Jika pengambilan gagal, detail yang sudah tersimpan tetap tersedia. Urutan hasil mengikuti portal.

UM dan UNS mengganti tautan detail setiap kali daftar dimuat. Pekerja memakai judul pada daftar dan, untuk UM, tanggal “Mulai” agar tender ulang tetap terpisah. UNS mencantumkan batas pendaftaran di kolom “Terakhir Pendaftaran”. Pada tautan detail Unpad, angka acak setelah ID paket diabaikan saat membandingkan identitas.

Bank Indonesia menggunakan formulir publik untuk memilih 100 baris per halaman dan maju ke halaman berikutnya. Pekerja memeriksa kesinambungan nomor baris dan jumlah total pada tabel pengadaan. CIVD SKK Migas menyediakan kartu berisi perusahaan, jenis pengadaan, golongan dan bidang usaha. “Tayang hingga” hanya menunjukkan masa tayang. Nama lampiran disimpan, tetapi isinya belum terbaca.

Jika akses ke IOM Indonesia ditolak, pekerja memakai sesi publik terpisah di UNGM dan hanya menerima pengumuman yang mencantumkan IOM dan Indonesia. Pekerja membaca deskripsi tanpa bagian kontak. Hasil alternatif ini selalu `partial` karena cakupannya bisa berbeda.

Untuk KAI, pekerja membaca hingga lima halaman dari daftar pengadaan daring, masing-masing maksimal 100 baris. Nomor pengadaan membedakan paket dengan judul yang sama. Jika daftar tidak terbaca, pekerja mencoba halaman JavaScript. Untuk Bank Jatim, pekerja dapat memakai arsip resmi tahun berjalan jika daftar utama gagal dibaca tanpa sesi pengguna. Pemeriksaan arsip selalu berstatus `partial`.

Untuk Bank Jatim, pekerja terlebih dahulu mencoba hingga delapan tautan PDF publik tersimpan yang belum menghasilkan teks. Pengumuman harus masih tercantum pada daftar yang sedang diperiksa, dan catatan yang pernah ditandai terbatas tidak masuk jatah ini. Setelah itu pekerja memeriksa artikel lima pengumuman teratas, lalu detail lain. Titik awal di antara detail yang belum terbaca bergeser sepuluh pengumuman per siklus. Jika artikel merespons HTTP 200 tanpa isi, pekerja juga dapat mencoba tautan PDF publik yang belum terbaca untuk pengumuman itu. Jika artikel hanya berisi label “Kategori : Download”, pekerja mencoba membaca PDF publik yang ditautkan atau disematkan. Label tersebut tidak dihitung sebagai detail.

MRT Jakarta menggunakan formulir publik berisi 36 kartu per halaman. Pekerja mengikuti jumlah halaman yang dilaporkan portal hingga 40 halaman, atau lima halaman jika jumlahnya tidak tersedia. Pekerja mencatat tahap pengadaan dan membuang parameter sesi dari tautan detail. Untuk Bank NTB Syariah, pekerja membaca hingga lima halaman berisi 50 artikel per halaman dan menyimpan tautan PDF yang tersedia.

Pelindo menggunakan permintaan daftar tahun berjalan dari browser. Pekerja mengikuti nomor halaman sesuai jumlah yang dilaporkan server, hingga lima halaman berisi sepuluh baris. Bila sebuah halaman berisi kurang dari sepuluh baris, pekerja tetap memeriksa halaman berikutnya selama jumlah yang dilaporkan belum tercapai. Laporan mencantumkan jumlah kode unik yang terbaca dan total dari server.

KAI menampilkan nomor RKS dan nilai HPS asli dalam deskripsi bila tersedia. Karena data ini tidak menyebut mata uang, pekerja tidak memasukkannya ke kolom HPS rupiah.

Ancol diperiksa berdasarkan jumlah paket dan kelengkapan jadwal dari daftar publik. Untuk kontrak UNAIR tanpa kode, tahun anggaran, pemenang, dan harga kontrak ikut membedakan paket. Waktu KBI tanpa zona waktu disimpan dalam deskripsi.

### OCR lokal untuk pengumuman hasil pindai

Untuk mengaktifkan OCR, simpan [model bahasa Indonesia Tesseract](https://github.com/tesseract-ocr/tessdata_fast/blob/main/ind.traineddata) sebagai `~/.local/share/eproc/tessdata/ind.traineddata` pada akun yang menjalankan layanan. Model yang diuji memiliki SHA-256 `69786901da87ab8766c1ea7fbb10b28f2110c14da3f6c8f2735df131fba95d88`. Model tidak disertakan dalam repositori.

PyMuPDF menggunakan model lokal untuk halaman tanpa teks pada tiga halaman pertama PDF serta gambar JPEG pengumuman PHC. Hasil diawali `[OCR]`. Periksa nomor, tanggal, dan jumlah uang pada dokumen asli. Tanpa model, dokumen hasil pindai yang tidak terbaca tetap dilaporkan sebagai parsial.

Untuk PHC, pekerja mengunduh ulang gambar pada setiap pemeriksaan. Jika isi gambar identik, pekerja menggunakan kembali teks OCR yang berhasil dibaca. Memori proses menampung hingga 64 hasil dan dikosongkan ketika layanan dimulai ulang. Pekerja mencoba sekali lagi jika koneksi artikel atau gambar terputus, melewati batas waktu, atau menerima HTTP 502, 503, atau 504 tanpa `Retry-After`.

Pada beberapa tabel JavaScript, pekerja memilih ukuran halaman terbesar hingga 100 baris. Untuk satu tabel DataTables publik dengan tombol lokal, pekerja dapat membaca hingga sepuluh halaman dan berhenti jika halaman berulang. Jika masih ada halaman lanjutan atau detail yang belum terbaca, hasil tetap `partial`. Bila portal hanya menyediakan dialog, tautan sumber mengarah ke daftar tempat judul ditemukan.

Untuk LPSE TNI AD, dua halaman pertama selalu dibaca. Delapan halaman berikutnya bergilir setiap enam jam. Dengan 14.124 paket dan 100 baris per halaman, satu putaran arsip memerlukan 18 siklus jika jumlah dan urutan paket tetap serta semua permintaan berhasil. Hasil tetap `partial` saat ada halaman yang dilewati.

- Jadwalkan per sumber dengan waktu mulai yang tersebar. Kunci pekerjaan per sumber agar dua siklus tidak menulis bersamaan.
- Ikuti halaman berikutnya sampai selesai. Deteksi halaman berulang dan simpan posisi lanjut jika proses terputus.
- Simpan paket dari daftar sebelum memproses detail. Ambil detail baru, berubah, belum lengkap, atau perlu pemeriksaan ulang menjelang tenggat.
- Catat perubahan per paket dan antrekan analisis setelah penyimpanan berhasil. Hindari analisis ulang bila isi yang relevan masih identik.
- Bedakan hasil pemeriksaan dengan jumlah paket baru. Satu pemeriksaan bisa berhasil walaupun tidak ada paket baru.

## 5. Nyatakan hasil dengan tepat

| Hasil | Kapan dipakai | Tindak lanjut |
| --- | --- | --- |
| `complete` | Seluruh cakupan yang ditetapkan berhasil diperiksa, termasuk daftar kosong yang terkonfirmasi. | Perbarui waktu sukses penuh. |
| `partial` | Ada hasil tetapi halaman, dokumen wajib, atau detail belum lengkap. | Simpan hasil dan bagian yang perlu dilanjutkan. |
| `access_required` | Akses wajib menghalangi seluruh pemeriksaan. | Tunggu tindakan pengguna. |
| `failed` | Tidak ada hasil tepercaya, misalnya struktur berubah atau koneksi gagal. | Pertahankan data lama dan catat penyebab. |

Percobaan ulang terbatas berlaku untuk gangguan sementara. Ikuti waktu tunggu yang diberikan portal. Jika paket menghilang dari daftar, jangan langsung tandai selesai. Periksa detail atau tandai status belum terkonfirmasi.

## Batas implementasi tahap 3

[Penelusur](../../backend/app/scraping/discovery.py) mendukung tautan daftar, tabel, artikel, pagination berbasis tautan dan sebagian halaman dinamis. Cakupan dibatasi pada origin sumber. Peningkatan HTTP ke HTTPS pada host yang sama di port standar diizinkan. Domain terpisah untuk lampiran atau skrip belum didukung. Setiap koneksi memakai [transport terbatas](../../backend/app/scraping/transport.py) dengan pemeriksaan DNS, alamat IP tetap selama koneksi, paling banyak lima pengalihan dan waktu 15 detik per permintaan. Respons terkompresi yang mengabaikan permintaan identitas ditolak.

Satu sesi memulai maksimal 220 permintaan termasuk permintaan browser dalam 180 detik, dengan anggaran isi 32 MiB. Pembaca daftar umum membatasi 20 halaman dan 180 permintaan dalam 150 detik. Satu halaman dapat memuat hingga 980 kartu, termasuk arsip UI, Lamong Energi, dan Bank Jatim. Batas waktu mengatur dimulainya permintaan. Pekerjaan yang sedang berjalan dapat berakhir lebih lambat. Pembaca PDF membatasi ekstraksi pada 15 halaman dan 12.000 karakter.

[Antrean](../../backend/app/modules/jobs.py) menyimpan satu slot per sumber. Migrasi 0003 menyebar pemeriksaan pertama sumber lama hingga 15 menit. Untuk sumber baru, pemeriksaan pertama langsung masuk antrean, lalu jadwal berkala pertama dimulai setelah enam jam ditambah jeda kurang dari 15 menit. Berikutnya jarak jadwal tepat enam jam. Ketika penjadwal tertinggal, slot yang terlewat digabung menjadi satu. Pekerja mempertahankan kunci PostgreSQL selama pemeriksaan dan menyimpan hasil dalam satu transaksi.

Tautan halaman yang belum selesai disimpan untuk pemeriksaan manual. Setelah proses terputus, pekerja mengulang dari URL masukan. Penyimpanan tidak membuat versi tambahan untuk isi identik. Lihat [hasil pemeriksaan per portal](hasil-2026-12-19.md).
