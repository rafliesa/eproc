# Panduan antarmuka

[Indeks](../README.md) · [Kebutuhan](kebutuhan.md) · [Aturan status](../teknis/model-data.md) · [Uji penerimaan](../pengembangan/pengujian.md)

**Arah yang disepakati** — Dashboard internal berbahasa Indonesia dengan tampilan ringkas, navigasi samping yang dapat diciutkan, pencarian global, tema terang dan gelap, serta halaman detail tersendiri. Linear, Vercel Dashboard, dan shadcn/ui menjadi referensi untuk tata letak dan kepadatan informasi.

## Alur utama

Pengguna menemukan peluang, memastikan pendaftaran masih terbuka, memeriksa bukti, lalu membuka portal resmi. Susunan halaman berikut merupakan rancangan awal.

| Halaman | Informasi dan tindakan utama |
| --- | --- |
| Ringkasan | Lihat peluang yang masih terbuka, tenggat terdekat, dan sumber yang perlu diperiksa. Pilih ringkasan untuk membuka daftar dengan filter yang sesuai. |
| Peluang | Dahulukan pekerjaan relevan dengan pendaftaran terbuka. Pisahkan paket yang tenggatnya belum jelas. |
| Semua tender | Cari judul, kode atau instansi. Saring menurut status pendaftaran, lokasi, nilai dan sumber. Sediakan tindakan “Hapus filter”. |
| Detail tender | Tampilkan judul, penyelenggara, batas pendaftaran dan “Buka portal resmi” di bagian atas. Lanjutkan dengan nilai, uraian, syarat, dokumen, alasan rekomendasi dan riwayat. |
| Sumber | Tambah URL, lihat cakupan akses, waktu sukses terakhir, serta alasan hasil parsial atau kegagalan. |
| Pengaturan | Atur tampilan, profil layanan dan konfigurasi AI. Tampilkan penggunaan biaya tanpa memperlihatkan kunci API. |

## Perilaku daftar dan detail

- Pencarian global tersedia dari setiap halaman dan membuka hasil di Semua tender. Tombol kembali dari detail memulihkan kata kunci, filter, urutan dan halaman daftar.
- Pada desktop, gunakan tabel yang mudah dipindai. Utamakan nama paket, instansi, status pendaftaran, tenggat, HPS dan relevansi. Sediakan akses langsung ke halaman detail dari judul.
- Pada ponsel, gunakan menu yang dapat ditutup dan susunan bertumpuk. Pastikan judul, tenggat, status dan tindakan utama terbaca tanpa menggulir horizontal.
- Jika detail membutuhkan login, tampilkan bagian publik dan langkah untuk menghubungkan akun. Bila tautan langsung memuat sesi sementara, gunakan alamat daftar yang aman dan tampilkan kode paket yang dapat disalin.

## Bahasa visual

Gunakan latar netral, tipografi yang jelas dan garis pemisah ringan. Batasi warna aksen pada tindakan utama dan indikator yang bermakna. Gunakan teks pada setiap status serta fokus yang terlihat untuk navigasi papan ketik. Pertahankan keterbacaan dan arti warna pada kedua tema.

| Kondisi | Label contoh | Petunjuk visual yang diusulkan |
| --- | --- | --- |
| Pendaftaran tersedia | Terbuka | Hijau |
| Pendaftaran berakhir | Tutup | Abu-abu |
| Bukti jadwal bertentangan | Perlu diperiksa | Kuning tua |
| Portal menyatakan pembatalan | Dibatalkan | Merah |
| Analisis masih menunggu | Belum dinilai | Netral, di kolom relevansi |

Tampilkan nilai seperti **Rp850.000.000** dan waktu seperti **24 Des 2026, 15.00 WIB** bila zona asal diketahui. Pertahankan tanggal tanpa jam jika hanya tanggal yang diterbitkan. Pisahkan tenggat pendaftaran dari tenggat penawaran, serta relevansi dari penilaian kualifikasi.

## Saat hasil belum lengkap

| Situasi | Respons antarmuka |
| --- | --- |
| Data sedang dimuat | Tampilkan indikator pemuatan. Saat menyegarkan, pertahankan hasil terakhir dan waktu verifikasinya. |
| Filter tidak menghasilkan kecocokan | Tampilkan “Tidak ada tender yang cocok” dan tindakan untuk menghapus filter. |
| Daftar kosong setelah pemeriksaan sukses | Jelaskan sumber dan waktu pemeriksaan terakhir. |
| Sumber gagal atau hanya terbaca sebagian | Tampilkan keterbatasan di dekat hasil. Sediakan tautan ke rincian sumber. |
| AI tidak tersedia | Tampilkan “Belum dinilai”. Pencarian, detail dan tautan resmi tetap dapat dipakai. |
