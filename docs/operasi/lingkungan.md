# Lingkungan pengembangan dan produksi

[Indeks](../README.md) · [Stack](../teknis/stack.md) · [Keamanan](keamanan.md) · [Kapasitas](kapasitas-dan-biaya.md)

**Disepakati** — Pengembangan lokal menggunakan pendekatan hibrida. Produksi menggunakan Docker Compose pada VPS Ubuntu tanpa panel, dengan 2 inti CPU dan RAM 4 GB. Ini rancangan lingkungan yang akan disiapkan saat implementasi.

## Penempatan proses

| Komponen | Pengembangan sehari-hari | Produksi |
| --- | --- | --- |
| Antarmuka | Vite dijalankan dengan pnpm di mesin lokal | Nginx menyajikan hasil build statis React |
| API | FastAPI dijalankan dengan uv di mesin lokal | Layanan `api` |
| Penjadwal | Proses APScheduler tersendiri saat dibutuhkan | Satu layanan `scheduler` |
| Pengambilan dan analisis | Proses pekerja lokal dengan browser yang dapat ditampilkan | Layanan `worker` dengan Playwright |
| Penyimpanan | PostgreSQL di Docker dengan volume lokal | Layanan `postgres` dengan volume persisten terpisah |
| AI | Adaptor simulasi untuk pengujian rutin | API eksternal melalui adaptor yang dikonfigurasi |

Sediakan juga mode Compose lengkap untuk uji integrasi lokal. Pisahkan nama proyek Compose, basis data, volume, dan rahasia uji dari lingkungan produksi. Jalankan hanya satu penjadwal untuk satu basis data ketika berpindah mode.

## Aliran permintaan

Pada pengembangan lokal, arahkan permintaan `/api/` dari Vite ke FastAPI. Pada produksi, Nginx menerima HTTPS dan meneruskan rute API ke layanan internal. Untuk rute tampilan seperti detail tender, Nginx perlu menyajikan aplikasi React saat halaman dibuka langsung atau dimuat ulang. Pertahankan respons galat API sebagai respons API.

Nginx menjadi pintu masuk aplikasi. Batasi PostgreSQL dan proses internal ke jaringan privat layanan. Gunakan sertifikat TLS dengan pembaruan otomatis, misalnya melalui Let's Encrypt. Simpan rahasia di luar repositori. Pastikan variabel yang masuk ke build frontend aman untuk dibaca pengguna.

## Pemeriksaan sebelum rilis

1. Bangun aplikasi dari versi dependensi yang dikunci. Jalankan pemeriksaan kode, uji lokal, lalu uji integrasi dengan Compose lengkap dan data sintetis.
2. Uji akses langsung ke detail, pengalihan rute API, autentikasi dan pemulihan setelah layanan dimulai ulang. Jalankan migrasi Alembic satu kali per rilis yang memerlukan perubahan skema.
3. Verifikasi jadwal enam jam, pemrosesan ulang tanpa duplikasi dan keberlanjutan data di volume PostgreSQL. Mulai dengan satu pekerjaan browser pada satu waktu.
4. Ukur penggunaan CPU, RAM, disk dan umur antrean sesuai [rencana kapasitas](kapasitas-dan-biaya.md). Periksa rotasi log dan pastikan rahasia tidak tercatat.
5. Buat cadangan PostgreSQL dengan `pg_dump` dan uji pemulihan terisolasi. Simpan salinan di luar VPS. Dokumentasikan cara kembali ke versi aplikasi yang sesuai dengan skema hasil pemulihan.

Perintah operasional, domain, versi image, lokasi cadangan dan mekanisme rilis akan dicatat setelah diuji. Belum ada layanan yang dipasang di VPS.
