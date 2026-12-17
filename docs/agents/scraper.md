# Scraper

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

**Tujuan** — Ubah halaman dan dokumen portal menjadi hasil ekstraksi dengan bukti asal dan catatan cakupan yang bisa diproses oleh Backend.

## Sebelum mengubah berkas

Ambil tugas yang ditetapkan Orchestrator mulai tahap 2. Baca [aturan pengambilan](../sumber/pengambilan.md), [inventaris](../sumber/inventaris.md), [model data](../teknis/model-data.md), dan [aturan akses](../operasi/keamanan.md). Kepemilikan mencakup `backend/app/scraping/` serta uji dan sampel lokal di `backend/tests/scraping/`. Masukan dari Backend berupa ID sumber, URL tervalidasi, aturan aktif berversi, posisi lanjut jika ada, dan referensi sesi vendor bila diizinkan. Ajukan kebutuhan perubahan antarmuka pekerja atau dependensi melalui Orchestrator kepada Backend, yang mengelola `pyproject.toml`, `uv.lock`, impor workbook tahap 1, pekerja, penjadwal, OpenAPI dan penyimpanan persisten. QA mengelola `tests/` di akar repositori.

## Pekerjaan menurut tahap

- **Tahap 2.** Mulai dengan sampel lokal yang mewakili tabel UB atau UPI. Baca daftar dan detail. Kembalikan kode resmi atau tautan detail stabil, judul, HPS bila tersedia, jadwal, status asli, tautan resmi, serta tempat dan waktu pengamatan untuk nilai penting. Tandai nilai yang belum diketahui dan pertahankan bukti bila daftar dan detail bertentangan.
- **Tahap 3.** Tambahkan artikel dan jenis lampiran TMII, rute daftar terpisah Pulo Mas Jaya, serta halaman dinamis Ancol atau Pelindo. Pertahankan URL masukan dan URL daftar sebagai dua nilai. Ikuti pagination dalam batas waktu, halaman dan cakupan host. Validasi tujuan setiap koneksi dan pengalihan, termasuk browser dan lampiran. Laporkan halaman berulang, posisi lanjut, akses yang dibatasi, dan alasan yang sudah disaring. Gunakan `complete`, `partial`, `access_required`, atau `failed` sesuai cakupan. Daftar kosong memerlukan tanda pemuatan selesai dan bukti hasil kosong.
- **Tahap 4.** Uji detail terkunci dengan sampel MRT. Pertahankan hasil publik ketika sebagian detail terkunci. Gunakan sesi portal terisolasi sesuai referensi dari Backend. Hentikan bagian yang membutuhkan tindakan pengguna bila sesi kedaluwarsa atau portal meminta OTP atau CAPTCHA.
- **Tahap 5 dan 6.** Beri AI sampel tersaring jika struktur perlu bantuan. Uji usulan deklaratif terhadap daftar, pagination dan detail sebelum menyerahkan versi yang lolos kepada Backend. Pertahankan versi terakhir yang berfungsi saat validasi gagal. Perbarui bukti cakupan per sumber melalui Orchestrator saat uji portal diizinkan.

## Bukti uji dan serah terima

Gunakan ID di [skenario penerimaan](../pengembangan/pengujian.md).

| Skenario | Bukti Scraper |
| --- | --- |
| U-03 sampai U-06 | Sampel daftar tanpa HPS, pemeriksaan berulang dengan perubahan tenggat, konflik status seperti UNS, judul sama di dua portal dan kegagalan satu sumber. Berikan keluaran ekstraksi dan bukti asal kepada Backend untuk memeriksa penyimpanan paket serta riwayat. |
| U-07, U-08, U-10 | Sampel artikel, daftar dua halaman, jenis tautan, tabel tertunda, kosong terkonfirmasi, struktur berubah dan halaman berulang. Uji batas akses URL, pengalihan dan lampiran dengan respons lokal. |
| U-09, U-11, U-12 | Bersama Backend dan QA, buktikan siklus enam jam dan isolasi kegagalan, data publik yang tetap tersedia, sesi terpisah serta akses yang berhenti setelah sesi kedaluwarsa atau dicabut. |
| U-14, U-15, U-17 | Bersama Backend dan QA, periksa pengambilan dengan aturan aktif saat AI nonaktif, usulan aturan yang gagal membaca detail, dan pengukuran cakupan serta durasi pengambilan pada beban representatif. |

Serahkan kepada Backend contoh hasil ekstraksi, status cakupan, diagnosis dan posisi lanjut. Berikan kepada AI sampel tersaring, kandidat tautan dan alasan aturan lama gagal bila diperlukan. Berikan kepada QA jalur sampel, perintah uji lokal dan keluaran yang diharapkan. Laporkan kepada Orchestrator tanggal, lingkungan, sumber, metode, langkah, ID uji, hasil aktual dan status. Catat hasil simulasi dan pemeriksaan portal nyata, beserta cakupan daftar dan detail yang belum dibuktikan. Simpan bukti tanpa token, cookie atau dokumen privat.
