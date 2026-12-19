# Skenario penerimaan

[Indeks](../README.md) · [Kebutuhan](../produk/kebutuhan.md) · [Rencana](rencana.md)

U-01 sampai U-16, U-20 dan U-21 telah diuji secara lokal pada tahap 1 sampai 5. Lihat [bukti dan batas pengujian](serah-terima.md). Skenario lainnya menjadi acuan untuk tahap selanjutnya. Gunakan waktu yang dapat diatur, respons portal lokal, dan adaptor AI simulasi agar hasil dapat diulang tanpa layanan berbayar. Pengujian portal nyata dan akun vendor perlu dilaporkan terpisah.

## Impor, data dan tampilan

| ID | Kebutuhan | Percobaan | Hasil yang diharapkan |
| --- | --- | --- | --- |
| U-01 | K-01 | Impor [workbook awal](../../Data/Data.xlsx) dua kali ke penyimpanan kosong. | Ada 54 sumber unik. Setiap impor melaporkan B34 sebagai nilai tidak valid. Sheet lain diabaikan dan tidak ada sumber ganda. |
| U-02 | K-01, K-02 | Bandingkan URL asli nomor 19, 23, 31, 40 dan 48 dengan hasil impor. Masukkan kembali URL yang sama melalui formulir. | Fragmen dan parameter penting tetap ada. URL yang sama mengarah ke sumber yang sudah dikenal. |
| U-03 | K-05, K-06 | Baca daftar dua paket, satu di antaranya tidak memiliki HPS dan kurang relevan. | Keduanya dapat dicari. HPS yang hilang ditandai belum diketahui. Tautan resmi tersedia jika ada. |
| U-04 | K-05 | Ambil paket identik dua kali, ubah deadline lalu ambil lagi. | Ada satu paket, dua versi dan tiga catatan pemeriksaan. |
| U-05 | K-06 | Detail menunjukkan tender selesai sementara daftar menyebut proses. Uji juga pendaftaran yang sudah lewat tetapi evaluasi berlangsung. | Keduanya tidak ditawarkan sebagai pendaftaran terbuka. Status sumber dan alasan tetap terlihat. |
| U-06 | K-05, K-06 | Dua portal memakai judul sama dengan kode berbeda. Salah satu portal gagal pada siklus berikutnya. | Kedua asal tetap tersimpan. Kegagalan tidak menghapus nilai lama atau menutup paket. |

## Pengambilan, jadwal dan akses

| ID | Kebutuhan | Percobaan | Hasil yang diharapkan |
| --- | --- | --- | --- |
| U-07 | K-02 | Masukkan URL berita yang menautkan daftar dua halaman, detail, KAK, dan jadwal terpisah. | Rute daftar ditemukan, seluruh paket terbaca, URL masukan dan jenis tautan dipertahankan. |
| U-08 | K-02, K-05 | Simulasikan tabel yang terlambat dimuat, daftar kosong sah, struktur rusak, dan pagination berulang. | Hanya daftar kosong terkonfirmasi boleh menghasilkan sukses kosong. Perulangan berhenti dan cakupan parsial dilaporkan. |
| U-09 | K-04 | Majukan waktu selama 24 jam dalam rentang setengah terbuka dengan beberapa sumber sehat dan satu sumber gagal. | Setiap sumber sehat mendapat empat jadwal. Tidak ada pekerjaan tumpang tindih untuk sumber yang sama. |
| U-10 | K-02, K-08 | Masukkan alamat terlarang, pengalihan ke alamat internal dan lampiran di luar cakupan. | Akses yang tidak diizinkan dihentikan sebelum pengambilan. Catatan galat bebas rahasia. |
| U-11 | K-03, K-06 | Uji portal publik, detail terkunci, seluruh portal terkunci, lalu sesi kedaluwarsa. | Data publik tetap terlihat, status akses sesuai kondisi, pengguna dapat menghubungkan ulang akun. |
| U-12 | K-03, K-08 | Jalankan dua sesi portal, putuskan satu, lalu coba akses web internal tanpa login. | Sesi tidak bercampur, akses yang dicabut tidak dipakai lagi, dan pengguna anonim ditolak. |

## AI, portabilitas dan operasi

| ID | Kebutuhan | Percobaan | Hasil yang diharapkan |
| --- | --- | --- | --- |
| U-13 | K-07, K-09 | Jalankan contoh di [kontrak AI](../teknis/ai.md) dengan dua adaptor simulasi berbeda format, termasuk hasil rusak dan rujukan palsu. | Bentuk hasil internal sama. Tolak hasil yang tidak valid tanpa mengubah data resmi. |
| U-14 | K-04, K-07 | Matikan AI, habiskan kuota, lalu pulihkan layanan. Jalankan ulang masukan identik. | Scraping yang sudah terkonfigurasi tetap berjalan. Analisis tertunda dapat dilanjutkan tanpa mengulang hasil valid. |
| U-15 | K-02, K-09 | Sisipkan instruksi asing dan rahasia sintetis di halaman. Berikan usulan aturan AI yang gagal membaca detail. | Rahasia tidak keluar, instruksi tidak dijalankan, dan versi aturan lama dipertahankan. |
| U-16 | K-09 | Buka salinan proyek di lingkungan baru tanpa riwayat sesi, integrasi agen, atau kunci API. Ikuti README dan serah terima. | Pengembang dapat menjalankan pemeriksaan lokal yang didokumentasikan dan menentukan langkah berikutnya. |
| U-17 | K-04, K-08 | Jalankan beban representatif 54 sumber selama beberapa periode pada 2 inti dan RAM 4 GB. | Catat durasi, puncak RAM, respons web, dan antrean tertua. Laporkan gagal bila antrean terus bertambah atau siklus sehat melampaui enam jam. |
| U-18 | K-05, K-08 | Putuskan pekerja saat menyimpan, lanjutkan proses, lalu pulihkan cadangan ke lingkungan uji. | Data konsisten, tidak muncul duplikat, sumber dan versi dapat ditelusuri. |
| U-19 | K-07 | Berikan tiga syarat dengan bukti mendukung, bukti bertentangan, dan bukti yang tidak tersedia. | Hasil per syarat membedakan ketiganya, merujuk bukti dan menyisakan keputusan akhir kepada pengguna. |

## Antarmuka dan lingkungan

| ID | Kebutuhan | Percobaan | Hasil yang diharapkan |
| --- | --- | --- | --- |
| U-20 | K-06, K-10 | Mulai pencarian global dari Sumber, pilih filter, ubah urutan, pindah halaman, lalu buka detail dan kembali. | Detail memiliki URL sendiri dan tautan resmi. Kata kunci, filter, urutan dan halaman dipulihkan saat kembali. |
| U-21 | K-07, K-10 | Uji desktop dan ponsel dengan tema terang dan gelap. Ciutkan navigasi, gunakan papan ketik dan tampilkan data terbuka, tutup, gagal, serta belum dinilai. | Navigasi dan fokus terlihat, label Indonesia dapat dipahami tanpa warna, judul dan tenggat terbaca, tindakan utama terjangkau tanpa gulir horizontal. |
| U-22 | K-04, K-08, K-09 | Ulangi alur impor dan buka langsung URL detail dengan data uji yang sama di mode hibrida dan Compose lengkap. Mulai ulang layanan di lingkungan uji. | Data dan hasil API konsisten, muat ulang detail berhasil, galat API tidak berubah menjadi halaman HTML, data bertahan dan jadwal tidak ganda. |

## Bukti pelaksanaan

### Uji URL baru

Pada 19 Desember 2026, `make lint` dan `make test` lulus (278 tes backend dan 26 tes frontend). Untuk mengulang, jalankan kedua perintah dari akar repositori. `make test` memakai basis data uji terpisah.

Dalam [uji integrasi](../../backend/tests/test_pipeline.py), `test_added_portal_picks_up_new_rows_and_changes_after_layout_update` memakai API aplikasi, antrean PostgreSQL dan pekerja dengan respons HTTP simulasi. Domain contoh tidak memiliki adaptor khusus.

1. `POST /api/sources` mengembalikan `201`. Status sumber menjadi `queued`. Pekerja mengikuti `Open tenders` dan menyimpan T1 dengan lokasi Jakarta.
2. Waktu uji dimajukan tujuh jam agar jadwal berikutnya jatuh tempo. Portal mengganti label kolom ke bahasa Indonesia, membalik urutannya, mengubah lokasi T1 dan menambah T2.
3. `GET /api/tenders` mengembalikan tepat dua paket. T1 mempertahankan ID dan lokasinya menjadi Bandung. T2 berlokasi di Solo.

[Uji antrean detail](../../backend/tests/scraping/test_public_formats.py) memeriksa pembaruan paket lama saat banyak detail belum terbaca. [Laporan portal nyata](../sumber/hasil-2026-12-19.md) mencakup pembaca generik dan adaptor khusus sehingga angkanya tidak mengukur tingkat keberhasilan pada domain baru.

Untuk tiap pelaksanaan, catat ID, tanggal, lingkungan, data uji, langkah atau perintah, hasil aktual, dan status lulus, gagal, atau belum diuji. Hindari menyimpan token, cookie, atau isi dokumen privat dalam bukti uji.
