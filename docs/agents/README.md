# Agent Swarm untuk pengembangan eProc

[Indeks](../README.md) · [Papan tugas](task-board.md) · [Alur kerja](workflow.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

Satu koordinator membagi pekerjaan kepada maksimal tiga spesialis aktif sekaligus. Ada tujuh **peran** yang dipakai bergantian. Pengembang tunggal juga bisa menjalankan urutan yang sama. Semua keputusan dan hasil penting harus bisa dibaca dari repositori tanpa riwayat obrolan.

## Mulai dari satu instruksi

Tahap 1 selesai. Setelah pemilik proyek meminta tahap berikutnya, berikan instruksi berikut kepada koordinator.

> Kerjakan tahap 2 eProc sebagai koordinator. Baca README.md, docs/pengembangan/serah-terima.md dan docs/agents/README.md. Periksa kondisi berkas, lalu ikuti docs/agents/workflow.md dan docs/agents/task-board.md. Gunakan maksimal tiga spesialis sekaligus sesuai kemampuan alat dan pilihan model pengguna. Kerjakan hanya tugas yang prasyaratnya terpenuhi. Gunakan sampel lokal untuk daftar dan detail tender. Integrasikan hasil, jalankan U-03 sampai U-06, U-20 dan U-21, lalu catat hasil aktual dan hambatan. Ulangi uji tahap 1 untuk memeriksa regresi. Akhiri setelah tahap 2 tanpa mengakses portal, memakai API berbayar, atau memasang layanan di VPS.

Instruksi ini dapat disalin sebagai teks biasa. Belum ada perintah otomatis untuk memulai agen. Bila mengganti tahap, sesuaikan pula ID uji dan izin akses dengan tugas tersebut.

## Pilih panduan sesuai tugas

| Peran | Hasil utama |
| --- | --- |
| [Orchestrator](orchestrator.md) | Menentukan tugas siap, menyepakati kontrak, mengintegrasikan hasil dan mencatat bukti |
| [Frontend](frontend.md) | Halaman React, navigasi dan uji interaksi |
| [Backend](backend.md) | Impor Excel, FastAPI, PostgreSQL, migrasi, antrean dan penjadwalan |
| [Scraper](scraper.md) | Penelusuran dan ekstraksi daftar, detail serta lampiran |
| [AI](ai.md) | Adaptor penyedia, validasi bukti dan simulasi |
| [DevOps](devops.md) | Lingkungan lokal, Compose, perintah bersama dan pemulihan |
| [QA](qa.md) | Uji lintas komponen, pemeriksaan independen dan langkah reproduksi |

## Apa yang dibaca setiap agen

1. Baca [posisi terakhir](../pengembangan/serah-terima.md), baris tugas beserta prasyaratnya, dan panduan peran.
2. Baca [pembagian berkas](ownership.md) dan bagian [kontrak](contracts.md) yang dipakai. Ikuti [batas akses](../operasi/keamanan.md).
3. Gunakan [kebutuhan](../produk/kebutuhan.md) dan [skenario penerimaan](../pengembangan/pengujian.md) sebagai acuan hasil. Jika berkas berbeda dari papan, laporkan selisihnya sebelum menimpa pekerjaan.
4. Ikuti [panduan commit atomik](../pengembangan/commit.md). Di ruang kerja bersama, setiap spesialis menyerahkan kelompok perubahan per tujuan kepada koordinator yang mengelola staging dan commit.

Pilihan model untuk agen pengembangan berlaku pada penugasan. Penyedia [AI aplikasi](../teknis/ai.md) diatur terpisah. Proses pengembangan ini tidak menambah layanan di VPS.
