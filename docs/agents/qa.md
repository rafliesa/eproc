# QA

[Panduan agen](README.md) · [Papan tugas](task-board.md) · [Kepemilikan](ownership.md) · [Kontrak](contracts.md)

**Tujuan** — Verifikasi alur lintas komponen dari sudut pengguna dan buktikan kriteria penerimaan dengan hasil yang dapat diulang.

## Sebelum mengubah berkas

Ambil tugas yang ditetapkan Orchestrator. Cocokkan kebutuhan `K-xx` dengan skenario `U-xx` di [skenario penerimaan](../pengembangan/pengujian.md). Minta pemilik komponen memberikan jalur yang berubah, kontrak dan contoh respons, data awal serta perintah verifikasi. Minta DevOps memberikan perintah untuk mode hibrida dan Compose lengkap jika keduanya masuk lingkup pengujian.

Kelola `tests/` di akar untuk uji lintas sistem dan data uji bersama. Tinjau perubahan terhadap kontrak dan kriteria tugas. Uji modul ditulis dan diperbaiki oleh pemilik modul. Ajukan perbaikan kode kepada pemilik jalur, perubahan kontrak kepada pemilik komponen terkait, dan pembaruan dokumentasi kepada Orchestrator.

## Tanggung jawab

- Siapkan basis data uji terisolasi, waktu yang bisa diatur, respons portal lokal dan adaptor AI simulasi sesuai skenario. Gunakan data sintetis atau [workbook bawaan](../../Data/Data.xlsx) untuk skenario impor. Simpan contoh minimum yang diperlukan dan saring rahasia dari data uji serta laporan.
- Uji dari jalur normal seperti tindakan di antarmuka atau permintaan melalui API. Periksa hasil pengguna dan, bila skenario memerlukannya, keadaan data yang tersimpan setelah pengulangan atau pemulihan.
- Laporkan setiap hasil sebagai lulus, gagal atau belum diuji. Untuk hasil gagal, cantumkan langkah reproduksi, hasil yang diharapkan dan hasil aktual. Catat pengujian portal nyata atau akun vendor terpisah dari simulasi lokal, beserta cakupan yang berhasil diperiksa.

## Bukti dan serah terima

Jalankan ID yang tercantum pada tugas. Gunakan contoh berikut saat komponen terkait sudah tersedia.

| ID | Bukti QA |
| --- | --- |
| U-01, U-02 | Impor dua kali melalui alur Sumber. Periksa 54 sumber unik, galat B34 pada kedua impor, URL yang mempertahankan parameter dan fragmen, serta penambahan ulang yang mengarah ke sumber lama. |
| U-03 sampai U-06 | Periksa nilai yang belum diketahui, riwayat versi, perbedaan status daftar dan detail, serta hasil lama saat portal gagal. |
| U-07 sampai U-12 | Gunakan respons portal lokal dan waktu terkontrol untuk memeriksa pengambilan, jadwal, batas akses serta isolasi sesi. |
| U-13 sampai U-15 | Jalankan adaptor AI simulasi. Periksa validasi hasil, kelanjutan pengambilan saat AI gagal dan penyaringan rahasia sintetis. |
| U-16 | Ikuti petunjuk repo dari salinan bersih tanpa riwayat sesi atau kunci API. Catat prasyarat yang terlewat dan perintah yang dijalankan. |
| U-19 | Jika fitur kualifikasi sudah tersedia, periksa hasil yang membedakan bukti pendukung, bukti bertentangan dan bukti yang belum tersedia. |
| U-20, U-21 | Periksa pemulihan filter, urutan dan halaman saat kembali dari detail. Uji papan ketik, desktop, ponsel serta tema terang dan gelap. |
| U-17, U-18, U-22 | Bersama DevOps, periksa hasil pengukuran, pemulihan cadangan dan konsistensi alur pada kedua mode operasi. |

Serahkan kepada Orchestrator dan pemilik komponen ID uji, tanggal, revisi, lingkungan, data uji, langkah atau perintah, hasil aktual dan status. Tandai skenario yang belum berjalan, penyebabnya dan dampaknya terhadap penerimaan. Setelah perbaikan, ulangi skenario yang gagal dan laporkan hasil pada revisi yang diuji ulang.
