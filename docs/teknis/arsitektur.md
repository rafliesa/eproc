# Arsitektur aplikasi

[Indeks](../README.md) · [Model data](model-data.md) · [Kontrak AI](ai.md) · [Operasi](../operasi/kapasitas-dan-biaya.md)

## Bentuk awal

**Disepakati** — Satu monorepo memuat frontend React dan backend Python berbentuk *modular monolith*. FastAPI, penjadwal APScheduler, dan pekerja latar memakai PostgreSQL untuk data serta antrean. Pengguna dapat membuka daftar terakhir saat pengambilan data berjalan. Lihat [stack teknologi](stack.md) dan [lingkungan pengembangan dan produksi](../operasi/lingkungan.md).

```text
Pengguna ──> Aplikasi web ──> Baca data tersimpan
                  │
Penjadwal ──> Antrean pengambilan
                  │
              Pengambil ──> Normalisasi ──> Simpan paket dan riwayat
                                                    │
                                          Paket baru atau berubah
                                                    │
Adaptor AI <──> Penganalisis <──────────── Antrean analisis
                    │
              Simpan hasil
```

## Batas tanggung jawab

| Komponen | Masukan | Keluaran dan batas |
| --- | --- | --- |
| Aplikasi web | URL, permintaan pencarian, tindakan pengguna | Membaca hasil tersimpan dan membuat pekerjaan. Tidak menunggu penelusuran selesai selama permintaan web. |
| Penjadwal | Sumber aktif, waktu pemeriksaan berikutnya | Pekerjaan unik per sumber dan periode. |
| Pengambil | URL tervalidasi, aturan versi aktif, referensi sesi | Informasi daftar dan detail, bukti asal, serta bagian yang tidak dapat dibaca. |
| Normalisasi | Data portal dan hasil pemeriksaan sebelumnya | Identitas paket, nilai terstruktur, versi perubahan, dan pekerjaan analisis bila diperlukan. |
| Penganalisis | Data yang sudah disaring dan profil yang disetujui | Hasil terstruktur menurut [kontrak AI](ai.md). Tidak dapat mengubah tenggat resmi atau mengakses kredensial. |
| Penyimpanan | Perubahan yang tervalidasi | Transaksi, riwayat, dan antrean yang tahan terhadap proses berhenti. |

## Aturan integrasi

1. Proses domain memakai format internal. Pengambilan HTTP, browser, pembacaan dokumen, penyimpanan rahasia, dan AI dihubungkan melalui antarmuka terpisah.
2. Simpan perubahan paket dan permintaan analisis secara atomik atau gunakan mekanisme pemulihan pekerjaan yang tertinggal. Pemrosesan ulang harus menghasilkan satu versi untuk perubahan yang sama.
3. Jika AI tidak tersedia, pengambilan dengan aturan yang sudah dikenal, pencarian, dan detail tersimpan tetap berfungsi. Sumber baru yang memerlukan bantuan AI menunggu pemrosesan.
4. Kode aplikasi tidak bergantung pada editor, percakapan, alat agen, atau sesi terminal tertentu. Prosedur menjalankan dan menguji proyek nantinya harus tersedia lewat perintah biasa dari repositori.

## Validasi implementasi

Uji satu alur lengkap, konsumsi RAM, isolasi sesi, dan pemulihan layanan. Bila hasil pengukuran mengharuskan perubahan stack, catat alasan dan dampaknya di [keputusan](../pengembangan/keputusan.md).
