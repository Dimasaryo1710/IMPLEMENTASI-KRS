# AI Log — Penyempurnaan Modul KRS

Tanggal pengerjaan: 27 November 2026.
Sumber: PDF tugas Minggu 5–6 dan ZIP IMPLEMENTASI-KRS-main yang diberikan pengguna.

Log ini merangkum pekerjaan berbantuan AI pada sesi perbaikan ini. Ini bukan klaim
bahwa mahasiswa menulis kode atau mengerjakan optimasi secara mandiri, dan bukan
transkrip sesi pengembangan sebelum ZIP diunggah.

## 1. Permintaan aktual

Pengguna meminta pemeriksaan dengan pesan “sudah sesuai blm tugas gua?”, kemudian
meminta kelengkapan melalui pesan “lemgkapi yang masih nelum sesuai”.

## 2. Temuan pemeriksaan awal

- Empat tabel utama dan service dasar sudah ada.
- Kode uji mengimpor fungsi global/exception yang tidak disediakan implementasi.
- Fixture merujuk schema.sql yang tidak tersedia.
- krs.py memerlukan folder static yang tidak disertakan.
- app.py mengalami error SQLite lintas thread saat endpoint dipanggil.
- Nilai tidak menyimpan semester, sehingga syarat semester sebelumnya tidak dapat dibuktikan.
- KRS approved masih bisa diubah dan disubmit ulang.
- Chain of Responsibility, revision, Hypothesis 1.000 contoh, AI Log dan OPAR belum tersedia.

## 3. Arahan implementasi yang diterapkan

Ringkasan berikut adalah spesifikasi kerja AI dari PDF, bukan kutipan prompt
mahasiswa yang tidak pernah diberikan:

1. Bangun abstract Validator dan ValidationResult dengan urutan SKS, prasyarat,
   bentrok, dan duplikat; hentikan chain saat gagal.
2. Gunakan enum status dan satu fungsi transition untuk menolak lompatan state.
3. Cari prasyarat belum lulus dengan NOT EXISTS dan filter semester terdahulu.
4. Tambahkan indeks untuk lookup prasyarat dan nilai; periksa rencana eksekusi.
5. Buat property-based test Hypothesis dengan 1.000 contoh daftar SKS 1–4.
6. Pastikan perubahan database atomik, termasuk status dan histori.

## 4. Perubahan yang dihasilkan

AI menghasilkan service dan API yang konsisten, schema terpisah dengan constraints,
validator, state machine, endpoint revisi, seed demo, launcher, dokumentasi, dan tes.
Data/kode awal dipertahankan di legacy/ untuk referensi; tidak dipakai otomatis
karena format lama tidak memiliki informasi semester nilai dan dosen PA.

## 5. Verifikasi yang benar-benar dilakukan

- pytest dijalankan pada kode baru; hasil akhir disimpan di HASIL_PENGUJIAN.txt.
- Tes API menggunakan TestClient memeriksa HTTP, SQLite worker threads, dan lifecycle.
- Hypothesis menguji 1.000 contoh yang lolos prasyarat generator, bukan sekadar loop tetap.
- Simulasi kegagalan penulisan histori membuktikan status ikut rollback.
- Dua connection menambah mata kuliah bersamaan; hanya satu diizinkan ketika
  total awal 20 SKS dan masing-masing tambahan bernilai 4 SKS.
- EXPLAIN QUERY PLAN menunjukkan penggunaan indeks prasyarat, nilai, dan kode MK.
- Server launcher diuji terpisah melalui request HTTP lokal (lihat SMOKE_TEST.txt).

## 6. Review manusia yang masih relevan

Mahasiswa perlu mempelajari alur demo, chain validator, transaksi, dan hasil tes
untuk menjelaskan program saat presentasi. Isi identitas kelas/NIM di dokumen
pengumpulan sesuai data sebenarnya. Tidak ada klaim pengujian manusia tambahan
atau persetujuan dosen dalam log ini.
