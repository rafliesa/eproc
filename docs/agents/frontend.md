# Frontend

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

**Tujuan** — Pengguna bisa memeriksa hasil impor dan menemukan masalah pada sumber. Pada tahap berikutnya, pengguna bisa menelusuri daftar tender sampai ke pengumuman resmi.

## Masukan dan kepemilikan

Ambil tugas yang ditetapkan Orchestrator beserta kriteria penerimaan dan contoh respons API. Gunakan contoh tersebut untuk mengembangkan antarmuka sebelum FastAPI tersedia. [Panduan antarmuka](../produk/antarmuka.md) · [Stack](../teknis/stack.md)

Kelola `frontend/`, termasuk halaman, komponen, klien API, konfigurasi Vite, dependensi, `pnpm-lock.yaml`, dan uji lokal. Ajukan perubahan kontrak API ke Backend melalui Orchestrator. Koordinasikan konfigurasi Nginx dan Compose dengan DevOps. [Kepemilikan](ownership.md)

## Tahap 1 · Halaman Sumber

- Siapkan React, Vite, dan TypeScript. Gunakan URL relatif `/api/` melalui proksi Vite ke FastAPI. Muat daftar melalui usulan `GET /api/sources`. [Lingkungan lokal](../operasi/lingkungan.md) · [Kontrak API](contracts.md)
- Sediakan tombol untuk memicu impor workbook bawaan melalui usulan `POST /api/sources/import`. Tampilkan ringkasan dan galat per baris dari API, lalu muat ulang daftar. Sumber valid tetap terlihat ketika API melaporkan B34.
- Sediakan formulir satu URL untuk usulan `POST /api/sources`. Kirim URL utuh, termasuk fragmen dan parameter, dalam badan permintaan. Gunakan ID dari API dan arahkan pengguna ke entri yang sudah tersimpan saat URL yang sama diajukan lagi.
- Tampilkan keadaan memuat, daftar kosong, hasil impor dengan galat baris, dan kegagalan layanan. Beri label “Belum diperiksa” pada sumber yang tersimpan tanpa bukti pengambilan.

## Bukti yang diserahkan

Gunakan [skenario penerimaan](../pengembangan/pengujian.md) sesuai tahap yang ditugaskan.

| Skenario | Pemeriksaan frontend |
| --- | --- |
| U-01, U-02 | Jalankan alur dengan respons tiruan lalu dengan FastAPI lokal. Pastikan kedua impor menampilkan 54 sumber serta galat B34, URL contoh tetap utuh, dan pengajuan ulang URL mengarah ke entri yang sama. |
| U-16 | Dari salinan bersih, verifikasi pemasangan dengan berkas kunci, menjalankan antarmuka, pemeriksaan kode, uji, dan build. Catat versi Node.js dan pnpm. |
| U-03, U-05, U-20, U-21 | Saat fitur tender tersedia, uji status, nilai kosong, tautan resmi dan pemulihan filter saat kembali dari detail. Periksa kedua tema, papan ketik, desktop dan ponsel. |
| U-11, U-12, U-22 | Bersama QA, periksa alur login, bagian publik pada detail terkunci, muat ulang halaman detail dan respons galat API di kedua mode operasi. |

## Serah terima

Kirim ke QA rute halaman Sumber, kondisi awal PostgreSQL, respons tiruan yang dipakai, dan langkah untuk mengulang impor serta pengajuan ulang URL. Sampaikan ke Backend setiap selisih antara respons API dan kontrak. Laporkan ke Orchestrator jalur yang berubah, perintah, hasil aktual per ID uji pada masing-masing lingkungan, dan bagian yang belum diuji. [Papan tugas](task-board.md)
