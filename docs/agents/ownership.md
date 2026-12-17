# Kepemilikan berkas

[Panduan agen](README.md) · [Alur kerja](workflow.md) · [Susunan repositori](../teknis/stack.md)

Batas berikut berlaku selama implementasi. Sebagian besar jalur masih berupa rencana. Gunakan jalur dari akar repositori. Jika dua aturan cocok, gunakan aturan yang paling spesifik.

| Penulis | Area tulis | Batas |
| --- | --- | --- |
| Orchestrator | `README.md`, `docs/` dan catatan integrasi | Satu penulis untuk status, keputusan dan kontrak bersama. Dapat mendelegasikan dokumen tertentu secara eksplisit. |
| Frontend | `frontend/` termasuk manifest, lockfile, klien API dan uji komponen | Perubahan format respons dibahas dengan Backend. |
| Backend | `backend/` termasuk manifest, lockfile, migrasi, OpenAPI, uji modul, API, pekerja dan penjadwal | Kecuali empat direktori khusus Scraper dan AI di bawah. |
| Scraper | `backend/app/scraping/`, `backend/tests/scraping/` | Mengembalikan hasil ekstraksi kepada Backend. |
| AI | `backend/app/ai/`, `backend/tests/ai/` | Mengembalikan hasil tervalidasi kepada Backend. |
| DevOps | `infrastructure/`, `scripts/`, Compose di akar, `Makefile`, `.env.example`, `.gitignore` | Pemilik modul memberi perintah dasar dan kebutuhan konfigurasi. |
| QA | `tests/` di akar, termasuk contoh data bersama dan uji lintas sistem | Laporkan cacat kepada pemilik modul. |

[Workbook](../../Data/Data.xlsx) adalah masukan baca-saja. Jangan menulis ulang workbook, menyalin rahasia ke data uji, atau membersihkan perubahan yang sudah ada sebelum tugas. Untuk jalur baru di luar tabel, koordinator menunjuk satu pemilik sebelum berkas dibuat.

## Jika pekerjaan bersinggungan

- **Dependensi baru** — Scraper atau AI menyampaikan nama paket, alasan dan tes yang membutuhkannya ke Backend. Backend memperbarui manifest beserta lockfile dalam satu perubahan, lalu mengabari konsumen.
- **Kontrak berubah** — Kirim contoh lama dan baru kepada koordinator serta konsumen. Ikuti [prosedur perubahan](contracts.md). Penulis OpenAPI tetap Backend.
- **Dua tugas di area yang sama** — Koordinator mengurutkan tugas atau mencatat pemisahan jalur yang jelas dalam penugasan. Jangan menjalankan dua penulis pada satu berkas.
- **Lingkungan uji bersama** — Pisahkan basis data, volume, port dan keluaran pengujian per penugasan yang berjalan bersamaan. Jika hanya ada satu lingkungan, gunakan bergantian. Hanya satu proses menjalankan migrasi pada basis data yang sama.
- **Pergantian penulis** — Pastikan penulis sebelumnya sudah berhenti. Catat berkas yang berubah, tes terakhir, dan sisa kerja sebelum mengalihkan tugas. Periksa kembali perubahan lokal setelah perpindahan.
