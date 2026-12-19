# eProc Kharisma Cipta Kreasi

Pemantau peluang pengadaan untuk satu pengguna internal PT Kharisma Cipta Kreasi. Tujuannya agar pengguna bisa menemukan tender yang sesuai, memeriksa batas pendaftaran, lalu membuka pengumuman resmi dari satu tempat.

**Pemantauan otomatis dari URL.** Di halaman **Sumber**, pilih **Tambah URL** dan masukkan tautan daftar tender publik. Pekerja mencoba menemukan daftar, menyimpan paket, lalu memeriksa tender baru dan perubahan setiap enam jam. Daftar, detail dan hasil terakhir tetap tersedia di PostgreSQL ketika pekerja berhenti.

Portal dengan struktur yang dikenali dapat dipantau tanpa kode khusus per domain. Periksa status sumber untuk mengetahui bagian yang belum terbaca. Lihat [uji penambahan URL](docs/pengembangan/pengujian.md#uji-url-baru) dan [hasil 54 portal nyata](docs/sumber/hasil-2026-12-19.md).

## Menjalankan aplikasi lokal

Gunakan Bash, GNU Make, Docker dengan Compose yang mendukung `!override`, Python 3.13 dengan uv, Node.js 24 dan pnpm 11. Versi lengkap serta [perintah tanpa Make](docs/operasi/lingkungan.md) tersedia di panduan lingkungan. Jalankan dari akar repositori.

```sh
make setup
make password
make dev
```

`make password` meminta kata sandi minimal 12 karakter untuk satu pengguna internal. Jalankan lagi untuk menggantinya dan mengeluarkan semua browser yang masih masuk.

Buka [aplikasi lokal](http://127.0.0.1:5173/) lalu masuk. Pilih **Impor Excel** untuk membaca [Data.xlsx](Data/Data.xlsx) di server. Pada basis data kosong, hasilnya 54 sumber dan satu galat di sel B34. Impor kedua mempertahankan semua sumber dan melaporkan sel yang sama. **Tambah URL** menyimpan sumber manual atau menyorot sumber yang sudah ada. **Buka tautan** dengan mengeklik nama portal hanya bila ingin mengunjungi situs tersebut.

### Mencoba pencarian tender

Jalankan `make demo` di terminal kedua lalu buka [Semua tender](http://127.0.0.1:5173/tenders). Cari `DEMO-UB-01` untuk melihat perpanjangan pendaftaran atau `DEMO-UPI-01` untuk melihat data yang masih tersedia setelah pemeriksaan gagal. Coba filter lokasi Malang, urutkan menurut judul, lalu buka detail dan kembali dari halaman kedua.

Perintah ini membuat 18 paket simulasi berlabel **Contoh** dari HTML lokal. Tautan contoh menuju beranda pengadaan. Pengulangan mengganti data contoh beserta ID-nya dan mempertahankan sumber serta paket asli. Gunakan hanya di lingkungan pengembangan.

### Menjalankan pemeriksaan berkala

Setelah setup, jalankan `make autofetch` untuk menyalakan PostgreSQL lokal, menerapkan migrasi, mengimpor URL valid dari Excel dan menjalankan penjadwal beserta pekerja dalam satu proses. URL manual tetap diperiksa. Perubahan Excel dibaca saat proses dimulai ulang. Jalankan `make coverage` untuk melihat hasil tiap portal. Status `failed` atau `access_required` berarti jumlah paket belum diketahui. Pemeriksaan berlanjut pada jadwal berikutnya.

Di Linux dengan systemd, sesuaikan `WorkingDirectory` di `infrastructure/eproc-autofetch.service` dengan lokasi proyek, lalu gunakan `systemctl --user enable --now "$PWD/infrastructure/eproc-autofetch.service"` agar pemantauan dimulai saat masuk ke sesi pengguna. Hentikan dengan `systemctl --user disable --now eproc-autofetch.service`. Pilih satu cara menjalankan pemantauan agar jumlah pekerja tetap sesuai kapasitas mesin.

Web lokal dapat berjalan sendiri untuk mencoba demo. Untuk mengambil data dari internet, pastikan semua sumber di basis data boleh diperiksa. Jalankan `make scheduler` dan `make worker` di dua terminal terpisah. Pekerja mengunjungi **semua sumber dalam antrean**, termasuk hasil impor Excel. Hentikan masing-masing dengan Ctrl+C. Gunakan satu penjadwal dan satu pekerja pada perangkat 2 inti dan 4 GB.

Sumber baru langsung masuk antrean. Pemeriksaan berikutnya berjalan tiap enam jam dengan waktu awal tersebar. Klik status di halaman **Sumber** untuk melihat jumlah halaman, paket, pemeriksaan lengkap terakhir dan tautan yang memerlukan perhatian. Daftar sumber diperbarui setiap 30 detik. Lihat [batas pengambilan](docs/sumber/pengambilan.md) sebelum memakai hasil.

### Menilai relevansi

Untuk menggunakan DeepSeek hanya saat daftar tender gagal dibaca, isi `AI_PROVIDER=deepseek`, `DEEPSEEK_API_KEY`, `AI_DISCOVERY_ONLY=true` dan batas `AI_MONTHLY_BUDGET_IDR` di `.env`. Mulai ulang layanan setelah mengubah konfigurasi. Batas nol menonaktifkan panggilan berbayar. Dalam mode ini pekerja mengirim cuplikan HTML publik yang sudah disaring dan menguji usulan aturan di portal sebelum menerapkannya. Pekerja tidak mengirim paket untuk penilaian relevansi.

Halaman **Peluang** mengurutkan paket yang masih terbuka menurut kecocokan dengan layanan perusahaan. `make demo` menyertakan penilaian simulasi. Untuk paket asli, isi `AI_PROVIDER` di `.env` lalu mulai ulang web dan pekerja. `simulation` berjalan lokal tanpa biaya. `deepseek` memerlukan kunci API dan anggaran bulanan. Halaman **Pengaturan** menampilkan pemakaian dan sebab antrean tertunda. Baca [cara kerja dan batasnya](docs/teknis/ai.md).

### Menghubungkan akun vendor

Jalankan `make portal-key`, simpan hasilnya di `.env`, lalu mulai ulang web dan pekerja. Buka status sumber yang menampilkan detail terkunci dan pilih **Hubungkan akun**. Ikuti langkah di layar untuk menyalin cookie setelah login di portal resmi. **Putuskan akun** menghapus sesi tersebut. Lihat [batas dan penyimpanannya](docs/operasi/keamanan.md). Fitur ini baru diuji dengan portal simulasi.

### Konfigurasi dan penghentian

Penyiapan awal memasang dependensi dari lockfile, menjalankan PostgreSQL lokal dan menerapkan migrasi. Gunakan konfigurasi bawaan [contoh lingkungan](.env.example) untuk pengembangan lokal. Salin ke `.env` bila perlu penyesuaian. Pastikan `DATABASE_URL` mengarah ke basis data pengembangan sebelum menjalankan migrasi. Gunakan hanya pada perangkat tepercaya dan pertahankan alamat loopback. `COOKIE_SECURE=false` hanya untuk pengembangan tanpa HTTPS.

Tekan Ctrl+C untuk menghentikan web dan API. Jalankan `docker compose stop postgres` untuk menghentikan basis data sambil mempertahankan data. Jalankan kembali `make setup` lalu `make dev` untuk memulai lagi.

## Verifikasi

```sh
make lint
make test
make build
make e2e
```

`make e2e` membuat build baru dan memerlukan curl serta Chrome atau Chromium. Jika Chrome tidak ada di PATH, tentukan `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` atau pasang Chromium sekali saat setup dengan `uv run --project backend playwright install chromium`. Pengujian menggunakan PostgreSQL sementara dan membersihkan layanannya sendiri. Setelah dependensi, image dan browser tersedia, pengujian lokal dapat dijalankan tanpa kunci API atau akses internet.

## Mulai di sini

- Untuk memahami apa yang akan dibangun, baca [kebutuhan produk](docs/produk/kebutuhan.md).
- Untuk memahami tampilan dan implementasi, lihat [panduan antarmuka](docs/produk/antarmuka.md), [stack teknologi](docs/teknis/stack.md), dan [lingkungan pengembangan dan produksi](docs/operasi/lingkungan.md).
- Untuk melanjutkan pekerjaan, baca [serah terima](docs/pengembangan/serah-terima.md), lalu pilih tahap di [rencana pengerjaan](docs/pengembangan/rencana.md).
- Untuk bekerja secara paralel, gunakan [instruksi awal Agent Swarm](docs/agents/README.md) dan [papan tugas beserta prasyaratnya](docs/agents/task-board.md).
- Sebelum membuat commit, ikuti [panduan commit atomik](docs/pengembangan/commit.md). Pisahkan perubahan yang punya tujuan berbeda.
- Untuk meninjau portal, buka [inventaris 54 sumber](docs/sumber/inventaris.md). Data aslinya ada di [Data/Data.xlsx](Data/Data.xlsx).
- Untuk mencari spesifikasi tertentu, buka [indeks dokumentasi](docs/README.md).

## Cara menggunakan repositori ini

Dokumentasi Markdown memuat konteks yang diperlukan untuk bekerja dari sesi baru. Pengembang dapat memakai editor, agen, atau alat eksekusi apa pun. Riwayat percakapan dan konfigurasi pribadi tidak diperlukan.

Pilihan AI di aplikasi terpisah dari alat pengembangan. DeepSeek adalah penyedia awal yang direncanakan. [Kontrak AI](docs/teknis/ai.md) menjelaskan cara mengganti penyedia dan cara menjalankan pengujian tanpa akun API.
