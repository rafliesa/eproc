# Model data dan aturan status

[Indeks](../README.md) · [Pengambilan tender](../sumber/pengambilan.md) · [Skenario uji](../pengembangan/pengujian.md)

Nama berikut menjelaskan konsep internal. Tahap 1 memakai [model SQLAlchemy](../../backend/app/models.py) dan [migrasi sumber](../../backend/migrations/versions/0001_create_sources.py). Tabel `sources` memuat UUID, URL, nomor asal Excel yang boleh kosong, dan kunci unik SHA-256 dari URL yang dinormalisasi.

[Migrasi tahap 2](../../backend/migrations/versions/0002_create_tenders.py) menambahkan `tenders`, `tender_versions`, `tender_observations` dan `tender_checks`. Paket dan pemeriksaan memakai penanda `is_sample` untuk memisahkan data demo. Nilai ekstraksi dan bukti tiap versi disimpan dalam JSONB. Pengamatan menghubungkan paket dengan pemeriksaan sehingga pemeriksaan identik tetap tercatat tanpa melipatgandakan versi. Daftar di bawah juga memuat kebutuhan tahap lanjutan.

## Entitas minimum

| Entitas | Informasi penting |
| --- | --- |
| Sumber | ID internal, asal impor, URL masukan, URL daftar, versi aturan, akses, aktif atau dijeda, jadwal, waktu upaya dan sukses terakhir |
| Pemeriksaan | ID sumber, periode, awal dan akhir, hasil, jumlah halaman dan paket, posisi lanjut, alasan kegagalan tersaring |
| Paket | ID internal, ID sumber, kode resmi, judul, penyelenggara, kategori, lokasi, uraian, mata uang, pagu, HPS, metode dan persyaratan |
| Versi paket | ID paket, isi teramati, status asli, jadwal, tautan stabil, waktu pengamatan, sidik isi dan referensi bukti |
| Lampiran | ID versi, jenis dokumen, judul, tautan yang aman, status akses dan ekstraksi |
| Profil perusahaan | Versi ringkasan yang disetujui, bidang layanan, kualifikasi yang sudah dibuktikan, masa berlaku bila diketahui |
| Analisis | ID versi paket dan profil, jenis tugas, versi kontrak dan instruksi, status, alasan, bukti, model dan penggunaan tercatat |
| Pekerjaan | Jenis, kunci unik, waktu siap, batas penguncian, upaya, status, alasan penundaan |

## Identitas dan perubahan

- Gunakan pasangan ID sumber dan kode resmi bila kode stabil serta tidak dipakai ulang. Tambahkan periode atau putaran jika portal mengulang kode.
- Bila kode tidak tersedia, gunakan tautan detail stabil. Jika keduanya tidak ada, tandai kecocokan sementara dari penyelenggara, judul, dan periode. Jangan gabungkan entri meragukan hanya karena judul sama.
- Pengumuman ulang dapat menjadi putaran tersendiri. Pertahankan hubungan dengan paket sebelumnya jika ada bukti. Untuk duplikat lintas portal, simpan masing-masing asal dan kelompokkan hanya saat identitasnya jelas.
- Bandingkan isi substantif. Waktu pengambilan, parameter pelacakan, dan urutan tampilan tidak memicu versi baru. Perubahan HPS, tenggat, tahap, atau dokumen penting memicu versi baru.
- Informasi yang gagal dibaca tidak menghapus nilai lama. Tampilkan kapan nilai terakhir dikonfirmasi dan apakah pemeriksaan terbaru parsial.

## Nilai, tanggal, dan sumber bukti

Nilai kosong disimpan sebagai tidak diketahui. Simpan angka uang secara presisi beserta mata uang dan teks asal. Bedakan HPS dari pagu. Pertahankan tanggal mulai dan akhir pendaftaran, batas penawaran, serta waktu publikasi sebagai data terpisah.

Simpan waktu yang memiliki zona jelas sebagai waktu universal dan tampilkan dalam WIB dengan informasi zona asal. Jika portal hanya memberi tanggal, pertahankan ketelitian tanggal. Hindari menciptakan jam tutup. Catat sumber tiap nilai penting, misalnya halaman detail, dokumen jadwal, atau daftar.

## Tiga pertanyaan yang berdiri sendiri

| Pertanyaan | Nilai tampilan yang disarankan | Bukti utama |
| --- | --- | --- |
| Apakah pendaftaran tersedia? | Belum dibuka, terbuka, tutup, dibatalkan, perlu diperiksa | Jadwal dan pengumuman resmi terbaru |
| Apakah pekerjaannya sesuai? | Tinggi, sedang, rendah, belum dinilai | Ruang lingkup dan profil layanan |
| Apakah kualifikasi terpenuhi? | Terindikasi sesuai, ada syarat belum terpenuhi, perlu diperiksa, belum dinilai | Syarat tertulis dan bukti profil perusahaan |

Status proses dari portal tetap disimpan apa adanya. Tentukan ketersediaan pendaftaran dari jadwal serta pembatalan atau perubahan resmi terbaru. Jika tahap evaluasi masih berlangsung tetapi masa daftar berakhir, pendaftaran sudah tutup. Jika bukti konflik dan tidak dapat diurutkan, tandai “Perlu diperiksa”. Nilai AI tidak dapat membuka kembali pendaftaran.

**Contoh sintetis.** Kode A-17 muncul pada pukul 06.00 dan 12.00 dengan isi identik. Hasilnya satu paket dan satu versi dengan dua catatan pemeriksaan. Pukul 18.00 portal menerbitkan perpanjangan. Simpan versi kedua, hitung ulang status, dan pertahankan tenggat lama dalam riwayat.
