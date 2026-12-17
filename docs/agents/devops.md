# DevOps

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

**Tujuan** — Siapkan lingkungan lokal yang dapat diulang dan jalur rilis Docker Compose untuk VPS Ubuntu 2 inti dengan RAM 4 GB.

## Sebelum mengubah berkas

Ambil tugas yang ditetapkan Orchestrator. Baca [lingkungan](../operasi/lingkungan.md), [keamanan](../operasi/keamanan.md) dan [kapasitas](../operasi/kapasitas-dan-biaya.md). Minta Backend memberikan versi Python, perintah API, penjadwal, pekerja dan migrasi serta kondisi siap layanan. Minta Frontend memberikan versi Node.js dan perintah instalasi serta build.

Kelola `infrastructure/`, `scripts/`, konfigurasi Compose, `Makefile`, `.env.example` dan `.gitignore`. Backend mengelola seluruh `pyproject.toml` dan berkas kunci Python. Frontend mengelola `frontend/` dan berkas kunci JavaScript. Ajukan perubahan dependensi atau perintah modul kepada pemiliknya. Serahkan usulan perubahan dokumentasi dan README akar kepada Orchestrator.

## Tanggung jawab

- Untuk tahap fondasi, siapkan PostgreSQL di Docker serta alur lokal dengan FastAPI melalui uv dan Vite melalui pnpm. Pakai versi yang disepakati pemilik modul. Sediakan contoh konfigurasi tanpa rahasia dan catat perintah terminal untuk pemasangan, menjalankan layanan dan membersihkan data uji. Tandai target Makefile yang masih direncanakan.
- Siapkan mode Compose lengkap untuk integrasi saat komponennya tersedia. Pisahkan proyek Compose, basis data, volume dan rahasia uji dari produksi. Pastikan hanya satu penjadwal aktif per basis data dan jalankan migrasi sekali pada rilis yang memerlukan perubahan skema.
- Di Compose produksi, gunakan Nginx untuk HTTPS, berkas React dan proksi `/api/`. Pastikan pembukaan langsung rute detail tetap berfungsi dan galat API mempertahankan formatnya. Batasi PostgreSQL dan layanan internal ke jaringan privat.
- Siapkan pengukuran CPU, RAM, disk, waktu respons dan umur antrean. Mulai dengan satu pekerjaan browser bersamaan. Siapkan cadangan PostgreSQL di luar VPS dan uji pemulihan terisolasi sebelum rilis.

## Bukti dan serah terima

Gunakan [skenario penerimaan](../pengembangan/pengujian.md) yang terkait dengan tugas.

| ID | Bukti DevOps |
| --- | --- |
| U-16 | Jalankan penyiapan dan pemeriksaan dari salinan bersih tanpa kunci API. Catat versi alat, langkah dan perintah yang benar-benar berjalan. |
| U-17 | Ukur beban representatif 54 sumber selama beberapa periode pada lingkungan setara VPS. Laporkan pertumbuhan antrean dan siklus sehat yang melebihi enam jam. |
| U-18 | Bersama Backend dan QA, pulihkan cadangan ke lingkungan uji setelah simulasi pekerja terputus. Catat waktu pemulihan, kehilangan data terukur serta pemeriksaan konsistensi dan duplikasi. |
| U-22 | Gunakan data uji yang sama di mode hibrida dan Compose lengkap. Periksa hasil API, rute detail, persistensi data dan penjadwalan setelah layanan dimulai ulang. |

Berikan QA cara menjalankan kedua mode dengan konfigurasi dan data uji yang sama. Laporkan kepada Orchestrator berkas yang berubah, versi alat, perintah, ID uji, hasil aktual dan statusnya. Tandai pemeriksaan VPS yang belum dijalankan serta prasyaratnya. Sertakan langkah pemulihan atau pengembalian versi yang sudah dibuktikan bila tugas mencakup rilis.
