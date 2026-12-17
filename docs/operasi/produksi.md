# Menjalankan eProc di VPS

[Indeks](../README.md) · [Lingkungan](lingkungan.md) · [Kapasitas](kapasitas-dan-biaya.md) · [Keamanan](keamanan.md)

Panduan ini untuk Ubuntu tanpa panel dengan 2 inti CPU dan RAM 4 GB. Semua layanan berjalan lewat [Compose produksi](../../compose.production.yaml) dan satu [skrip operasi](../../scripts/production.sh). **Belum ada pemasangan di VPS nyata.** Uji lokal dan batasnya tercatat di [serah terima](../pengembangan/serah-terima.md).

## Pemasangan pertama

Prasyaratnya Docker Engine dengan Compose, Git, dan domain yang mengarah ke VPS. Buka port 80 dan 443. Port yang diterbitkan Docker tidak melewati aturan UFW, sehingga hanya layanan `web` yang menerbitkan port.

```sh
git clone <alamat-repositori> /opt/eproc && cd /opt/eproc
scripts/production.sh init
scripts/production.sh up
scripts/production.sh check-browser
scripts/production.sh password
```

1. `init` membuat `.env.production` dengan rahasia acak dan sertifikat sementara 30 hari. Simpan salinan berkas ini di pengelola kata sandi. Tanpa `PORTAL_SESSION_KEY`, akun vendor perlu dihubungkan ulang.
2. `up` membangun image, menjalankan migrasi satu kali, lalu menunggu semua layanan siap. Image diberi label revisi Git.
3. `check-browser` harus menampilkan “Chromium berjalan dengan sandbox”. Jika gagal, portal dinamis tidak terbaca, sedangkan portal biasa tetap diperiksa. Ubuntu 23.10 ke atas membatasi user namespace melalui AppArmor dan kombinasi ini belum diuji. Perbaiki profil AppArmor. Jangan mematikan sandbox.
4. `password` membuat kata sandi internal. Setelah login, impor sumber dari halaman **Sumber**. Pekerja langsung mulai mengunjungi portal dalam antrean.

Analisis AI nonaktif sampai `AI_PROVIDER`, kunci, tarif dan anggaran diisi di `.env.production`. Jalankan `up` setelah mengubahnya.

## Sertifikat HTTPS

Nginx membaca `tls/fullchain.pem` dan `tls/privkey.pem`. Port 80 hanya melayani verifikasi Let's Encrypt dan pengalihan ke HTTPS. Pasang Certbot di Ubuntu, lalu simpan skrip berikut sebagai `/etc/letsencrypt/renewal-hooks/deploy/eproc` dan jadikan dapat dieksekusi.

```sh
#!/bin/sh
set -e
cd /opt/eproc
install -m 600 "$RENEWED_LINEAGE/privkey.pem" tls/privkey.pem
install -m 644 "$RENEWED_LINEAGE/fullchain.pem" tls/fullchain.pem
scripts/production.sh reload-tls
```

```sh
certbot certonly --webroot --webroot-path /opt/eproc/acme --domain tender.example.com
```

Certbot menjalankan skrip itu setelah sertifikat pertama dan setiap pembaruan. Penerbitan dari Let's Encrypt belum diuji karena memerlukan domain.

## Cadangan

Buat pasangan kunci di perangkat **selain VPS** dengan `age-keygen -o eproc-cadangan.key`. Isi `AGE_RECIPIENT` di `.env.production` dengan kunci publik yang ditampilkan. Server hanya dapat mengenkripsi, sehingga isi cadangan tetap tertutup bila server atau tempat penyimpanan bocor. Kehilangan kunci privat berarti cadangan tidak dapat dibuka.

```sh
scripts/production.sh backup /var/backups/eproc
```

Jadwalkan perintah itu tiap hari lewat cron, lalu salin hasilnya ke lokasi lain. Lokasi dan masa simpan belum diputuskan. Skrip tidak menghapus cadangan lama.

Cadangan memuat paket, versi, jadwal, aturan, hasil analisis dan hash kata sandi. Isi sesi login dan sesi vendor sengaja tidak ikut, agar akses yang sudah dicabut tidak hidup lagi. Setelah pemulihan, login dan hubungkan ulang akun vendor.

## Uji dan pemulihan cadangan

`verify` memulihkan cadangan ke PostgreSQL sementara tanpa jaringan luar, menampilkan jumlah data, lalu menghapus lingkungan itu. Jalankan secara berkala di perangkat yang menyimpan kunci privat.

```sh
scripts/production.sh verify eproc-20261217T010000Z.dump.age eproc-cadangan.key
```

Untuk pemulihan sebenarnya di server baru, siapkan `.env.production`, lalu jalankan perintah berikut. Bawa kunci privat hanya selama pemulihan.

```sh
scripts/production.sh restore <cadangan> <kunci-privat>
scripts/production.sh up
scripts/production.sh status
```

`restore` menolak basis data yang sudah berisi tabel dan membatalkan semuanya bila terjadi galat. Untuk mengganti data di server yang sama, hentikan layanan dengan `scripts/production.sh compose down`. Tetapkan `EPROC_PROJECT` ke nama baru untuk semua perintah berikutnya, termasuk cron dan skrip sertifikat. Volume lama tetap tersedia sampai hasilnya diperiksa.

## Rilis dan kembali ke versi sebelumnya

1. Jalankan `backup`, `git pull`, lalu `up`. Layanan aplikasi menunggu migrasi berhasil.
2. Jika rilis tidak membawa migrasi baru, `git checkout <revisi-lama>` lalu `up` mengembalikan versi.
3. Jika ada migrasi baru, versi lama menolak berjalan pada skema yang lebih baru. Pulihkan cadangan sebelum rilis ke proyek baru dengan revisi lama.

## Pemeriksaan rutin

| Perintah | Yang diperiksa |
| --- | --- |
| `scripts/production.sh status` | `late` bernilai `true` bila pekerjaan tertua menunggu lebih dari enam jam. `checks_last_6h` merangkum hasil terakhir. `running` juga menghitung pekerjaan terputus yang belum diulang. |
| `scripts/production.sh compose exec -T api python -m app.status --sources` | Tabel cakupan tiap sumber beserta alasannya. |
| `scripts/production.sh compose ps` | Semua layanan berjalan. `migrate` selesai dengan kode 0. |
| `scripts/production.sh compose logs --since 1h worker` | Galat pekerja. Log tiap layanan dibatasi 3 berkas berukuran 10 MB. |

Layanan mulai kembali otomatis setelah proses mati atau server dinyalakan ulang. Pekerjaan yang terputus diulang dari awal tanpa menggandakan paket. Jalankan satu `scheduler` dan satu `worker`.
