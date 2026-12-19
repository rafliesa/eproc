# Rencana pengerjaan

[Indeks](../README.md) · [Keputusan](keputusan.md) · [Pengujian](pengujian.md) · [Serah terima](serah-terima.md)

Urutan ini adalah usulan untuk membuktikan fungsi secara bertahap. Tahap 1 sampai 5 selesai secara lokal pada 17 Desember 2026. Lihat [bukti pelaksanaan](serah-terima.md). Tahap 6 masih terbuka. Kode uji merujuk ke [skenario penerimaan](pengujian.md).

Gunakan [papan tugas Agent Swarm](../agents/task-board.md) untuk melihat penanggung jawab, dependensi dan status pelaksanaan tiap tahap. Kriteria penerimaan tahap tetap mengacu pada tabel di bawah.

| Tahap | Hasil yang dapat diperiksa | Syarat selesai |
| --- | --- | --- |
| 1. Fondasi dan impor | Siapkan [monorepo dan stack](../teknis/stack.md), kunci versi dependensi, dokumentasikan pengembangan hibrida, dan tampilkan hasil impor Excel dari PostgreSQL melalui FastAPI dan React. | U-01, U-02, U-16. Setelah penyiapan lokal, impor ulang menghasilkan data konsisten tanpa AI atau akses internet. |
| 2. Satu alur tender publik | Ambil daftar dan detail dari satu contoh tabel, simpan versi, dan terapkan [navigasi serta tampilan](../produk/antarmuka.md) dari pencarian sampai portal resmi. | U-03 sampai U-06, U-20, U-21. Uji perubahan jadwal dan alur desktop serta ponsel. |
| 3. Ragam sumber dan jadwal | Tambah URL, telusuri pagination, tangani artikel, dokumen dan browser, jalankan antrean enam jam. | U-07 sampai U-10. Portal bermasalah tidak menghentikan portal lain. |
| 4. Akses vendor | Pisahkan akses pengguna aplikasi dan sesi portal. Tangani detail terkunci, putus akun dan kedaluwarsa sesi. | U-11 dan U-12. Catat pengujian akun nyata secara terpisah ketika tersedia. |
| 5. Rekomendasi dan bantuan AI | Sambungkan adaptor simulasi dan adaptor penyedia awal. Uji rekomendasi, usulan aturan sumber, anggaran, dan penanganan hasil rusak. | U-13 sampai U-16. Pekerjaan biasa tetap berjalan saat API nonaktif. |
| 6. Kesiapan operasional | Uji setiap sumber yang dapat diakses, kumpulkan bukti cakupan, uji beban dan pemulihan dengan [Compose lengkap](../operasi/lingkungan.md) pada lingkungan setara VPS. | U-17, U-18, U-22. Nyatakan sumber yang masih terbatas serta alasan dan hasil pengukuran. |
| Opsional. Kualifikasi | Cocokkan persyaratan paket terpilih dengan fakta profil yang disetujui. | U-19 setelah batas privasi dan biaya ditetapkan. |

## Prioritas per 19 Desember 2026

Target utama adalah pemantauan otomatis setelah pengguna menambahkan URL. Gunakan 54 sumber awal sebagai sampel untuk menguji beragam struktur. Keberhasilan pada seluruh inventaris tidak menjadi prasyarat untuk menerima URL baru.

1. Ulangi [uji URL baru](pengujian.md#uji-url-baru) pada domain publik yang belum memiliki adaptor. Catat hasil awal dan pemeriksaan terjadwal berikutnya, termasuk identitas paket dan perubahan yang dapat dikonfirmasi di portal.
2. Tambahkan pembacaan daftar JSON publik generik untuk portal dinamis. Uji juga respons yang tidak berisi tender agar tidak menghasilkan paket palsu.
3. Uji perubahan struktur yang membuat aturan lama gagal. Pastikan data terakhir tetap tersedia dan aturan pengganti lolos validasi sebelum digunakan.

## Urutan sampel portal

Mulai dengan data uji lokal yang mewakili tabel UB atau UPI. Lanjutkan ke artikel dan tautan lampiran TMII, daftar terpisah Pulo Mas Jaya, halaman dinamis Ancol atau Pelindo, dan detail terbatas MRT. Gunakan kasus UNS untuk menguji perbedaan status daftar dan detail. Lihat [inventaris](../sumber/inventaris.md) untuk referensi URL asli.

Setelah itu, uji sumber lainnya per kelompok perilaku. Simpan catatan per sumber berisi tanggal pemeriksaan, metode, cakupan daftar dan detail, hasil, batas akses dan hal yang belum dibuktikan. Kelompokkan berdasarkan hasil pengujian terbaru.

## Syarat penutupan pekerjaan

- Jelaskan kebutuhan yang dipenuhi, perubahan yang dibuat, serta cara mengulang pemeriksaan.
- Jalankan skenario terkait dengan data sintetis yang aman. Pisahkan hasil simulasi, pemeriksaan portal nyata, dan uji beban.
- Catat hal yang belum diuji dan dampaknya. Perbarui dokumen acuan dan [serah terima](serah-terima.md) agar sesi berikutnya bisa langsung melanjutkan.
