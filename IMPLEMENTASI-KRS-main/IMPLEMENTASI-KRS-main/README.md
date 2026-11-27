# Implementasi Modul KRS — Minggu 5–6

Implementasi tugas pengisian KRS dengan Python, FastAPI, SQLite, Chain of
Responsibility, state machine, transaksi, dan pengujian pytest + Hypothesis.

## Menjalankan di Windows

Gunakan **Python 3.10 atau lebih baru**. Python 3.12 digunakan saat verifikasi.
Ekstrak ZIP, buka terminal di folder yang berisi `app.py`, lalu:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python seed.py
.venv\Scripts\python krs.py
```

Buka **http://127.0.0.1:8000/docs**. Halaman ini menyediakan formulir interaktif:
pilih endpoint → **Try it out** → isi data → **Execute**. Swagger UI standar
memuat aset dari CDN, sehingga halaman `/docs` membutuhkan koneksi internet;
API dan databasenya berjalan lokal.

Linux/macOS: gunakan `.venv/bin/python` sebagai pengganti `.venv\Scripts\python`.
Alternatif server: `python -m uvicorn app:app --host 127.0.0.1 --port 8000`.
Tidak perlu folder `static` atau aset Swagger lokal.

## Demo cepat melalui /docs

Setelah `seed.py`, tersedia mahasiswa **2001**, dosen PA **PA001**, serta:

| Kode | Mata kuliah | SKS | Jadwal | Keterangan |
|---|---|---:|---|---|
| CS101 | Algoritma | 3 | Senin 08:00–10:00 | Tanpa prasyarat |
| CS102 | Struktur Data | 3 | Selasa 08:00–10:00 | Prasyarat CS101 |
| CS103 | Basis Data | 3 | Rabu 08:00–10:00 | Tanpa prasyarat |
| CS104 | Pemrograman Web | 3 | Senin 09:00–11:00 | Bentrok dengan CS101 |

1. `POST /krs/2001/add/CS102` → ditolak karena belum lulus CS101.
2. `PUT /grades/2001/CS101`, body `{"grade":"C","semester":2}` → catat kelulusan sebelumnya.
3. `POST /krs/2001/add/CS102` → berhasil.
4. `POST /krs/2001/add/CS101` → berhasil (retake diperbolehkan, tetapi tidak dua kali pada KRS yang sama).
5. `POST /krs/2001/add/CS104` → ditolak karena bentrok CS101.
6. `GET /krs/2001/validate` → valid, total 6 SKS.
7. `POST /krs/2001/approve/PA001` → ditolak; masih draft.
8. `POST /krs/2001/submit` → submitted.
9. `POST /krs/2001/reject/PA001`, body `{"note":"Hapus CS101 dari rencana studi."}` → revision.
10. `DELETE /krs/2001/courses/CS101` → berhasil.
11. `POST /krs/2001/submit` → submitted lagi.
12. `POST /krs/2001/approve/PA001` → approved.
13. `GET /krs/2001` → lihat status, detail, total SKS, dan histori transisi.
14. Coba menambah/menghapus MK atau submit ulang → ditolak karena approved.

Jalankan demo pada database baru agar urutan hasil sama. `seed.py` dapat diulang,
tetapi tidak mereset KRS yang sudah disetujui. Untuk demo baru gunakan:

```powershell
.venv\Scripts\python seed.py --db demo_baru.db
.venv\Scripts\python krs.py --db demo_baru.db --semester 3
```

## Semester dan data

Semester adalah **nomor urut semester mahasiswa** (1, 2, 3, ...), bukan kode tahun
ajaran. Default semester aktif = **3**. Nilai hanya memenuhi prasyarat jika ada
percobaan dengan nilai A/B/C dan semester nilai **lebih kecil** daripada semester
KRS aktif. Nilai pada semester yang sama atau di masa depan tidak dihitung.
Mahasiswa dapat memiliki KRS terpisah untuk semester berbeda.

```powershell
python krs.py --semester 4 --db krs.db
```

Untuk entry point `uvicorn app:app`, set `KRS_DB_PATH` dan `KRS_SEMESTER` sebelum
server dijalankan. Semua request pada satu server memakai semester aktif yang
dikonfigurasi saat startup. Database baru `krs.db` dibuat otomatis dari `schema.sql`.

Arsip kode/data awal disimpan di `legacy/` untuk referensi. File tersebut tidak
digunakan aplikasi baru. Database lama **tidak dimigrasikan otomatis**, karena
nilai lama tidak mempunyai semester, dan data mahasiswa tidak menyimpan dosen PA.
Gunakan seed atau API untuk mengisi data yang lengkap; jangan mengarahkan server
baru ke `legacy/krs_http.db`.

## Endpoint

| Method | Path | Fungsi |
|---|---|---|
| GET | `/health` | Status server + semester aktif |
| POST / GET | `/students` | Tambah / daftar mahasiswa |
| POST / GET | `/courses` | Tambah / daftar MK |
| POST | `/courses/{kode_mk}/prerequisites` | Tetapkan prasyarat |
| PUT | `/grades/{nim}/{kode_mk}` | Simpan/koreksi nilai beserta semester |
| POST | `/krs/{nim}` | Buat draft kosong (opsional; tambah MK juga membuat draft) |
| GET | `/krs/{nim}` | Detail KRS dan histori |
| POST | `/krs/{nim}/add/{kode_mk}` | Tambah MK + validasi otomatis |
| DELETE | `/krs/{nim}/courses/{kode_mk}` | Hapus MK |
| GET | `/krs/{nim}/validate` | Validasi ulang KRS |
| POST | `/krs/{nim}/submit` | Draft/revision → submitted |
| POST | `/krs/{nim}/approve/{dosen_pa_id}` | Submitted → approved |
| POST | `/krs/{nim}/reject/{dosen_pa_id}` | Submitted → revision, body `{"note":"Alasan"}` |

Skema body tersedia di `/docs`. Contoh tambah mahasiswa:
`{"nim":"2002","nama":"Mahasiswa Baru","dosen_pa_id":"PA002"}`.
Contoh MK: `{"code":"IF201","name":"Jaringan Komputer","credits":3,"day":"Kamis","start_time":"08:00","end_time":"10:00"}`.

Error bisnis berbentuk `{"ok":false,"code":"...","message":"...","details":{...}}`.
HTTP 400 untuk aturan/input, 403 dosen PA salah, 404 data hilang, 409 status terkunci/
duplikat master data, 422 format request tidak memenuhi skema Pydantic.
Validasi `GET .../validate` mengembalikan `passed`, `code`, `message`, `details`, dan
`total_sks`; hasil gagal tetap HTTP 200 karena merupakan hasil pemeriksaan.

## Aturan bisnis dan implementasi

- SKS per MK 1–4; total KRS maksimal 24.
- Rantai `SKSValidator → PrerequisiteValidator → ConflictValidator → DuplicateValidator`.
  Abstract class `Validator`; hasil `ValidationResult(passed, message, code, details)`.
  Evaluasi berhenti pada kegagalan pertama.
- Semua prasyarat wajib lulus minimal C pada semester sebelumnya.
- Jadwal memakai nama hari Indonesia dan jam `HH:MM` 24 jam. Interval yang
  bersinggungan bertabrakan; 08:00–10:00 dan 10:00–12:00 diperbolehkan.
- Duplikat ditolak oleh validator dan primary key gabungan di database.
- KRS hanya dapat diedit pada draft/revision. KRS kosong tidak dapat disubmit.
- `DRAFT → SUBMITTED`, `SUBMITTED → APPROVED/REVISION`, `REVISION → SUBMITTED`.
  Approved adalah status akhir. Semua transisi diperiksa `transition()` dan dicatat.
- Approval/revisi hanya menerima ID dosen PA yang terdaftar pada mahasiswa.
- Transaksi `BEGIN IMMEDIATE` mencakup baca, validasi, tulis, dan histori; gagal
  berarti rollback. `RLock` melindungi connection bersama pada worker threads.
  Dua connection juga diserialisasi oleh SQLite saat menambah MK.
- Nilai yang dipakai prasyarat KRS submitted/approved dikunci dari perubahan.
  Untuk submitted, dosen dapat meminta revision terlebih dahulu. Koreksi setelah
  approved memerlukan alur administrasi lanjutan yang tidak dicakup tugas ini.

## Menjalankan tes

```powershell
.venv\Scripts\python -m pytest -q --hypothesis-show-statistics
```

Terdapat unit test, integration test HTTP, seluruh 16 pasangan transisi state,
rollback transaksi, persistensi antar semester, konkurensi, dan **1.000 contoh
Hypothesis** dengan daftar mata kuliah ber-SKS 1–4. Tes memakai database sementara
atau in-memory, sehingga tidak mengubah data demo.

Hasil verifikasi terdapat di `docs/HASIL_PENGUJIAN.txt` dan
`docs/LAPORAN_KESESUAIAN.md`. AI Log dan OPAR tersedia di folder `docs/`.

## Struktur

- `app.py`: API dan lifecycle database.
- `krs.py`: launcher server, tetap mendukung `--serve`.
- `krs_service.py`: service + transaction management.
- `validators.py`: Chain of Responsibility.
- `state_machine.py`: enum dan aturan transisi.
- `schema.sql`: skema, constraints, dan indeks.
- `seed.py`: data demo yang dapat diulang.
- `tests/`: unit, API integration, dan property-based tests.
- `docs/`: query, hasil pengujian, AI Log, OPAR, dan pemetaan tugas.
- `legacy/`: salinan kode/data awal, bukan entry point yang aktif.

## Batas cakupan

Ini aplikasi demonstrasi akademik lokal. ID mahasiswa/dosen disuplai pada API;
belum ada login atau verifikasi identitas aktor. Pemeriksaan dosen PA adalah
aturan bisnis, bukan autentikasi. Rekomendasi AI/CSP (+10%) tidak diimplementasikan
karena bersifat opsional pada PDF. Tidak ada biaya atau layanan LLM yang diperlukan.
