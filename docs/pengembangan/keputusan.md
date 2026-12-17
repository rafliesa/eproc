# Catatan keputusan

[Indeks](../README.md) · [Kebutuhan produk](../produk/kebutuhan.md) · [Rencana](rencana.md)

## Disepakati pada 17 Desember 2026

| ID | Keputusan | Konsekuensi |
| --- | --- | --- |
| D-01 | Pemantauan untuk satu perusahaan dan satu pengguna. | Prioritaskan pencarian dan pemeriksaan peluang. Akses internal tetap dilindungi. |
| D-02 | Ambil semua tender yang ditemukan dari daftar awal dan URL tambahan. | Simpan detail yang tersedia dan tautan ke portal. Penilaian relevansi tidak menyaring data saat disimpan. |
| D-03 | Pengguna cukup memasukkan URL untuk memulai. Dukung sumber yang perlu login. | Sistem menelusuri daftar dan detail. Untuk akses privat, pengguna menghubungkan akun resmi jika tersedia. |
| D-04 | Periksa sumber setiap enam jam di VPS 2 inti CPU dan RAM 4 GB. | Ukur satu putaran lengkap dan pisahkan proses web dari pekerjaan lama. |
| D-05 | Gunakan API eksternal dengan DeepSeek sebagai pilihan awal. | Konfigurasi penyedia dapat diganti. Pertahankan format internal yang konsisten. |
| D-06 | Proyek dapat dikerjakan lintas AI dan alat pengembangan. | Simpan spesifikasi, keputusan, cara uji, dan konteks kerja dalam berkas yang bisa dibaca langsung. |
| D-07 | Tunda notifikasi. | Informasi status dan kegagalan dapat diperiksa di aplikasi. |
| D-08 | Gunakan [stack React, Vite, TypeScript, FastAPI dan PostgreSQL](../teknis/stack.md) dalam satu monorepo. | Nginx menyajikan frontend statis. Proses API, penjadwal dan pekerja berbagi modul Python dengan antrean persisten di PostgreSQL. |
| D-09 | Gunakan [pengembangan hibrida dan produksi Docker Compose](../operasi/lingkungan.md) pada Ubuntu tanpa panel. | Pengembangan harian memakai PostgreSQL dalam Docker dan proses aplikasi lokal. Uji Compose lengkap sebelum rilis. |
| D-10 | Gunakan [dashboard responsif berbahasa Indonesia](../produk/antarmuka.md) dengan tema terang dan gelap. | Sediakan navigasi samping, pencarian global, tabel ringkas, status konsisten dan halaman detail tersendiri. |
| D-11 | Gunakan [Agent Swarm](../agents/README.md) untuk membagi pekerjaan pengembangan. | Satu koordinator mengatur hingga tiga spesialis aktif sekaligus. Catat kontrak, kepemilikan berkas, prasyarat dan bukti uji dalam Markdown agar pekerjaan dapat dilanjutkan lintas alat. |
| D-12 | Gunakan [commit atomik](commit.md) dengan pesan berbahasa Inggris. | Pisahkan tujuan yang independen agar dapat ditinjau dan dibatalkan sendiri. Sertakan uji dan berkas pendukung yang diperlukan agar setiap revisi tetap konsisten. |

## Belum diputuskan

| Topik | Usulan awal | Bukti atau keputusan yang dibutuhkan |
| --- | --- | --- |
| Versi dan konfigurasi produksi | Tetapkan versi runtime dan paket saat implementasi. | Uji kompatibilitas, pemakaian sumber daya serta pemulihan sebelum rilis. |
| Kedalaman impor historis | Ambil semua paket yang ditemukan dalam cakupan yang dapat diakses. Laporkan cakupan yang belum selesai. | Ukur jumlah halaman dan waktu. Tentukan prioritas impor lama tanpa menunda paket baru. |
| Kualifikasi perusahaan | Mulai dengan ringkasan profil yang disetujui. Jadikan analisis berkas privat opsional. | Pilih fakta yang boleh dikirim ke API, masa simpan dan batas biaya. |
| Anggaran dan model AI | Gunakan [simulasi](../operasi/kapasitas-dan-biaya.md) untuk perencanaan. | Ukur token dan kualitas pada sampel, lalu tetapkan batas aktual. |
| Akun vendor | Pantau bagian publik dan tandai sumber yang memerlukan akses. | Tentukan portal prioritas setelah akun tersedia. Pelacakan registrasi lengkap masih usulan. |
| Fitur lanjutan | Penanda favorit, ekspor, tahapan penawaran, dan notifikasi | Tinjau kembali setelah alur pencarian digunakan. |

## Mencatat perubahan

Tambahkan ID, tanggal, status, konteks, keputusan, alasan dan dampak pengujian. Bila keputusan lama diganti, tautkan penggantinya dan pertahankan riwayat. Perbarui kebutuhan atau kontrak yang terdampak. Perbedaan preferensi antaralat pengembangan tidak mengubah keputusan produk dengan sendirinya.
