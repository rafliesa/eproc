# Serah terima pekerjaan

[Beranda](../../README.md) · [Indeks](../README.md) · [Keputusan](keputusan.md) · [Rencana](rencana.md)

## Posisi terakhir — 17 Desember 2026

| Bagian | Kondisi |
| --- | --- |
| Tahap | [Stack](../teknis/stack.md), [lingkungan](../operasi/lingkungan.md) dan [arah antarmuka](../produk/antarmuka.md) telah disepakati dalam D-08 sampai D-10. Belum ada kode aplikasi, dependensi proyek, migrasi, atau deployment. |
| Koordinasi | [Panduan Agent Swarm](../agents/README.md) tersedia sesuai D-11. Ada tujuh peran. [Papan tugas](../agents/task-board.md) mencatat urutan kerja dan prasyarat. Nama rute dan contoh respons di [kontrak antarperan](../agents/contracts.md) masih berupa usulan. |
| Riwayat Git | Ikuti [panduan commit atomik](commit.md) sesuai D-12. Dalam ruang kerja bersama, koordinator memisahkan hasil agen per tujuan dan memeriksa isi setiap commit. |
| Preferensi subagen | Pengguna meminta GPT Sol untuk subagen. Pada sesi penyusunan panduan, tiga subagen memakai `gpt-6.2-sol`. Pilihan ini berlaku untuk delegasi pengembangan, terpisah dari penyedia AI aplikasi. Jika Sol tidak tersedia, sampaikan keterbatasan sebelum mengganti model. |
| Masukan | [Data/Data.xlsx](../../Data/Data.xlsx) tersedia. Lihat [inventaris](../sumber/inventaris.md) untuk nomor sumber dan keterbatasan observasi. |
| Sudah diperiksa | Struktur workbook, 54 URL unik, satu entri angka di B34, serta kecocokan tautan inventaris dengan kolom B. Pemeriksaan dokumentasi mencakup tautan internal, contoh JSON, 32 tugas tanpa siklus dependensi dan pemetaan seluruh 22 skenario ke tahap penerimaan. |
| Belum diuji | Semua skenario implementasi, akses akun vendor, biaya nyata API dan kapasitas VPS. Belum ada perintah build atau pengujian aplikasi. |
| Pekerjaan berikutnya bila implementasi dimulai | Mulai T1-01 (Backend), T1-02 (DevOps) dan T1-03 (QA) secara paralel. Frontend mulai setelah contoh OpenAPI siap. Buktikan U-01, U-02 dan U-16 dari impor sampai daftar sumber di React. |

## Memulai sesi dengan alat apa pun

1. Baca halaman ini, [kebutuhan](../produk/kebutuhan.md), dan [keputusan](keputusan.md). Periksa keadaan berkas aktual serta perubahan lokal pengguna.
2. Cocokkan tugas yang diminta dengan [rencana](rencana.md) dan [skenario penerimaan](pengujian.md). Baca kontrak teknis yang relevan. Kerjakan hanya cakupan permintaan saat itu.
3. Gunakan jalur relatif dari akar repositori. Simpan contoh masukan yang aman, instruksi pemasangan, perintah, dan hasil yang diperlukan untuk mengulang pekerjaan tanpa fasilitas khusus suatu agen.
4. Saat menyiapkan proyek, dokumentasikan versi yang dibutuhkan, cara memasang dependensi, menjalankan aplikasi, menguji tanpa internet, dan membersihkan data uji. Bedakan target Makefile yang direncanakan dari perintah yang sudah bisa dijalankan.
5. Perbarui posisi terakhir setelah memeriksa hasil. Jelaskan perbedaan antara rancangan, yang sudah berjalan lokal, dan yang sudah diuji terhadap portal nyata.

## Format pembaruan

Salin bagian berikut untuk mencatat pekerjaan yang substansial. Simpan bukti ringkas yang dapat dipakai pengembang berikutnya tanpa membuka sesi sebelumnya.

```markdown
### Tanggal dan tujuan

- Kebutuhan dan tahap terkait
- Perubahan beserta jalur berkas relatif
- Hash dan tujuan tiap commit yang sudah dibuat, beserta hasil verifikasinya
- Keputusan baru dan alasan
- Perintah verifikasi, lingkungan, ID uji dan hasil aktual
- Bagian yang belum diuji atau masih terhambat
- Langkah berikutnya dan hasil yang diharapkan
```
