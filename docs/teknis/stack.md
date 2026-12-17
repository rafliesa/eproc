# Stack teknologi

[Indeks](../README.md) · [Arsitektur](arsitektur.md) · [Lingkungan](../operasi/lingkungan.md) · [Keputusan](../pengembangan/keputusan.md)

**Disepakati pada 17 Desember 2026.** Proyek menggunakan satu repositori dan arsitektur *modular monolith*. API, penjadwal, dan pekerja memakai modul Python yang sama dalam proses terpisah. Dependensi tahap 1 dikunci di [uv.lock](../../backend/uv.lock) dan [pnpm-lock.yaml](../../frontend/pnpm-lock.yaml). Lihat [lingkungan lokal](../operasi/lingkungan.md) untuk versi yang diuji. Teknologi untuk tahap berikutnya ditambahkan saat diperlukan.

## Antarmuka

| Tanggung jawab | Pilihan |
| --- | --- |
| Aplikasi dan navigasi | React, TypeScript, Vite, React Router |
| Komponen dan gaya | Tailwind CSS, shadcn/ui, Lucide React |
| Data dari API dan tabel | TanStack Query dan TanStack Table |
| Formulir dan validasi masukan | React Hook Form dan Zod |
| Grafik ringkasan | Recharts |
| Pengembangan dan uji | Node.js LTS, pnpm, ESLint, Prettier, Vitest, Playwright |

Vite menghasilkan berkas statis untuk Nginx. Aplikasi web mengakses REST API untuk pencarian, filter, pengurutan dan pembagian halaman. Pertahankan parameter pencarian di URL agar pengguna dapat kembali dari detail ke daftar yang sama. Lihat [panduan antarmuka](../produk/antarmuka.md).

## Backend dan pengambilan data

| Tanggung jawab | Pilihan |
| --- | --- |
| API dan kontrak | Python, FastAPI, Pydantic, OpenAPI |
| Pembacaan Excel | openpyxl dalam mode baca-saja |
| Akses data dan migrasi | PostgreSQL, Psycopg, SQLAlchemy, Alembic |
| Penjadwalan dan antrean | APScheduler dan tabel pekerjaan PostgreSQL |
| Pengambilan dan pembacaan HTML | HTTPX dan Selectolax |
| Portal dinamis dan sesi vendor | Playwright dalam proses pekerja |
| Ekstraksi teks PDF | PyMuPDF |
| AI | Adaptor per penyedia, DeepSeek sebagai integrasi awal, adaptor simulasi untuk uji lokal |
| Pengembangan dan uji | uv, Ruff, pytest |

Gunakan kolom relasional untuk identitas, nilai, tenggat dan status. Gunakan JSONB untuk aturan ekstraksi yang berbeda antarportal. Mulai pencarian dengan fasilitas pencarian teks PostgreSQL. Evaluasi pgvector hanya jika uji pencarian menunjukkan kebutuhan pencocokan semantik.

APScheduler menentukan waktu pekerjaan. PostgreSQL menyimpan antrean dan status pelaksanaan. Pekerja mengambil tugas berdasarkan waktu siap dan kunci unik. Konfigurasi AI disimpan di backend agar antarmuka pengguna dan logika tender tetap memakai [kontrak internal](ai.md).

## Susunan repositori yang direncanakan

| Lokasi | Isi |
| --- | --- |
| `frontend/src/features/` | Halaman dan logika per fitur, termasuk tender, sumber dan pengaturan |
| `frontend/src/components/` | Komponen bersama dan tata letak |
| `backend/app/modules/` | Aturan bisnis per fitur |
| `backend/app/api/` | Rute dan skema permintaan serta respons |
| `backend/app/scraping/` | Penelusuran, ekstraksi, dan validasi sumber |
| `backend/app/ai/` | Adaptor, instruksi berversi, dan skema hasil |
| `backend/app/workers/` | Penjadwal dan pemrosesan antrean |
| `backend/migrations/` dan `backend/tests/` | Migrasi Alembic dan pengujian backend |
| `infrastructure/` dan `scripts/` | Docker, Nginx dan prosedur operasional |

## Cara kerja lintas alat

1. Perbarui kebutuhan dan sepakati kontrak OpenAPI sebelum menghubungkan fitur frontend dan backend. Sertakan contoh respons sukses, kosong, parsial dan gagal.
2. Simpan `pnpm-lock.yaml` dan `uv.lock` di repositori bersama versi runtime yang digunakan. Sediakan contoh konfigurasi tanpa rahasia.
3. [Makefile](../../Makefile) menyediakan `make setup`, `make dev`, `make lint`, `make test`, `make build` dan `make e2e`. Perbarui [perintah dasar](../operasi/lingkungan.md) jika target berubah.
4. Catat keputusan arsitektur beserta alasan dan dampaknya di [catatan keputusan](../pengembangan/keputusan.md). Gunakan skenario uji dan bukti yang dapat diulang dari terminal tanpa integrasi agen.
