# Kebutuhan produk

[Indeks](../README.md) · [Keputusan](../pengembangan/keputusan.md) · [Skenario penerimaan](../pengembangan/pengujian.md)

## Tujuan

Satu pengguna internal PT Kharisma Cipta Kreasi memeriksa peluang pengadaan dari pemerintah, BUMN, BUMD, swasta, kampus, dan organisasi internasional. Pertanyaan utama saat membuka aplikasi adalah **paket apa yang sesuai dengan kemampuan perusahaan dan masih bisa didaftarkan hari ini?**

## Kebutuhan yang disepakati

| ID | Kebutuhan | Hasil yang diharapkan |
| --- | --- | --- |
| K-01 | Impor daftar awal | Baca [Excel](../../Data/Data.xlsx), simpan sumber valid, laporkan entri bermasalah dan hindari duplikasi saat impor ulang. |
| K-02 | Tambah sumber dengan URL | Pengguna memasukkan URL saja untuk memulai. Sistem mencari daftar, halaman lanjutan, dan detail. Jika belum berhasil, tampilkan sebab serta langkah yang diperlukan. |
| K-03 | Akses portal vendor | Dukung data publik dan data yang diizinkan melalui akun perusahaan. Pengguna belum memiliki akun vendor saat perencanaan. |
| K-04 | Pemeriksaan berkala | Periksa tiap sumber aktif setiap enam jam. Kegagalan satu portal tidak menghentikan portal lain. |
| K-05 | Simpan semua tender yang ditemukan | Pertahankan paket lintas kategori, termasuk yang kurang relevan. Catat perubahan dan pertahankan asal informasi. |
| K-06 | Daftar dan detail | Tampilkan informasi yang tersedia beserta tautan resmi. Tandai informasi yang belum terbaca atau memerlukan login. |
| K-07 | Relevansi | Urutkan rekomendasi berdasarkan bidang usaha. Pengguna tetap bisa melihat semua paket, termasuk yang belum dianalisis. |
| K-08 | Batas operasional | Satu pengguna internal, VPS 2 inti CPU dan RAM 4 GB, AI melalui API. Notifikasi eksternal ditunda. |
| K-09 | Portabilitas | Penyedia AI aplikasi dapat diganti. Pekerjaan pengembangan dapat dilanjutkan dari berkas repositori dengan alat apa pun. |
| K-10 | Antarmuka | Dashboard responsif berbahasa Indonesia dengan bilah samping yang dapat diciutkan, tema terang dan gelap, pencarian global, status konsisten dan halaman detail tersendiri. |

## Alur pengguna yang diusulkan

Lihat [panduan antarmuka](antarmuka.md) untuk perilaku navigasi, daftar, detail, dan informasi yang belum lengkap.

1. **Sumber** menampilkan URL, kebutuhan akses, pemeriksaan terakhir, keberhasilan terakhir, dan jumlah paket baru atau berubah. Tambah URL memulai pemeriksaan awal. Tampilkan hasil contoh sebelum menyatakan sumber siap.
2. **Semua tender** memuat pencarian judul dan kode, serta filter penyelenggara, lokasi, rentang nilai, dan status pendaftaran. Bedakan hasil kosong dari sumber yang gagal diperiksa.
3. **Peluang** mengutamakan paket relevan yang pendaftarannya masih terbuka. Sediakan bagian terpisah untuk paket dengan tanggal atau persyaratan yang belum jelas.
4. **Detail** menampilkan judul, kode, sumber, instansi, lokasi, uraian, pagu, HPS, persyaratan, jadwal, lampiran, status asli, waktu verifikasi, dan tautan resmi jika tersedia. Jangan mengisi data yang hilang dengan tebakan.
5. **Tindak lanjut** dilakukan di portal resmi. Bila tautan langsung terikat sesi, berikan tautan stabil ke daftar dan kode paket untuk dicari setelah login.

## Profil awal untuk rekomendasi

Kelompok di bawah disusun dari [layanan perusahaan](https://www.kharismacipta.com/). Ini bahan awal untuk penilaian relevansi. Bukti kualifikasi formal perlu diperiksa terpisah.

| Kelompok | Contoh pekerjaan yang dicari |
| --- | --- |
| Media luar ruang | Billboard, baliho, konstruksi reklame, pemasangan struktur baja |
| Identitas visual | Neon box, papan nama cabang, huruf timbul, logo, shop sign, signage |
| Cetak dan perizinan | Spanduk, cetak MMT, pengurusan izin dan pajak reklame |
| Pekerjaan tanah | Galian, urugan, pematangan lahan, cut and fill |
| Pekerjaan jalan | Perbaikan jalan, pengaspalan, hotmix |

**Contoh keputusan.** Paket jasa konsultansi untuk studi bisnis periklanan bisa memiliki kecocokan rendah meski judulnya menyebut iklan. Pemasangan papan nama cabang bisa sangat relevan, tetapi jika syarat sertifikasi belum diketahui, tampilkan “Perlu diperiksa”. Jika pendaftaran sudah lewat, keluarkan dari daftar yang bisa didaftarkan dan pertahankan di arsip.

## Batas tahap awal

- Analisis kualifikasi berbasis dokumen perusahaan bersifat opsional dan bergantung pada anggaran serta pilihan data yang boleh diproses. Gunakan ringkasan profil yang disetujui terlebih dahulu.
- Pengelolaan tahapan penawaran, pelacakan registrasi vendor terperinci, ekspor, dan notifikasi belum menjadi target rilis awal.
- Pembuatan akun vendor, pengiriman penawaran, dan keputusan kelayakan akhir tetap dilakukan pengguna.
- Dukungan lintas jenis portal adalah target cakupan. Setiap sumber perlu dibuktikan dapat diakses dan dibaca sebelum dihitung aktif.
