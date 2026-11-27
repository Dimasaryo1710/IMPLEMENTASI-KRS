PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS mahasiswa (
    nim TEXT PRIMARY KEY,
    nama TEXT NOT NULL CHECK(length(trim(nama)) > 0),
    dosen_pa_id TEXT NOT NULL CHECK(length(trim(dosen_pa_id)) > 0)
);
CREATE TABLE IF NOT EXISTS matakuliah (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    credits INTEGER NOT NULL CHECK(credits BETWEEN 1 AND 4),
    day TEXT NOT NULL CHECK(day IN ('Senin','Selasa','Rabu','Kamis','Jumat','Sabtu','Minggu')),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    CHECK(start_time < end_time)
);
CREATE TABLE IF NOT EXISTS prerequisite (
    kode_mk TEXT NOT NULL REFERENCES matakuliah(code),
    prereq_kode TEXT NOT NULL REFERENCES matakuliah(code),
    PRIMARY KEY(kode_mk, prereq_kode),
    CHECK(kode_mk <> prereq_kode)
);
CREATE TABLE IF NOT EXISTS krs (
    id INTEGER PRIMARY KEY,
    nim TEXT NOT NULL REFERENCES mahasiswa(nim),
    semester INTEGER NOT NULL CHECK(semester > 0),
    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','submitted','approved','revision')),
    dosen_pa_id TEXT,
    revision_note TEXT,
    UNIQUE(nim, semester)
);
CREATE TABLE IF NOT EXISTS krs_detail (
    krs_id INTEGER NOT NULL REFERENCES krs(id) ON DELETE CASCADE,
    kode_mk TEXT NOT NULL REFERENCES matakuliah(code),
    PRIMARY KEY(krs_id, kode_mk)
);
CREATE TABLE IF NOT EXISTS grades (
    nim TEXT NOT NULL REFERENCES mahasiswa(nim),
    kode_mk TEXT NOT NULL REFERENCES matakuliah(code),
    semester INTEGER NOT NULL CHECK(semester > 0),
    grade TEXT NOT NULL CHECK(grade IN ('A','B','C','D','E')),
    PRIMARY KEY(nim, kode_mk, semester)
);
CREATE TABLE IF NOT EXISTS krs_history (
    id INTEGER PRIMARY KEY,
    krs_id INTEGER NOT NULL REFERENCES krs(id),
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    note TEXT,
    changed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_grades_pass ON grades(nim, kode_mk, semester, grade);
CREATE INDEX IF NOT EXISTS idx_detail_course ON krs_detail(kode_mk);
CREATE INDEX IF NOT EXISTS idx_prereq_reverse ON prerequisite(prereq_kode);
CREATE INDEX IF NOT EXISTS idx_history_krs ON krs_history(krs_id, id);
