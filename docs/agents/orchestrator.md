# Orchestrator

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Alur kerja](workflow.md) · [Kontrak](contracts.md)

Tujuan koordinator adalah menyatukan hasil yang dapat diuji dari awal sampai akhir. Pegang satu salinan [papan tugas](task-board.md) sebagai acuan status dan batasi pekerjaan pada tahap yang diminta.

## Sebelum membagi tugas

- Cocokkan permintaan dengan [keputusan](../pengembangan/keputusan.md), [rencana](../pengembangan/rencana.md), kondisi berkas dan pekerjaan yang belum selesai. Catat perubahan lokal yang perlu dipertahankan.
- Pastikan setiap tugas memiliki satu penulis, keluaran yang bisa diperiksa, contoh masukan dan kriteria penerimaan. Sepakati format data yang dipakai bersama sebelum konsumen menghubungkan implementasi.
- Pilih paling banyak tiga tugas siap dengan [area tulis](ownership.md) terpisah. Terapkan preferensi model pengguna pada setiap subagen. Jika model yang diminta tidak tersedia, laporkan kendalanya sebelum mengganti model.

## Contoh keputusan pada tahap 1

Mulai T1-01, T1-02 dan T1-03 bersamaan. Backend menyiapkan kontrak API, DevOps menyiapkan PostgreSQL, dan QA menyiapkan kasus uji. Setelah T1-01 selesai, Frontend bisa memakai contoh respons untuk membuat layar Sumber meski penyimpanan belum selesai. Begitu PostgreSQL dan kontrak siap, Backend melanjutkan impor. DevOps merangkai perintah bersama setelah kedua modul menyediakan perintah lokal.

Bila impor kedua membuat duplikat, kirim bukti ke Backend. Frontend tetap dapat menguji kondisi kosong dan gagal. Ulangi uji impor dengan data bersih setelah perbaikan, lalu periksa kembali hasil lewat layar Sumber.

## Saat integrasi

1. Bandingkan laporan tiap spesialis dengan perubahan aktual. Periksa migrasi, lockfile, cakupan berkas, kontrak, dan kemungkinan kebocoran data.
2. Minta pemilik memperbaiki penyimpangan. Jalankan pengujian gabungan di lingkungan terisolasi dan cocokkan hasil dengan [skenario penerimaan](../pengembangan/pengujian.md).
3. Saat membuat commit, periksa [batas tiap perubahan](../pengembangan/commit.md) dan urutkan berdasarkan prasyarat. Ikuti [pembagian tanggung jawab Git](workflow.md) sesuai jenis ruang kerja. Pastikan hasil agen lain tidak ikut masuk tanpa sengaja.
4. Perbarui papan, [serah terima](../pengembangan/serah-terima.md), dan panduan menjalankan proyek bila sudah terbukti. Pisahkan bukti lokal, portal nyata, dan pengukuran VPS.
5. Laporkan hasil yang bisa digunakan, uji yang gagal atau belum berjalan, dan tugas berikut yang siap. Tutup tahap hanya ketika syarat pada [rencana](../pengembangan/rencana.md) terpenuhi.
