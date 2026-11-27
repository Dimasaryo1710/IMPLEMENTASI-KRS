# OPAR — Modul KRS Minggu 5–6

PDF meminta OPAR tanpa menjelaskan kepanjangannya. Dokumen ini menggunakan
**Objective, Plan, Action, Reflection** sebagai struktur refleksi kerja.

## Objective

Menghasilkan sistem pengisian KRS yang memvalidasi batas 24 SKS, prasyarat lulus
minimal C pada semester sebelumnya, duplikat, dan bentrok jadwal. Sistem harus
mendukung tambah/hapus melalui API, submit, approval dosen PA, serta revisi tanpa
lompatan status. Kegagalan validasi tidak boleh meninggalkan perubahan parsial.

## Plan

1. Cocokkan setiap deliverable PDF terhadap kode awal dan jalankan pemeriksaan.
2. Tetapkan skema relasional dengan mahasiswa, empat tabel wajib, nilai per
   semester, serta histori transisi.
3. Pisahkan aturan menjadi Chain of Responsibility dan status menjadi enum.
4. Bungkus validasi dan penulisan dalam transaksi SQLite.
5. Sediakan API dan data demo yang memakai service sama.
6. Uji batas, alur penolakan, persistensi, konkurensi, dan 1.000 contoh acak.
7. Susun petunjuk menjalankan dan bukti kesesuaian yang dapat diperiksa kembali.

## Action

- Menambahkan schema.sql, foreign keys, primary key gabungan dan indeks.
- Mengimplementasikan NOT EXISTS untuk prasyarat, dengan g.semester < semester aktif.
- Membuat empat validator dan menghentikan evaluasi pada kegagalan pertama.
- Membuat state machine draft/submitted/approved/revision; approved tidak dapat diedit.
- Menambahkan endpoint penolakan dengan alasan dan pemeriksaan dosen PA.
- Memperbaiki lifecycle database, akses worker threads, serta launcher tanpa aset static hilang.
- Mengganti tes yang tidak cocok dengan implementasi dengan tes service dan HTTP.
- Menambahkan pengujian Hypothesis 1.000 contoh, rollback, dan dua connection bersamaan.
- Mengarsipkan kode lama untuk menjaga referensi pekerjaan awal.

## Reflection

Masalah utama kode awal adalah dua implementasi aplikasi yang berbeda serta
file tes yang mengharapkan antarmuka ketiga. Menambah fungsi tanpa menyatukan
entry point dan tes menyebabkan fitur tampak tersedia tetapi tidak berjalan
sebagai satu sistem.

Pemeriksaan state pada approve saja tidak cukup: add, remove, dan submit juga
harus memeriksa status. Penyimpanan nilai tanpa semester juga membuat aturan
“semester sebelumnya” tidak dapat dijalankan secara benar.

Pemeriksaan total SKS sebelum insert harus berada pada transaksi yang sama.
Jika dua request membaca total 20 bersamaan, keduanya dapat mengira tambahan
4 SKS aman. BEGIN IMMEDIATE memastikan request kedua melihat hasil pertama,
sehingga total tetap 24.

Property-based testing memperluas variasi daftar mata kuliah dan urutan penolakan.
Tes ini tidak membuktikan seluruh kemungkinan program benar; tetap diperlukan
tes terarah untuk prasyarat, status, jadwal, HTTP, dan kegagalan penulisan.

Pengembangan berikutnya dapat menambah autentikasi dosen/mahasiswa, periode
akademik, audit perubahan nilai yang lengkap, UI mandiri, serta rekomendasi CSP
opsional. Cakupan saat ini adalah demonstrasi lokal sesuai deliverable wajib.
