-- Bind parameters secara berurutan: kode_mk, nim, semester aktif.
-- Return seluruh prasyarat yang belum lulus A/B/C pada semester sebelumnya.
SELECT p.prereq_kode AS code, m.name
FROM prerequisite AS p
JOIN matakuliah AS m ON m.code = p.prereq_kode
WHERE p.kode_mk = ?
  AND NOT EXISTS (
      SELECT 1
      FROM grades AS g
      WHERE g.nim = ?
        AND g.kode_mk = p.prereq_kode
        AND g.semester < ?
        AND g.grade IN ('A','B','C')
  )
ORDER BY p.prereq_kode;

-- Indeks dibuat pada schema.sql, bukan perlu dijalankan setiap kali query:
-- prerequisite PRIMARY KEY(kode_mk, prereq_kode)
-- matakuliah PRIMARY KEY(code)
-- CREATE INDEX idx_grades_pass ON grades(nim, kode_mk, semester, grade);
-- EXPLAIN QUERY PLAN menunjukkan ketiganya dipakai sebagai indexed SEARCH.
-- Tidak memakai SELECT grade pertama: satu percobaan lulus di semester lama
-- sudah cukup, walaupun mahasiswa juga memiliki percobaan nilai D/E lainnya.
