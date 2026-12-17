# Alur kerja lintas alat

[Panduan agen](README.md) · [Orchestrator](orchestrator.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

## Satu putaran kerja

1. **Pilih tugas.** Koordinator memeriksa permintaan pengguna, status aktual dan prasyarat di papan. Pilih tugas yang bisa berjalan tanpa saling menimpa. Tugas opsional memerlukan keputusan terpisah.
2. **Bagikan konteks.** Catat pelaksana dan ubah status sebelum mengirim penugasan. Beri setiap spesialis ID, hasil, berkas yang boleh ditulis, dependensi, uji dan batas akses. Gunakan format di bawah agar sesi baru bisa bekerja tanpa riwayat.
3. **Kerjakan dan uji.** Setiap spesialis memeriksa berkas awal, mengerjakan bagiannya, dan menjalankan pemeriksaan lokal yang tersedia. Laporkan hambatan beserta pekerjaan yang masih bisa dilanjutkan. Batasi proses bersamaan jika lingkungan uji dipakai bersama.
4. **Gabungkan hasil.** Koordinator memeriksa perubahan per jalur dan hasil uji. Satukan kontrak serta migrasi sebelum menghubungkan konsumen. QA mengulang alur gabungan dengan masukan yang sama. Jika gagal, buka kembali tugas penyebab dan tunda tugas yang bergantung pada hasil itu.
5. **Tutup atau lanjutkan.** Koordinator mencatat bukti dan memperbarui [serah terima](../pengembangan/serah-terima.md). Ambil tugas siap berikutnya dalam lingkup permintaan. Pada batas tahap, periksa semua syarat di [rencana](../pengembangan/rencana.md). Jika lulus, lanjutkan otomatis sesuai [instruksi pemilik proyek](README.md).

## Commit saat agen bekerja paralel

Ikuti [panduan commit atomik](../pengembangan/commit.md) saat menyusun dan mengintegrasikan hasil. Pisahkan perubahan berdasarkan tujuan meskipun dikerjakan oleh agen yang sama.

- **Ruang kerja bersama.** Semua agen memakai indeks Git yang sama. Hanya koordinator yang melakukan staging dan commit. Spesialis menyerahkan daftar jalur atau bagian perubahan per tujuan beserta bukti uji. Pastikan penulis sudah selesai mengubah bagian yang akan dipilih.
- **Salinan kerja terpisah.** Jika penugasan mencakup commit, spesialis menyerahkan hash berurutan, prasyarat dan hasil uji per commit. Koordinator mempertahankan batas perubahan saat integrasi.
- **Satu perubahan lintas peran.** Jika perubahan kontrak API dan pembaruan klien harus masuk bersamaan agar aplikasi tetap berfungsi, satukan keduanya dengan tes terkait. Perubahan tampilan yang berdiri sendiri masuk commit terpisah.

## Format penugasan

```text
Tugas dan peran    T1-05 · Frontend
Tujuan             Halaman Sumber menampilkan hasil impor dan menerima satu URL.
Baca               docs/agents/frontend.md, docs/agents/contracts.md, hasil T1-01
Tulis              frontend/ termasuk uji dan berkas kunci JavaScript
Masukan            Contoh OpenAPI dari Backend, respons tiruan untuk uji komponen
Verifikasi         U-01 dan U-02 pada UI. Uji gabungan pada T1-07.
Commit             Pisahkan tampilan hasil impor dan formulir tambah URL bila keduanya bisa diuji sendiri.
Batas              Tanpa akses portal, API berbayar atau perubahan skema backend
Kembalikan         Jalur perubahan, perintah, hasil, hambatan dan kebutuhan integrasi
```

## Format laporan spesialis

```text
ID tugas, peran, tanggal, revisi atau keadaan awal
Berkas berubah dan hasil yang bisa dipakai peran berikutnya
Usulan judul commit dalam bahasa Inggris, bagian perubahan, prasyarat, hash jika sudah dibuat
Perintah yang dijalankan, lingkungan serta data uji
ID uji, hasil yang diharapkan, hasil aktual, lulus/gagal/belum diuji
Hambatan, dampak, cara mengulang dan usulan pemilik tindak lanjut
```

Kirim laporan kepada koordinator. Hanya koordinator yang memperbarui papan dan menyalin bukti penting ke repositori. Hapus rahasia dari contoh, keluaran perintah dan laporan.

## Jika alat atau sesi berubah

- **Ruang kerja bersama.** Gunakan batas tulis yang disepakati. Periksa perubahan sebelum dan setelah tugas. Hindari format ulang seluruh repositori.
- **Salinan kerja terpisah.** Pastikan semua penulis mulai dari acuan yang sama, termasuk dokumen dan masukan yang diperlukan. Serahkan perubahan beserta revisi dasarnya. Ulangi uji setelah integrasi.
- **Tanpa dukungan agen paralel.** Jalankan penugasan secara berurutan dengan peran yang sesuai. Pertahankan pemisahan uji modul dan uji gabungan. Catat bila pemeriksaan dilakukan oleh orang atau sesi yang sama.
- **Terputus di tengah pekerjaan.** Periksa siapa yang masih aktif dan hasil yang benar-benar tersimpan. Jangan menugaskan ulang berkas sebelum penulis sebelumnya berhenti. Catat langkah terakhir yang terverifikasi dan lanjutkan dari sana.
