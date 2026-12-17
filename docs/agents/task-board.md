# Papan tugas implementasi

[Panduan agen](README.md) · [Alur kerja](workflow.md) · [Kontrak](contracts.md) · [Tahap proyek](../pengembangan/rencana.md) · [Uji penerimaan](../pengembangan/pengujian.md)

**17 Desember 2026.** Tahap 1 sampai 5 selesai secara lokal. Tahap 6 sedang berjalan. Batas satu putaran adalah tiga spesialis aktif.

## Cara membaca dan memperbarui

- Kolom **Menunggu** berisi semua ID yang harus selesai lebih dahulu. Tanda **—** berarti tidak ada prasyarat teknis. Prasyarat tahap berikutnya mencakup hasil penerimaan tahap sebelumnya.
- **Siap** berarti bisa ditugaskan dalam cakupan yang diminta. **Menunggu** berarti prasyarat belum selesai. **Aktif** berarti sedang dikerjakan. **Ditinjau** berarti hasil sudah diserahkan. **Terhambat** berarti ada kendala yang perlu ditangani. **Selesai** berarti koordinator sudah memeriksa bukti untuk keluaran tugas tersebut. **Opsional** menunggu keputusan pemilik proyek.
- Koordinator mencatat nama pelaksana pada kolom peran saat tugas aktif. Tambahkan tautan bukti di kolom status saat tugas selesai atau alasan dan tindakan berikut saat terhambat. Perbarui status tugas turunan setiap kali prasyarat berubah.
- ID uji pada tugas komponen menunjukkan kontribusi terhadap skenario. Baris QA terakhir setiap tahap memeriksa keseluruhan alur. Catat bukti penerimaan di [serah terima](../pengembangan/serah-terima.md). Hasil tiruan, hasil portal nyata dan hasil beban dilaporkan terpisah.

## Tahap 1 · Fondasi dan impor

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| T1-01 | Backend · Sol | — | Proyek FastAPI dengan versi Python dan lockfile, skema OpenAPI serta contoh [tiga operasi sumber](contracts.md) | U-01, U-02, U-16 | [Selesai](../pengembangan/serah-terima.md) |
| T1-02 | DevOps · Sol | — | PostgreSQL lokal melalui Docker, konfigurasi contoh tanpa rahasia, perintah mulai dan pembersihan data uji terisolasi | U-16 | [Selesai](../pengembangan/serah-terima.md) |
| T1-03 | QA · Sol | — | Kasus uji untuk dua kali impor, B34, URL dengan fragmen atau parameter dan pengajuan ulang. Gunakan [inventaris](../sumber/inventaris.md) sebagai pembanding | U-01, U-02 | [Selesai](../pengembangan/serah-terima.md) |
| T1-04 | Backend · Sol | T1-01, T1-02 | Migrasi, impor workbook, daftar dan penambahan URL dengan validasi serta deduplikasi yang sama, uji PostgreSQL lokal | U-01, U-02 | [Selesai](../pengembangan/serah-terima.md) |
| T1-05 | Frontend · Sol dan koordinator | T1-01 | React, Vite, TypeScript, lockfile, halaman Sumber, impor, formulir URL dan uji interaksi dengan respons tiruan | U-01, U-02, U-16 | [Selesai](../pengembangan/serah-terima.md) |
| T1-06 | DevOps · Sol | T1-04, T1-05 | Rangkai perintah setup, dev, lint, test dan build. Serahkan langkah langsung dan versi yang diuji kepada koordinator untuk README | U-16 | [Selesai](../pengembangan/serah-terima.md) |
| T1-07 | QA · Sol | T1-03, T1-06 | Dari salinan bersih, ikuti README yang telah diperbarui. Setelah setup, uji tanpa internet dari React sampai PostgreSQL. Pastikan 54 sumber unik, galat B34 dua kali dan ID stabil | U-01, U-02, U-16 | [Selesai](../pengembangan/serah-terima.md) |

T1-04 dan T1-05 bisa berjalan bersamaan. Koordinator memeriksa contoh respons sebelum melepas T1-05 dan memuat langkah yang telah dicoba ke README sebelum menutup T1-06. Pendaftaran URL di tahap ini cukup menyimpan sumber. T3-02 menghubungkannya ke pemeriksaan otomatis.

## Tahap 2 · Tender publik

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| T2-01 | Backend · Sol | T1-07 | Skema masukan ekstraksi, migrasi paket dan versi, contoh OpenAPI pencarian serta detail | U-03, U-04, U-20 | [Selesai](../pengembangan/serah-terima.md) |
| T2-02 | Scraper · Sol | T2-01 | Pembaca tabel dan detail dari sampel lokal UB atau UPI, termasuk bukti asal dan nilai yang hilang | U-03, U-05, U-06 | [Selesai](../pengembangan/serah-terima.md) |
| T2-03 | Backend · Sol | T2-01 | Penyimpanan, riwayat, pencarian, status dan API detail dengan contoh ekstraksi sintetis | U-03, U-04, U-05, U-06 | [Selesai](../pengembangan/serah-terima.md) |
| T2-04 | Frontend · Sol dan koordinator | T2-01 | Daftar, pencarian global, filter, navigasi kembali, detail, tautan resmi dan kedua tema | U-03, U-05, U-20, U-21 | [Selesai](../pengembangan/serah-terima.md) |
| T2-05 | Backend · koordinator | T2-02, T2-03 | Hubungkan pembaca ke penyimpanan dan proses ulang sampel dengan perubahan jadwal | U-04, U-05, U-06 | [Selesai](../pengembangan/serah-terima.md) |
| T2-06 | QA · Sol | T2-04, T2-05 | Uji dari sampel sampai portal resmi, konflik status, kegagalan satu sumber, desktop dan ponsel | U-03, U-04, U-05, U-06, U-20, U-21 | [Selesai](../pengembangan/serah-terima.md) |

## Tahap 3 · Ragam sumber dan jadwal

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| T3-01 | Scraper · Sol | T2-06 | Penemuan daftar dari URL, pagination, artikel, PDF, browser dan pembatasan tujuan koneksi | U-07, U-08, U-10 | [Selesai](../pengembangan/serah-terima.md) |
| T3-02 | Backend · Sol | T2-06 | Pemeriksaan awal dari URL, antrean persisten, kunci per sumber, jadwal enam jam dan API cakupan | U-07, U-09, U-10 | [Selesai](../pengembangan/serah-terima.md) |
| T3-03 | Frontend · koordinator | T3-02 | Tampilkan cakupan, waktu sukses, kegagalan dan langkah lanjutan per sumber | U-07, U-08 | [Selesai](../pengembangan/serah-terima.md) |
| T3-04 | QA · koordinator | T3-01, T3-02, T3-03 | Uji dua halaman, siklus berulang, pengalihan, sumber gagal dan empat jadwal per sumber sehat selama 24 jam | U-07, U-08, U-09, U-10 | [Selesai](../pengembangan/serah-terima.md) |

## Tahap 4 · Akses vendor

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| T4-01 | Backend · koordinator | T3-04 | Login aplikasi internal, referensi sesi vendor, pencabutan dan API status akses | U-11, U-12 | [Selesai](../pengembangan/serah-terima.md) |
| T4-02 | Scraper · koordinator | T4-01 | Sesi terisolasi, hasil publik saat detail terkunci dan penghentian saat verifikasi interaktif | U-11, U-12 | [Selesai](../pengembangan/serah-terima.md) |
| T4-03 | Frontend · koordinator | T4-01 | Login, informasi bagian terkunci serta tindakan putus dan hubungkan ulang akun | U-11, U-12 | [Selesai](../pengembangan/serah-terima.md) |
| T4-04 | QA · koordinator | T4-02, T4-03 | Uji anonim, sesi kedaluwarsa dan isolasi dua portal simulasi. Laporkan akses nyata secara terpisah | U-11, U-12 | [Selesai](../pengembangan/serah-terima.md) |

## Tahap 5 · Rekomendasi dan bantuan AI

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| T5-01 | AI · koordinator | T4-04 | Adaptor simulasi dan DeepSeek dengan respons tiruan, validasi bukti dan kontrol penggunaan | U-13, U-14, U-15 | [Selesai](../pengembangan/serah-terima.md) |
| T5-02 | Backend · koordinator | T4-04 | Antrean analisis, penggunaan ulang hasil valid, pencatatan biaya serta API rekomendasi | U-13, U-14 | [Selesai](../pengembangan/serah-terima.md) |
| T5-03 | Scraper · koordinator | T5-01 | Validasi lokal usulan aturan dan pertahankan versi yang berfungsi ketika usulan gagal | U-15 | [Selesai](../pengembangan/serah-terima.md) |
| T5-04 | Frontend · koordinator | T5-02 | Peluang, alasan relevansi, status belum dinilai dan penggunaan biaya | U-13, U-14 | [Selesai](../pengembangan/serah-terima.md) |
| T5-05 | QA · koordinator | T5-03, T5-04 | Uji integrasi dua format adaptor, kuota, pemulihan, penyaringan rahasia dan portabilitas | U-13, U-14, U-15, U-16 | [Selesai](../pengembangan/serah-terima.md) |

## Tahap 6 · Kesiapan operasional

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| T6-01 | DevOps · koordinator | T5-05 | Compose lengkap, Nginx, pengukuran kapasitas, cadangan dan prosedur pemulihan terisolasi | U-17, U-18, U-22 | Aktif |
| T6-02 | Scraper · koordinator | T5-05 | Laporan cakupan per sumber yang diizinkan, daftar keterbatasan dan sampel untuk beban representatif | U-17 | Aktif |
| T6-03 | Backend · koordinator | T5-05 | Uji interupsi pekerja dan konsistensi transaksi saat dilanjutkan | U-18 | Aktif |
| T6-04 | QA | T6-01, T6-02, T6-03 | Bandingkan dua mode, uji pemulihan dan ukur beban 54 sumber pada 2 inti dan RAM 4 GB | U-17, U-18, U-22 | Menunggu |

## Opsional · Kualifikasi

| ID | Peran | Menunggu | Hasil yang diserahkan | Uji | Status |
| --- | --- | --- | --- | --- | --- |
| TO-01 | AI | T5-05 | Setelah profil, izin data dan anggaran disetujui, nilai syarat paket terpilih dengan rujukan bukti | U-19 | Opsional |
| TO-02 | QA | TO-01 | Uji bukti mendukung, bertentangan dan tidak tersedia. Keputusan akhir tetap pada pengguna | U-19 | Opsional |

Tugas opsional tidak menghalangi tahap 6. Penerimaan tahap 6 mencatat kesiapan operasional. Pemasangan ke VPS mengikuti permintaan rilis tersendiri.
