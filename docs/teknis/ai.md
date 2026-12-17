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

## Implementasi tahap 5

| Bagian | Perilaku |
| --- | --- |
| [Kontrak](../../backend/app/ai/contract.py) dan [instruksi](../../backend/app/ai/prompts) | Skema, versi instruksi dan [profil layanan](../../backend/app/ai/profile.json) tersimpan di repositori. Hasil ditolak jika bentuknya salah, rujukannya tidak ada atau memuat tautan. |
| [Adaptor](../../backend/app/ai/providers.py) | `simulation` mencocokkan kata secara lokal untuk menguji alur. Nilainya bukan penilaian mutu. `deepseek` memakai `deepseek-flash` dengan mode berpikir dimatikan. Kosongkan `AI_PROVIDER` untuk menonaktifkan. |
| [Antrean](../../backend/app/modules/analysis.py) | Pekerja menilai paket di utas terpisah dari pengambilan portal. Perubahan HPS atau jadwal tidak menilai ulang. Hasil yang sama dipakai kembali. Kegagalan sementara diulang dengan jeda 1 menit sampai 6 jam. Dua hasil tidak valid mengakhiri percobaan sampai pengguna meminta ulang. |
| Anggaran | Panggilan berbayar memerlukan kunci, tarif, kurs dan `AI_MONTHLY_BUDGET_IDR` lebih dari nol. Biaya tertinggi disisihkan sebelum memanggil, lalu diganti dengan pemakaian yang dilaporkan. Jika balasan hilang, perkiraan tetap dihitung. Periode mengikuti bulan kalender WIB. Biaya dihitung dari tarif konfigurasi dan perlu dicocokkan dengan tagihan penyedia. |
| [Penyaringan](../../backend/app/ai/redact.py) | Email, telepon, nomor identitas, tautan, token dan kata sandi diganti sebelum dikirim. Paket dengan data dari akun vendor hanya dinilai oleh adaptor lokal. Penyaringan berbasis pola bisa melewatkan bentuk yang belum dikenal. |
| [Usulan aturan](../../backend/app/scraping/rules.py) | Sampel halaman publik dikirim tanpa skrip, formulir dan alamat asli. Usulan berupa selector CSS atau ID tautan. Paling banyak tiga usulan per sumber dalam tujuh hari. |
| [Pengaktifan](../../backend/app/modules/source_rules.py) | Usulan dicoba oleh pengambil dengan batas akses yang sama dan harus membaca minimal satu detail. Aturan lama bertahan jika usulan gagal. |

Adaptor DeepSeek diuji dengan respons tiruan. Belum ada panggilan berbayar dan kualitas penilaian model nyata belum diukur. Mengubah profil atau versi instruksi tidak menilai ulang paket lama secara massal.

## Uji pergantian penyedia

Gunakan satu adaptor simulasi tanpa jaringan sebagai acuan. Jalankan kumpulan contoh yang sama dengan adaptor kedua memakai respons tiruan format penyedia. Pastikan data domain, penanganan kesalahan, dan tampilan tidak perlu diubah. Uji keluaran valid, format rusak, bukti palsu, waktu habis, dan kuota habis. Penilaian kualitas model nyata dilakukan terpisah dengan sampel yang diizinkan dan batas biaya.
