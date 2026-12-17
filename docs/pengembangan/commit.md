# Panduan commit atomik

[Indeks](../README.md) · [Keputusan](keputusan.md) · [Skenario uji](pengujian.md) · [Alur Agent Swarm](../agents/workflow.md)

**Satu commit memuat satu perubahan yang utuh.** Peninjau harus bisa menjelaskan tujuannya dalam satu kalimat, memeriksa hasilnya pada revisi itu, dan membatalkannya tanpa kehilangan perubahan lain yang tidak terkait.

## Menentukan batas commit

- Satukan perubahan perilaku dengan uji yang membuktikannya. Sertakan migrasi, kontrak API, dokumentasi atau lockfile yang diperlukan agar revisi tersebut konsisten.
- Pisahkan fitur, perbaikan bug, perapian format dan pembaruan dependensi yang bisa diterima atau dibatalkan secara terpisah. Satu tugas di papan bisa menghasilkan beberapa commit.
- Urutkan prasyarat lebih dahulu. Setiap commit harus berfungsi di atas commit sebelumnya tanpa mengandalkan berkas yang baru masuk belakangan.
- Jika dua perubahan menyentuh berkas yang sama, pilih bagian yang relevan dengan `git add -p -- <jalur>`. Jika pemisahan membuat revisi rusak, tinjau lagi batas perubahannya.

## Bahasa dan format pesan

Tulis seluruh pesan commit dalam **bahasa Inggris**, termasuk judul, cakupan, badan pesan dan catatan kaki. Gunakan format Conventional Commits `type(scope): description`. Cakupan boleh dihilangkan bila sudah jelas. Awali deskripsi dengan kata kerja seperti `add`, `fix` atau `preserve`. Tambahkan alasan dan cara verifikasi di badan pesan bila diperlukan.

| Contoh judul | Isi commit |
| --- | --- |
| `chore(dev): set up local PostgreSQL` | Konfigurasi Docker, contoh variabel dan petunjuk menjalankan basis data |
| `feat(sources): import URLs from the workbook` | Pembaca Excel, penyimpanan, migrasi yang diperlukan dan uji impor ulang U-01 |
| `fix(sources): preserve URL fragments during normalization` | Perbaikan normalisasi dan uji regresi U-02 jika ditemukan cacat |
| `feat(web): show import errors by row` | Tampilan galat dan uji interaksi setelah API mendukungnya |

Untuk dokumentasi awal, inventaris dan workbook pendukungnya dapat masuk bersama. Spesifikasi produk dan panduan koordinasi agen masing-masing punya tujuan sendiri. Tambahkan tautan indeks bersama dokumen tujuannya agar setiap revisi bisa dibaca.

## Sebelum dan sesudah setiap commit

1. Periksa `git status --short`, `git diff` dan `git diff --cached`. Kenali perubahan yang sudah ada. Jika indeks berisi pekerjaan orang lain, koordinasikan pemisahannya tanpa membuang pekerjaan tersebut.
2. Pilih jalur yang relevan dengan `git add -- <jalur>` atau pilih sebagian perubahan dengan `git add -p`. Hindari `git add .` dan `git commit -a` saat ada beberapa tujuan dalam salinan kerja.
3. Baca ulang `git diff --cached` dan jalankan `git diff --cached --check`. Pastikan hanya satu tujuan yang masuk, lengkap dengan berkas pendukungnya dan bebas rahasia.
4. Jalankan pemeriksaan yang relevan. Jika hasil bisa dipengaruhi perubahan lain yang belum dipilih, uji salinan terisolasi dari isi indeks. Untuk dokumentasi, periksa tautan dan contoh yang berubah.
5. Buat commit dengan `git commit -m "<type>(<scope>): <description>"`. Periksa `git show --stat HEAD` dan `git status --short`. Ulangi untuk tujuan berikutnya. Laporkan hash, tujuan dan hasil pemeriksaan per commit.

Saat mengintegrasikan pekerjaan paralel, pertahankan pemisahan tujuan. Hindari menyatukan seluruh tahap atau seluruh hasil agen dalam satu commit besar.
