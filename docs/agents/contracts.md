# Kontrak antarperan

[Panduan agen](README.md) · [Kepemilikan](ownership.md) · [Papan tugas](task-board.md) · [Arsitektur](../teknis/arsitektur.md)

**Tahap 1 sampai 5 tersedia secara lokal.** [OpenAPI](../../backend/openapi.json) memuat operasi sumber, tender, sesi serta akses vendor dan contoh respons. [Pengujian API](../../backend/tests/test_sources.py) membandingkan skema yang dihasilkan FastAPI dengan berkas tersebut. Kontrak untuk tahap selanjutnya masih berupa rancangan.

## Tahap 1 · Sumber

| Operasi | Masukan | Hasil |
| --- | --- | --- |
| `POST /api/sources/import` | Tanpa badan permintaan. Aplikasi membaca [workbook bawaan](../../Data/Data.xlsx). | HTTP 200 dengan jumlah sumber baru, sumber yang sudah ada, dan daftar kesalahan baris. |
| `GET /api/sources` | Tanpa parameter untuk daftar awal | HTTP 200 dengan `items` yang memuat semua sumber tersimpan. |
| `POST /api/sources` | Objek JSON dengan satu kolom `url` | HTTP 201 untuk entri baru atau 200 untuk entri lama. Keduanya mengembalikan satu objek sumber dengan ID stabil. |

Contoh daftar berisi satu sumber sintetis. `id` berupa string yang tidak perlu ditafsirkan klien. `source_number` bernilai `null` untuk sumber manual tanpa nomor Excel.

```json
{
  "items": [
    {"id": "s1", "source_number": 19, "url": "https://example.org/pengadaan?tahun=2026#/daftar"}
  ]
}
```

Daftar kosong menghasilkan `{"items":[]}`. Contoh penambahan yang mengembalikan sumber yang sama dengan HTTP 200 adalah `{"url":"https://example.org/pengadaan?tahun=2026#/daftar"}`. Kirim URL lengkap di badan JSON agar fragmen sampai ke API. Terapkan [aturan normalisasi](../sumber/pengambilan.md) yang sama pada kedua jalur. Sejak tahap 3 setiap item GET juga memiliki objek `coverage`. Contoh di atas menunjukkan kolom dasar yang juga dikembalikan oleh POST.

Contoh impor pertama ke basis data kosong dengan sumber valid dan satu kesalahan baris.

```json
{
  "created": 54,
  "existing": 0,
  "errors": [{"cell": "B34", "source_number": 33, "code": "invalid_url"}]
}
```

Jika pengguna menyimpan URL manual lebih dahulu, impor mengisi nomor Excel yang belum ada dan mempertahankan ID serta URL asli. Pada impor kedua, `created` menjadi 0, `existing` menjadi 54, dan kesalahan B34 tetap dilaporkan. Jika seluruh baris valid, `errors` berupa daftar kosong. Jika transaksi gagal, batalkan perubahan dan laporkan kegagalan layanan. Jangan menghitung baris yang belum tersimpan sebagai berhasil.

Contoh galat ketika penyimpanan tidak tersedia, HTTP 503.

```json
{"error": {"code": "storage_unavailable", "message": "Penyimpanan sementara tidak tersedia."}}
```

URL manual yang tidak valid menghasilkan HTTP 422 dengan bentuk galat yang sama dan kode `invalid_url`. Tampilkan masalah input di formulir. Saat layanan gagal, pertahankan data terakhir jika tersedia. Jangan menampilkan jalur lokal, isi rahasia, atau detail internal galat.

## Tahap 2 · Pencarian dan detail

- `GET /api/tenders` menerima `q` untuk judul, kode atau instansi, serta `status`, `source_id`, `organizer`, `location`, `min_hps`, `max_hps`, `sort`, `page` dan `page_size`. Urutan yang didukung adalah `deadline`, `newest`, `hps_desc` dan `title`. Hasil memuat `items`, `total`, nomor dan ukuran halaman, serta `sources` dengan hasil pemeriksaan terakhir. Ukuran bawaan 10, maksimum 100.
- `GET /api/tenders/{id}` mengembalikan paket terbaru, jumlah pengamatan paket dan versi dari terbaru ke terlama. ID yang tidak ditemukan menghasilkan HTTP 404. Parameter tidak valid menghasilkan 422.
- [Pembaca tabel](../../backend/app/scraping/table.py) mengembalikan [CheckResult](../../backend/app/modules/tender_types.py). [Penyimpanan](../../backend/app/modules/tenders.py) mencatat hasil per sumber dan waktu berzona. `checked_at` menunjukkan upaya terakhir pada sumber, sedangkan `observed_at` menunjukkan pengamatan terakhir atas paket. Status daftar dan detail tetap terpisah. Tanggal yang tidak menyertakan jam disajikan sebagai tanggal saja.

## Tahap 3 · Cakupan

Di `GET /api/sources`, `coverage.status` menunjukkan `queued`, `running`, `complete`, `partial`, `failed`, `access_required` atau `unscheduled`. Periksa `checked_at`, `last_success_at`, `next_check_at`, `pages`, `package_count`, `reason`, `list_url` dan `resume_url`. Status antrean dan proses tetap membawa data pemeriksaan sebelumnya. Sumber khusus demo belum memiliki jadwal sampai didaftarkan kembali. Paket dapat memuat `links` dengan jenis `schedule`, `kak` atau `attachment`, judul, URL dan teks yang berhasil dibaca.

## Tahap 4 · Akses

- `POST /api/session` menerima `password` dan memasang cookie. `GET` memeriksa sesi dan `DELETE` mengakhirinya. Semua rute lain menghasilkan HTTP 401 dengan kode `auth_required` tanpa sesi.
- `PUT /api/sources/{id}/access` menerima `cookie` dan mengembalikan `status`, `connected_at` serta `expires_at`. Isi cookie tidak pernah dikembalikan. `DELETE` menghapus sesi dan boleh diulang. Menghubungkan akun memajukan pemeriksaan sumber.
- Setiap sumber memiliki `access` bernilai `null` atau objek dengan status `connected`, `expired` atau `verification_required`. `coverage.locked_count` adalah jumlah paket dengan detail terkunci pada pemeriksaan terakhir. Paket memiliki `restricted` bila nilainya pernah dibaca dengan akun.

## Tahap 5 · Analisis

- Paket memiliki `analysis` bernilai `null` atau objek dengan `status` (`pending`, `done`, `failed`), `local_only`, `level`, `reason`, `evidence`, `unknowns`, `assessed_at` dan `simulated`. Kegagalan terpisah dari nilai `low`. Urutan `sort=relevance` mendahulukan `high`, `medium`, belum dinilai, lalu `low`.
- `POST /api/tenders/{id}/analysis` mengantrekan penilaian ulang dan menghasilkan HTTP 202.
- `GET /api/ai` mengembalikan penyedia, sebab penundaan, anggaran, biaya bulan ini, jumlah antrean dan profil layanan tanpa kunci API.

## Kontrak tahap lanjutan

| Pengirim → penerima | Data dan aturan yang harus disepakati sebelum integrasi | Bukti minimum |
| --- | --- | --- |
| Scraper → Backend | ID sumber, URL daftar, kode atau tautan stabil, nilai teramati, waktu dan bukti asal, cakupan, diagnosis aman, posisi lanjut. Gunakan [empat hasil pemeriksaan](../sumber/pengambilan.md). | Contoh lengkap, kosong terkonfirmasi, parsial, terkunci dan gagal. Nilai lama bertahan bila pembacaan gagal. |
| Backend → Frontend | ID paket, status asli, status pendaftaran, tenggat beserta ketelitian, tautan resmi, asal informasi dan [nilai yang belum diketahui](../teknis/model-data.md). | Status bertentangan, HPS kosong dan detail terkunci. Filter tetap tersedia saat kembali dari detail. |
| Backend → Scraper | ID sumber, batas penelusuran, versi aturan, posisi lanjut dan referensi sesi bila diizinkan. | Pengalihan di luar izin berhenti. Sesi antarportal terisolasi. |
| Backend, Scraper ↔ AI | [Kontrak AI](../teknis/ai.md) berversi dengan bukti tersaring. Usulan aturan diuji Scraper sebelum diaktifkan Backend. | Respons tiruan dua format, bukti palsu, batas biaya tercapai dan aturan gagal. |
| Frontend, Backend → DevOps → QA | Versi runtime, lockfile, perintah, variabel tanpa rahasia, migrasi, port dan kondisi siap layanan sesuai [lingkungan](../operasi/lingkungan.md). | Petunjuk yang bisa diulang dari salinan bersih dan hasil kedua mode saat tahap 6. |

## Perubahan kontrak

Pemohon menuliskan tugas, bentuk lama dan baru, alasan, dampak pada konsumen, dan contoh uji. Koordinator mencatat keputusan serta urutan pembaruan. Untuk API, Backend memperbarui skema, contoh serta tes, lalu Frontend menyesuaikan klien dan QA memeriksa respons aktual. Jika perubahan memutus kompatibilitas, tahan integrasi konsumen yang terdampak sampai kedua sisi cocok. Perbarui dokumen acuan pada perubahan yang sama.
