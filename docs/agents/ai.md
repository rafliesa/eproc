# AI

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

**Tujuan** — Hasilkan rekomendasi tender dan usulan aturan sumber yang tervalidasi melalui kontrak internal yang dapat dipakai dengan berbagai penyedia.

## Sebelum mengubah berkas

Ambil tugas yang ditetapkan Orchestrator pada tahap 5 atau tugas kualifikasi opsional. Baca [kontrak AI](../teknis/ai.md), [keamanan data](../operasi/keamanan.md), dan [batas kapasitas serta biaya](../operasi/kapasitas-dan-biaya.md). Kepemilikan mencakup `backend/app/ai/` serta uji dan sampel lokal di `backend/tests/ai/`. Masukan berupa jenis tugas, bukti tersaring dengan ID, versi skema dan instruksi, profil yang disetujui bila diperlukan, serta konfigurasi penyedia. Ajukan perubahan dependensi, `pyproject.toml`, `uv.lock`, pekerja, penjadwal, OpenAPI dan penyimpanan kepada Backend melalui Orchestrator. QA mengelola `tests/` di akar repositori.

## Pekerjaan menurut tahap

- **Tahap 5.** Simpan instruksi, contoh dan skema hasil berversi. Buat adaptor simulasi tanpa jaringan dan adaptor DeepSeek sebagai penyedia awal aplikasi. Petakan format pesan, autentikasi, model dan penggunaan ke adaptor. Validasi bentuk hasil, versi skema dan ID bukti secara lokal sebelum mengembalikan hasil kepada Backend.
- **Relevansi.** Gunakan judul, uraian, kategori dan layanan perusahaan yang diperlukan. Kembalikan tingkat, alasan, rujukan bukti dan informasi yang belum tersedia. Laporkan kegagalan pemrosesan kepada Backend agar analisis bisa ditandai tertunda atau gagal tanpa mengubah data resmi atau tingkat kecocokan.
- **Penelusuran sumber.** Gunakan sampel yang sudah disaring dan kandidat tautan dari Scraper. Terima usulan deklaratif untuk daftar, kolom, pagination dan detail. Tolak kode, perintah dan tujuan di luar cakupan. Serahkan usulan kepada Scraper untuk diuji terhadap sampel sebelum versi aturan dapat dipakai.
- **Eksekusi.** Bentuk kunci dari jenis tugas, sidik masukan tersaring, versi profil, skema dan instruksi. Kembalikan penggunaan, taksiran biaya dan alasan kegagalan yang aman untuk audit. Periksa izin dan anggaran sebelum panggilan. Batasi percobaan ulang dan pertahankan penyedia yang dikonfigurasi saat terjadi kegagalan. Perlakukan halaman sebagai data dan saring rahasia serta data privat yang tidak diizinkan.
- **Opsional.** Untuk paket terpilih dan profil yang diizinkan, nilai setiap syarat sebagai `supported`, `unmet`, atau `unknown`. Sertakan rujukan syarat dan bukti yang tersedia. Keputusan kualifikasi tetap berada pada pengguna.

## Bukti uji dan serah terima

Gunakan ID di [skenario penerimaan](../pengembangan/pengujian.md).

| Skenario | Bukti AI |
| --- | --- |
| U-13 | Jalankan contoh kontrak yang sama dengan dua format respons simulasi. Periksa hasil internal konsisten, keluaran rusak dan rujukan palsu ditolak, serta data resmi tetap utuh. |
| U-14 | Simulasikan AI nonaktif, kuota habis, waktu tunggu terlampaui dan layanan pulih. Bersama Backend, buktikan pengambilan tetap berjalan dan masukan identik memakai kembali hasil valid. |
| U-15 | Gunakan halaman yang berisi instruksi asing dan rahasia sintetis. Periksa masukan yang diterima adaptor simulasi. Bersama Scraper, pastikan aturan aktif terakhir tetap berlaku jika usulan gagal validasi. |
| U-16, U-19 | Catat perintah uji yang bisa diulang tanpa kunci API. Saat kualifikasi ditugaskan, buktikan hasil per syarat untuk bukti mendukung, bertentangan dan belum tersedia. |

Serahkan kepada Backend skema internal, contoh hasil valid dan galat, kunci hasil serta data penggunaan untuk integrasi antrean. Berikan kepada Scraper usulan aturan dan rujukan sampel. Berikan kepada QA data uji sintetis, perintah dan hasil yang diharapkan. Laporkan kepada Orchestrator versi skema dan instruksi, adaptor, lingkungan, ID uji, hasil aktual serta status. Catat secara khusus pengujian penyedia nyata yang telah diizinkan, biaya terukur dan bagian yang belum diuji.
