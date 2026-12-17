# Backend

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

**Tujuan** — Jaga konsistensi identitas sumber, paket, riwayat dan antrean di PostgreSQL. Sediakan kontrak FastAPI yang dapat digunakan Frontend dan QA secara terpisah.

## Masukan dan kepemilikan

Ambil tugas yang ditetapkan Orchestrator beserta kriteria penerimaan, workbook bawaan, dan usulan bentuk permintaan, respons, serta galat. [Arsitektur](../teknis/arsitektur.md) · [Model data](../teknis/model-data.md) · [Kontrak](contracts.md)

Kelola `backend/`, termasuk pembaca Excel, OpenAPI, penyimpanan PostgreSQL, migrasi Alembic, penjadwal, pekerja, dan uji lokal. Scraper memiliki `backend/app/scraping/` dan `backend/tests/scraping/`. AI memiliki `backend/app/ai/` dan `backend/tests/ai/`. Backend memperbarui manifest dan `uv.lock` untuk kebutuhan dependensi ketiga peran. [Kepemilikan](ownership.md)

## Tahap 1 · Impor dan penyimpanan sumber

- Sepakati usulan `POST /api/sources/import`, `GET /api/sources`, dan `POST /api/sources` bersama Frontend dan QA. Cocokkan contoh sukses, daftar kosong, impor dengan galat per baris, dan kegagalan layanan dengan OpenAPI keluaran FastAPI. [Kontrak API](contracts.md)
- Buat migrasi untuk ID sumber, URL asli yang aman, kunci unik hasil normalisasi, dan nomor asal dari workbook. Gunakan validasi URL yang sama untuk impor dan penambahan satu sumber. Pertahankan jalur, parameter penting, serta fragmen. Gunakan kunci unik di PostgreSQL agar permintaan ulang maupun bersamaan mengembalikan sumber yang sama dan menjaga konfigurasi yang sudah ada. [Aturan pengambilan](../sumber/pengambilan.md)
- Tetapkan `Data/Data.xlsx` sebagai masukan impor di aplikasi. Endpoint impor berjalan tanpa unggahan atau parameter jalur dari pengguna. Baca teks sel `Link Eproc` dan nomor pada kolom `No` dari `List tender`. Lewati baris kosong dan sheet lain. Perlakukan isi sel sebagai data. [Workbook bawaan](../../Data/Data.xlsx)
- Simpan sumber valid meski B34 keliru, lalu laporkan galat dengan posisi sel dan nomor asal. Bedakan hasil impor yang menyimpan data valid dari kegagalan transaksi. Layani impor, daftar, dan penambahan satu URL secara lokal tanpa koneksi ke portal atau layanan AI.

## Bukti yang diserahkan

Gunakan [skenario penerimaan](../pengembangan/pengujian.md) sesuai tahap yang ditugaskan.

| Skenario | Pemeriksaan backend |
| --- | --- |
| U-01, U-02 | Jalankan migrasi pada basis data uji kosong. Impor dua kali, periksa 54 sumber unik dan galat B34 pada kedua hasil. Bandingkan URL nomor 19, 23, 31, 40, dan 48 dengan inventaris. Kirim kembali URL itu melalui API dan cocokkan ID sumber. [Inventaris](../sumber/inventaris.md) |
| U-16 | Dari salinan bersih, verifikasi pemasangan dependensi dari berkas kunci, migrasi, menjalankan API, pemeriksaan kode, dan uji tanpa kunci API. Catat versi Python dan uv. |
| U-03 sampai U-06, U-09, U-18 | Saat modul terkait tersedia, buktikan konsistensi paket, riwayat, jadwal enam jam dan pemulihan transaksi yang terputus. |
| U-11, U-12, U-14, U-22 | Uji pemisahan sesi, antrean saat AI nonaktif dan konsistensi hasil API pada kedua mode operasi bersama QA. |

## Serah terima

Serahkan OpenAPI dan contoh respons impor, daftar, penambahan URL, serta pengajuan ulang ke Frontend dan QA. Beri DevOps revisi migrasi, perintah penerapannya sekali per rilis yang mengubah skema, dan cara menyiapkan serta membersihkan basis data uji terisolasi. Laporkan ke Orchestrator jalur yang berubah, perintah, hasil aktual per ID uji, dan bagian yang belum diuji. [Papan tugas](task-board.md)
