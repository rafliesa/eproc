# Agent Swarm untuk pengembangan eProc

[Indeks](../README.md) · [Papan tugas](task-board.md) · [Alur kerja](workflow.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

Satu koordinator membagi pekerjaan kepada maksimal tiga spesialis aktif sekaligus. Ada tujuh **peran** yang dipakai bergantian. Pengembang tunggal juga bisa menjalankan urutan yang sama. Semua keputusan dan hasil penting harus bisa dibaca dari repositori tanpa riwayat obrolan.

## Mulai dari satu instruksi

Tahap 1 sampai 4 selesai secara lokal. Pemilik proyek meminta pekerjaan berlanjut otomatis ke tahap berikutnya setelah kriteria penerimaan terpenuhi, tanpa menunggu konfirmasi ulang. Jika batas sesi tercapai, gunakan papan tugas dan serah terima untuk melanjutkan. Jika ada hambatan, kerjakan bagian lain yang tidak bergantung padanya. Hormati batas akses dan anggaran yang disepakati.

> Lanjutkan eProc sebagai koordinator. Baca README.md, docs/pengembangan/serah-terima.md dan docs/agents/README.md. Cocokkan kondisi berkas dengan docs/agents/task-board.md. Gunakan maksimal tiga spesialis GPT Sol sekaligus sesuai docs/agents/workflow.md. Pilih pekerjaan yang siap, integrasikan, uji, catat bukti dan buat commit atomik berbahasa Inggris. Lanjutkan ke tahap berikutnya setelah uji penerimaan lulus. Gunakan simulasi lokal saat akses vendor, izin atau anggaran belum tersedia.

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
