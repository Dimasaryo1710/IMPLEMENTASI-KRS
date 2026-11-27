# Laporan Kesesuaian — Modul KRS Minggu 5–6

Acuan: PDF 1795782219.pdf yang diunggah pengguna. Persentase di bawah adalah
bobot deliverable pada PDF, bukan prediksi nilai dosen.

| Deliverable | Implementasi | Bukti |
|---|---|---|
| Database Schema (20%) | Empat tabel wajib + mahasiswa, grades per semester, histori; many-to-many, foreign keys, unique dan CHECK | schema.sql; test persistensi dan foreign keys |
| KRS Manager Service (40%) | add_course, remove_course, validate_krs, submit_krs, approve_krs; tambahan reject_krs | krs_service.py, app.py; tes HTTP alur lengkap |
| Validation Rules (25%) | Maksimal 24 SKS, semua prasyarat A/B/C semester terdahulu, tidak duplikat, tanpa overlap jadwal | validators.py; tests/test_service.py dan test_api.py |
| Unit + Integration Tests (10%) | pytest service + HTTP + Hypothesis 1.000 contoh SKS 1–4 | tests/; HASIL_PENGUJIAN.txt |
| AI Log + OPAR (5%) | Ringkasan sesi bantuan AI dan refleksi kerja | AI_LOG.md, OPAR.md |

## Langkah pengerjaan dalam PDF

1. **Validation Chain:** abstract Validator, ValidationResult, empat validator sesuai
   urutan PDF dan penghentian pada kegagalan pertama. Diuji memakai validator
   sentinel yang akan gagal jika chain diteruskan setelah penolakan.
2. **State Machine:** enum KRSStatus, method transition, seluruh empat transisi
   wajib. Semua 16 pasangan sumber/tujuan diperiksa dalam tes.
3. **Query Prasyarat:** NOT EXISTS, filter semester lama dan nilai A/B/C,
   query terpisah untuk dibaca, indeks dan rencana eksekusi terdokumentasi.
4. **Property-Based Testing:** @given list integer 1–4, max_examples=1000,
   mengecek total tersimpan setelah setiap tambah/penolakan, dan memastikan
   penolakan tidak mengubah data.

## Kriteria sukses

- Tambah/hapus tersedia melalui API dan diuji lewat HTTP TestClient.
- Prasyarat berjalan otomatis saat tambah dan diperiksa ulang saat submit/approve.
- Error memuat nama prasyarat, misalnya “Prasyarat tidak terpenuhi: Algoritma”.
- Draft tidak bisa langsung approved. Approved tidak bisa dikembalikan menjadi submitted.
- KRS submitted/approved menolak perubahan MK.
- Kegagalan transaksi tidak menyisakan status atau histori parsial.
- Hasil eksekusi pengujian tersimpan bersama paket.

## Perubahan terhadap ZIP awal

Entry point krs.py kini mengarah ke service/API yang sama dengan app.py. Folder
static tidak lagi diperlukan. Implementasi lama dipertahankan pada legacy/ dan
tidak menjadi aplikasi aktif. Tidak ada migrasi otomatis terhadap database lama
karena semester nilai dan identitas dosen PA memang tidak tersedia pada skema lama.

## Batas penilaian

Rekomendasi AI/CSP adalah challenge opsional +10% dan tidak disertakan. Login,
frontend mandiri, dan layanan LLM tidak diminta sebagai deliverable wajib. ID aktor
pada API bukan autentikasi. Definisi OPAR tidak dijabarkan PDF, sehingga dokumen
menggunakan Objective–Plan–Action–Reflection secara eksplisit. Hasil tes lokal
merupakan bukti perilaku yang diuji, bukan jaminan nilai atau pengujian lingkungan
komputer dosen.
