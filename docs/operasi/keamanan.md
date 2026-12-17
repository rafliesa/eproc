# Keamanan dan privasi

[Indeks](../README.md) · [Pengambilan tender](../sumber/pengambilan.md) · [Kontrak AI](../teknis/ai.md)

## Batas akses

Aplikasi hanya untuk satu pengguna internal. Batasi akses web dan tindakan administrasi dengan autentikasi. Pisahkan sesi aplikasi dari sesi masing-masing portal vendor. Pengambilan data mengikuti izin portal serta hak akun perusahaan. Hentikan tindakan saat diperlukan persetujuan, OTP, atau CAPTCHA dari pengguna.

## Perlakuan data

| Data | Tempat dan tujuan | Batas pengiriman |
| --- | --- | --- |
| Pengumuman publik | Data terstruktur dan tautan resmi | Kirim bagian yang diperlukan untuk tugas AI setelah disaring. |
| Detail di balik login | Penyimpanan internal sesuai izin akses | Proses lokal secara bawaan. Kirim hanya bagian yang secara eksplisit diizinkan untuk pemrosesan eksternal. |
| NIB, sertifikat, profil dan dokumen proyek | Simpan privat bila fitur diaktifkan. Utamakan ringkasan terverifikasi. | Pilih fakta yang diperlukan. Hapus identitas pribadi, tanda tangan, dan nomor yang tidak diperlukan. |
| Kata sandi, token, cookie, kunci API | Penyimpanan rahasia terpisah dengan akses terbatas | Jangan cantumkan dalam prompt, log, dokumentasi, data uji, alamat publik, atau repositori. |

## Pemeriksaan sebelum akses jaringan

- Terima URL web yang diizinkan. Tolak kredensial di alamat, skema berkas, tujuan lokal, jaringan privat, serta layanan metadata. Periksa kembali tujuan aktual tiap koneksi dan pengalihan, termasuk permintaan browser, lampiran, dan tautan dari AI.
- Batasi jangkauan penelusuran ke sumber yang sedang diperiksa dan tujuan terkait yang disetujui. Jangan meneruskan cookie atau header autentikasi ke host lain.
- Batasi ukuran unduhan, jumlah halaman dan waktu proses. Periksa jenis berkas, baca sebagai data, dan jangan mengeksekusi isi file, makro atau perintah dari portal.
- Perlakukan teks halaman dan dokumen sebagai data tidak tepercaya. Abaikan instruksi yang mencoba mengubah tugas, meminta data privat, atau memicu tindakan lain. Tampilkan konten sebagai teks aman.

## Pengelolaan akses dan insiden

Gunakan sesi dengan masa berlaku terbatas. Enkripsi rahasia yang perlu disimpan dan pisahkan kuncinya dari cadangan data. Sediakan tindakan putuskan akun yang menonaktifkan akses tersimpan dan pekerjaan terkait. Bersihkan parameter sesi dari tautan dan catatan galat.

Jika ada dugaan kebocoran, jeda integrasi terkait, cabut sesi atau kunci yang terdampak, periksa catatan akses yang sudah disaring, dan uji kembali sebelum mengaktifkan integrasi. Tentukan masa simpan dokumen privat, log, dan cadangan sebelum menggunakan data perusahaan asli.
