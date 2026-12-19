# Indeks dokumentasi

[Beranda proyek](../README.md) · [Posisi terakhir](pengembangan/serah-terima.md) · [Keputusan](pengembangan/keputusan.md)

## Peta bacaan

| Pertanyaan | Dokumen acuan |
| --- | --- |
| Apa yang dibutuhkan pengguna dan apa batasnya? | [Kebutuhan produk](produk/kebutuhan.md) |
| Bagaimana pengguna menemukan dan memeriksa peluang? | [Panduan antarmuka](produk/antarmuka.md) |
| Dari mana daftar portal berasal? | [Inventaris sumber](sumber/inventaris.md) |
| Bagaimana URL menjadi daftar tender yang dapat diperiksa? | [Pengambilan tender](sumber/pengambilan.md) |
| Apa yang sudah terbukti saat domain baru ditambahkan? | [Uji URL baru](pengembangan/pengujian.md#uji-url-baru) |
| Portal mana yang sudah terbaca dan apa kendalanya? | [Hasil 19 Desember 2026](sumber/hasil-2026-12-19.md) |
| Komponen mana yang bertanggung jawab atas setiap proses? | [Arsitektur](teknis/arsitektur.md) |
| Teknologi dan alat apa yang digunakan? | [Stack teknologi](teknis/stack.md) |
| Bagaimana mengidentifikasi paket, perubahan, dan tenggat? | [Model data](teknis/model-data.md) |
| Bagaimana mengganti penyedia atau bekerja tanpa API? | [Kontrak AI](teknis/ai.md) |
| Data apa yang boleh diakses dan dikirim keluar? | [Keamanan dan privasi](operasi/keamanan.md) |
| Apa yang berjalan secara lokal dan di VPS Ubuntu? | [Lingkungan pengembangan dan produksi](operasi/lingkungan.md) |
| Bagaimana memasang, mencadangkan dan memulihkan di VPS? | [Menjalankan eProc di VPS](operasi/produksi.md) |
| Bagaimana mengelola VPS, biaya, dan kegagalan? | [Kapasitas dan biaya](operasi/kapasitas-dan-biaya.md) |
| Mana yang sudah disepakati dan mana yang masih terbuka? | [Catatan keputusan](pengembangan/keputusan.md) |
| Apa urutan implementasinya? | [Rencana pengerjaan](pengembangan/rencana.md) |
| Bagaimana memisahkan perubahan sebelum commit? | [Panduan commit atomik](pengembangan/commit.md) |
| Bagaimana membuktikan suatu bagian selesai? | [Skenario penerimaan](pengembangan/pengujian.md) |
| Bagaimana berpindah alat atau melanjutkan sesi? | [Serah terima](pengembangan/serah-terima.md) |

## Pengembangan dengan Agent Swarm

Mulai dari [panduan dan instruksi awal](agents/README.md). Pilih tugas di [papan tugas](agents/task-board.md), lalu gunakan [alur kerja](agents/workflow.md), [kepemilikan berkas](agents/ownership.md) dan [kontrak antarperan](agents/contracts.md).

Panduan peran tersedia untuk [Orchestrator](agents/orchestrator.md), [Frontend](agents/frontend.md), [Backend](agents/backend.md), [Scraper](agents/scraper.md), [AI](agents/ai.md), [DevOps](agents/devops.md) dan [QA](agents/qa.md).

## Cara membaca status

- **Disepakati** berarti kebutuhan atau batasan yang ditetapkan pemilik proyek.
- **Usulan** berarti rancangan yang dapat diubah saat ada bukti atau keputusan baru. Seluruh rincian teknis dan urutan pengerjaan berstatus usulan kecuali ditandai berbeda.
- **Observasi** berarti hasil pembacaan data atau portal pada tanggal pemeriksaan. Kondisi portal bisa berubah.
- **Terverifikasi** berarti ada pemeriksaan yang dapat diulang beserta hasilnya. Status ini berlaku hanya untuk hal yang diuji.

Gunakan kode `K-xx` untuk menelusuri kebutuhan dan `U-xx` untuk skenario uji. Bila ada perubahan, perbarui dokumen acuan dan tautkan dari halaman lain. Simpan alasan perubahan keputusan di [catatan keputusan](pengembangan/keputusan.md) dan bukti pekerjaan terbaru di [serah terima](pengembangan/serah-terima.md).
