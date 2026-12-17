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

## Implementasi akses tahap 4

| Bagian | Perilaku |
| --- | --- |
| [Login internal](../../backend/app/modules/auth.py) | Satu kata sandi dengan hash scrypt dibuat melalui `make password`. Cookie berlaku 7 hari dengan `HttpOnly`, `SameSite=Strict` dan `Secure`. Basis data hanya menyimpan hash token. Mengganti kata sandi mengeluarkan semua browser. |
| Percobaan login | Maksimal 5 per alamat klien dalam 5 menit. Catatan ini ada di memori satu proses API. Di belakang Nginx, teruskan alamat klien yang benar. |
| Permintaan lintas situs | Perubahan data ditolak jika browser melaporkan asal lain, termasuk port lokal lain. |
| [Sesi portal](../../backend/app/modules/portal_access.py) | Pengguna login di portal resmi lalu menempelkan nilai header `Cookie`. Aplikasi tidak meminta kata sandi vendor. Nilai dienkripsi dengan `PORTAL_SESSION_KEY`, terikat pada satu sumber dan dihapus saat diputus, ditolak portal atau setelah 7 hari. |
| Pemakaian sesi | Halaman selalu dicoba tanpa akun dahulu. Cookie hanya dikirim untuk halaman terkunci, melalui HTTPS, ke host sumber yang sama. Sesi dibaca ulang sebelum setiap permintaan sehingga pemutusan berlaku pada permintaan berikutnya. |
| Login ulang atau OTP | Permintaan dengan sesi berhenti dan status sumber meminta tindakan pengguna. Aplikasi tidak mengisi formulir, OTP atau CAPTCHA. |
| Data dari sesi vendor | Paket ditandai `restricted`. Tanda tidak hilang ketika sesi berakhir karena nilai privat lama masih tersimpan. |

Simpan `PORTAL_SESSION_KEY` di luar basis data dan cadangannya. Jika kunci hilang atau diganti, hubungkan ulang akun.

## Pengelolaan akses dan insiden

Gunakan sesi dengan masa berlaku terbatas. Enkripsi rahasia yang perlu disimpan dan pisahkan kuncinya dari cadangan data. Sediakan tindakan putuskan akun yang menonaktifkan akses tersimpan dan pekerjaan terkait. Bersihkan parameter sesi dari tautan dan catatan galat.

Jika ada dugaan kebocoran, jeda integrasi terkait, cabut sesi atau kunci yang terdampak, periksa catatan akses yang sudah disaring, dan uji kembali sebelum mengaktifkan integrasi. Tentukan masa simpan dokumen privat, log, dan cadangan sebelum menggunakan data perusahaan asli.
