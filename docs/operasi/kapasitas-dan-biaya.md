# Kapasitas, biaya, dan pemulihan

[Indeks](../README.md) · [Kontrak AI](../teknis/ai.md) · [Keputusan terbuka](../pengembangan/keputusan.md)

## Anggaran sumber daya

VPS yang tersedia memiliki 2 inti CPU dan RAM 4 GB. Dengan 54 sumber aktif, interval enam jam menghasilkan 216 pemeriksaan sumber per hari atau 6.480 per 30 hari. Satu pemeriksaan dapat melibatkan banyak permintaan halaman. Jumlah panggilan AI bergantung pada perubahan data.

Mulai dengan satu pekerjaan browser pada satu waktu. Sebar jadwal antarsumber, batasi permintaan per host, dan dahulukan pengambilan ringan. Proses dokumen besar secara bergantian. Kelayakan VPS belum teruji.

Ukur durasi satu putaran, umur pekerjaan tertua, puncak RAM, CPU, ruang disk, jumlah proses browser, dan waktu respons aplikasi. Lakukan uji dengan halaman statis, portal dinamis, kegagalan, serta lampiran. Jika antrean melewati enam jam, tampilkan keterlambatan, identifikasi sumber terberat dan ukur ulang setelah perubahan.

## Simulasi biaya API

**Contoh perencanaan 17 Desember 2026.** Angka di bawah berasal dari simulasi awal menggunakan [tarif DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/) dan [JISDOR Bank Indonesia](https://www.bi.go.id/id/statistik/informasi-kurs/jisdor/default.aspx) 16 Desember 2026. Volume nyata belum diukur. Periksa ulang harga dan kurs sebelum mengalokasikan dana.

Asumsi per sejuta token sebesar USD 0,30 untuk masukan tanpa cache dan USD 1,20 untuk keluaran. Kurs simulasi Rp18.417 per USD. Biaya rupiah = jumlah panggilan × (token masuk × tarif masuk + token keluar × tarif keluar) × kurs ÷ 1.000.000.

| Kegiatan | Panggilan | Token masuk per panggilan | Token keluar per panggilan | Estimasi |
| --- | ---: | ---: | ---: | ---: |
| Pengenalan sumber awal, satu kali | 54 | 20.000 | 2.000 | Rp8.354 |
| Penilaian relevansi, 30 hari | 3.000 | 1.000 | 100 | Rp23.205 |
| Analisis kualifikasi opsional, 30 hari | 300 | 5.000 | 500 | Rp11.603 |

Total rutin simulasi dengan kualifikasi sekitar **Rp34.808 per 30 hari**. Angka ini mengasumsikan 100 paket baru per hari dan 10% dianalisis lebih dalam. Biaya impor historis, OCR, percobaan ulang, halaman panjang, pajak dan VPS belum dihitung. Anggaran Rp50.000 per bulan masih usulan.

## Pembatas biaya yang diusulkan

- Simpan tarif dan tanggal berlaku per penyedia. Catat penggunaan masuk, keluar, cache, dan layanan tambahan bila tersedia. Tandai biaya yang belum diketahui agar tidak terhitung sebagai nol.
- Sebelum memanggil API, sisihkan perkiraan batas biaya pekerjaan, termasuk panggilan lain yang sedang berjalan. Cocokkan kembali dengan penggunaan aktual setelah selesai.
- Jika sisa anggaran tidak cukup, tunda panggilan berbayar. Pemeriksaan dengan aturan yang sudah aktif, pencarian, dan penyimpanan tetap berjalan. Tampilkan antrean tertunda dan penggunaan di aplikasi.

## Pemulihan layanan

1. Saat proses berhenti, periksa pekerjaan yang kehilangan penguncian dan lanjutkan dari posisi tersimpan. Pastikan satu pekerjaan tidak dijalankan dua kali secara bersamaan.
2. Jika pola halaman berubah, hentikan penggunaan aturan rusak, pertahankan hasil terakhir dan uji aturan pengganti pada sampel sebelum diaktifkan.
3. Cadangkan data paket, versi, konfigurasi, dan posisi pekerjaan secara terenkripsi di lokasi terpisah. Uji pemulihan ke lingkungan terisolasi dengan akses jaringan eksternal dimatikan.
4. Cocokkan jumlah paket dan versi, periksa sampel tautan dan tenggat, lalu aktifkan kembali jadwal secara bertahap. Catat waktu pemulihan dan kehilangan data yang terukur.
