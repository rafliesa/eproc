# Lingkungan pengembangan dan produksi

[Indeks](../README.md) · [Stack](../teknis/stack.md) · [Keamanan](keamanan.md) · [Kapasitas](kapasitas-dan-biaya.md)

**Disepakati** — Pengembangan lokal menggunakan pendekatan hibrida. Produksi menggunakan Docker Compose pada VPS Ubuntu tanpa panel, dengan 2 inti CPU dan RAM 4 GB. Kedua mode tersedia dan menghasilkan respons API yang sama pada data contoh. Pemasangan di VPS mengikuti [panduan produksi](produksi.md) dan belum dijalankan.

## Menjalankan tanpa Make

Versi yang diuji di Linux adalah Python 3.13.15, uv 0.11.21, Node.js 24.21.0, pnpm 11.27.0, Docker 29.8.1, Compose 5.4.0, PostgreSQL 17.11 dan GNU Make 4.4.1. Gunakan Bash dengan dukungan `wait -n`. Pengujian browser memakai Chrome 154. Gunakan [versi Python](../../backend/.python-version) dan [versi Node](../../frontend/.node-version) yang tercatat di repositori. Penyiapan pertama memerlukan akses ke paket dan image yang belum tersedia lokal.

Jalankan dari akar proyek. Perintah ini menggunakan [konfigurasi lokal contoh](../../.env.example). Jika memakai `.env`, sesuaikan jalur pada perintah berikut. Variabel yang sudah diekspor di shell bisa mengesampingkan nilai dari berkas.

```sh
docker compose up -d --wait postgres
(cd backend && uv sync --locked && uv run --locked --env-file ../.env.example alembic upgrade head)
(cd frontend && pnpm install --frozen-lockfile)
```

Mulai API dan frontend di dua terminal berbeda dari akar proyek.

```sh
cd backend
uv run --locked --env-file ../.env.example uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```sh
cd frontend
pnpm dev
```

Akses [web](http://127.0.0.1:5173/) dan [OpenAPI lokal](http://127.0.0.1:8000/openapi.json). Jika port terpakai, gunakan `make dev API_PORT=8100 WEB_PORT=5174`. Untuk cara manual, sesuaikan `--port` Uvicorn dan jalankan `API_TARGET=http://127.0.0.1:8100 pnpm dev --port 5174`. Port PostgreSQL pengembangan adalah 55432 di loopback. Nama pengguna dan kata sandi lokal contoh hanya dipakai untuk data pengembangan. Jangan gunakan konfigurasi ini di VPS.

### Pemeriksaan dan pembersihan

Untuk menjalankan demo lokal, gunakan `cd backend && uv run --locked --env-file ../.env.example python -m app.demo`. Untuk pemeriksaan langsung, jalankan dua proses berikut dari akar proyek di terminal terpisah. Gunakan berkas lingkungan yang sama dengan API. Proses pekerja mengakses portal eksternal dalam antrean. Chrome atau Chromium membutuhkan dukungan sandbox di lingkungan pekerja.

```sh
cd backend && uv run --locked --env-file ../.env.example python -m app.scheduler
cd backend && uv run --locked --env-file ../.env.example python -m app.worker
```

Perintah berikut setara dengan pemeriksaan di [Makefile](../../Makefile). Pastikan browser tersedia sebelum perintah terakhir. Bila diperlukan, tetapkan `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` ke jalur browser. Tanpa variabel ini, pengujian mencari `google-chrome` di PATH lalu Chromium bawaan Playwright.

```sh
(cd backend && uv run --locked ruff check . ../tests && uv run --locked ruff format --check . ../tests)
(cd frontend && pnpm lint && pnpm format:check)
bash scripts/local.sh test
(cd frontend && pnpm test && pnpm build)
bash scripts/local.sh e2e
```

[Skrip lokal](../../scripts/local.sh) menjalankan setiap kelompok uji PostgreSQL dengan proyek Compose terpisah, port loopback dinamis dan penyimpanan sementara di memori. Uji browser menggunakan build statis, API dan basis data uji yang baru. Layanan uji dihentikan otomatis saat skrip berakhir. Jika proses terhenti paksa, periksa `docker compose ls` dan pastikan nama proyek uji sebelum membersihkan hanya proyek tersebut.

Untuk menjalankan pytest langsung di port uji tetap 55433, gunakan perintah berikut. Tanpa `TEST_DATABASE_URL`, pytest melewati skenario integrasi PostgreSQL.

```sh
docker compose --profile test up -d --wait postgres-test
(cd backend && uv run --locked --env-file ../.env.example pytest)
docker compose --profile test rm --stop --force postgres-test
```

Setelah penyiapan, pengujian tanpa pengambilan paket bisa diulang dengan `UV_OFFLINE=1 npm_config_offline=true make test e2e` bila image dan browser sudah terpasang. [Uji alur browser](../../tests/test_sources_e2e.py) menolak permintaan ke origin di luar aplikasi. Tautan portal dibuka hanya atas tindakan pengguna.

### Penerimaan kedua mode

`make acceptance` menjalankan uji browser di mode hibrida dan Compose lengkap, membandingkan respons API, lalu mengukur 54 portal sintetis selama tiga periode. Uji ini juga mematikan pekerja, memulihkan cadangan dan membuat ulang semua kontainer. Siapkan sekitar 45 menit, cgroup v2 dan Docker dengan driver systemd. Semua layanan dibatasi pada dua inti CPU. [Portal sintetis](../../tests/portals/server.py) berada di jaringan Docker terisolasi, sehingga pekerja tidak dapat menjangkau portal nyata.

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

[Panduan produksi](produksi.md) memuat perintah pemasangan, sertifikat, cadangan, pemulihan dan rilis. Domain, lokasi serta masa simpan cadangan masih perlu diputuskan. Belum ada layanan yang dipasang di VPS.
