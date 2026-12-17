# Kontrak AI yang dapat dipindahkan

[Indeks](../README.md) · [Keamanan data](../operasi/keamanan.md) · [Biaya](../operasi/kapasitas-dan-biaya.md)

**Keputusan produk.** DeepSeek adalah pilihan awal untuk API aplikasi. Model, alamat layanan, tarif, batas, dan kredensial berada di konfigurasi penyedia. Tim bebas memakai alat dan model lain untuk mengembangkan aplikasi.

## Tugas yang dibedakan

| Tugas | Kapan dipakai | Masukan terbatas | Hasil yang diterima |
| --- | --- | --- | --- |
| `discover` | Pola portal belum dikenal atau aturan gagal | Sampel halaman yang aman dan kandidat tautan | Usulan lokasi daftar, kolom, pagination, dan detail yang harus diuji ulang secara lokal |
| `relevance` | Paket baru atau isi relevan berubah | Judul, uraian, kategori, dan layanan perusahaan | Tingkat kecocokan, alasan, rujukan bukti, dan hal yang belum jelas |
| `qualification` | Opsional untuk paket terpilih | Syarat dan fakta profil yang diizinkan | Penilaian per syarat, bukti pendukung dan kekurangan informasi |

Simpan instruksi inti, contoh, skema hasil, dan versinya dalam berkas teks di repositori saat implementasi. Pisahkan format pesan, autentikasi, pemilihan model, dan pemetaan penggunaan token ke adaptor masing-masing penyedia.

## Contoh kontrak internal versi 1

Contoh ini sintetis. Aplikasi membuat ID rujukan sebelum mengirim masukan dan memeriksa bahwa rujukan jawaban memang tersedia.

Permintaan penilaian relevansi

```json
{
  "schema_version": 1,
  "task": "relevance",
  "evidence": [
    {"id": "t1", "text": "Pembuatan dan pemasangan papan nama cabang"},
    {"id": "p1", "text": "Perusahaan menyediakan fabrikasi dan pemasangan signage"}
  ],
  "language": "id"
}
```

Hasil yang telah divalidasi

```json
{
  "schema_version": 1,
  "task": "relevance",
  "level": "high",
  "reason": "Pekerjaan mencakup pembuatan dan pemasangan papan nama sesuai layanan perusahaan.",
  "evidence_ids": ["t1", "p1"],
  "unknowns": ["Spesifikasi bahan belum tersedia"]
}
```

Nilai `level` yang diterima adalah `high`, `medium`, `low`, atau `unknown`. Rujukan harus mendukung alasan. Keluaran tidak valid, versi asing, atau rujukan yang tidak ada ditolak. Kegagalan pemrosesan berstatus tertunda atau gagal, terpisah dari hasil penilaian rendah.

Untuk `qualification`, setiap syarat memuat referensi syarat, referensi profil yang tersedia, alasan, dan status `supported`, `unmet`, atau `unknown`. Bukti yang hilang menghasilkan `unknown`. Untuk `discover`, tolak kode, perintah, tujuan di luar cakupan, dan aturan yang belum lulus [validasi sumber](../sumber/pengambilan.md).

## Eksekusi dan kegagalan

1. Bentuk kunci hasil dari jenis tugas, sidik masukan tersaring, versi profil yang relevan, skema, dan instruksi. Simpan identitas model serta adaptor untuk audit. Pergantian penyedia tidak memicu analisis massal tanpa permintaan.
2. Gunakan hasil terdahulu bila kunci cocok. Jika perlu panggilan, cek izin, batas anggaran, waktu tunggu, dan kemampuan penyedia. Pertahankan validasi lokal sekalipun penyedia mendukung keluaran terstruktur.
3. Catat penggunaan dan biaya setiap percobaan. Bedakan gangguan sementara, kuota habis, autentikasi gagal, hasil tidak valid, dan penyedia dinonaktifkan. Batasi percobaan ulang.
4. Bila layanan tidak tersedia, tetap simpan tender. Tandai analisis belum tersedia dan lanjutkan dari antrean saat pulih. Jangan otomatis mengirim data ke penyedia lain.

## Uji pergantian penyedia

Gunakan satu adaptor simulasi tanpa jaringan sebagai acuan. Jalankan kumpulan contoh yang sama dengan adaptor kedua memakai respons tiruan format penyedia. Pastikan data domain, penanganan kesalahan, dan tampilan tidak perlu diubah. Uji keluaran valid, format rusak, bukti palsu, waktu habis, dan kuota habis. Penilaian kualitas model nyata dilakukan terpisah dengan sampel yang diizinkan dan batas biaya.
