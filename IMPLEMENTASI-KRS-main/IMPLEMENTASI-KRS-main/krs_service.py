"""KRS business logic. A write lock covers validation AND mutation atomically."""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock

from state_machine import KRSStatus, transition
from validators import ValidationContext, build_validation_chain

DAYS = ('Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu')
MISSING_PREREQUISITES_SQL = '''
SELECT p.prereq_kode AS code, m.name
FROM prerequisite AS p
JOIN matakuliah AS m ON m.code = p.prereq_kode
WHERE p.kode_mk = ?
  AND NOT EXISTS (
      SELECT 1 FROM grades AS g
      WHERE g.nim = ? AND g.kode_mk = p.prereq_kode
        AND g.semester < ? AND g.grade IN ('A','B','C')
  )
ORDER BY p.prereq_kode
'''


class KRSException(Exception):
    def __init__(self, code, message, details=None, status_code=400):
        super().__init__(message)
        self.code, self.message = code, message
        self.details = details or {}
        self.status_code = status_code


class KRSService:
    def __init__(self, db_path='krs.db', semester=3):
        if type(semester) is not int or semester < 1:
            raise ValueError('Semester harus bilangan bulat positif.')
        self.semester = semester
        self._lock = RLock()
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False,
                                    isolation_level=None, timeout=15)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute('PRAGMA foreign_keys=ON')
        self.conn.execute('PRAGMA busy_timeout=15000')
        self.conn.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
        self.validators = build_validation_chain()

    @contextmanager
    def _transaction(self):
        # RLock protects this shared connection in FastAPI worker threads.
        # BEGIN IMMEDIATE also serializes different connections/processes on SQLite.
        with self._lock:
            self.conn.execute('BEGIN IMMEDIATE')
            try:
                yield
                self.conn.commit()
            except BaseException:
                self.conn.rollback()
                raise

    @staticmethod
    def _text(value, label):
        if not isinstance(value, str) or not value.strip():
            raise KRSException('invalid_input', f'{label} wajib diisi.')
        return value.strip()

    def _student(self, nim):
        row = self.conn.execute('SELECT * FROM mahasiswa WHERE nim=?', (nim,)).fetchone()
        if row is None:
            raise KRSException('student_not_found', 'Mahasiswa tidak ditemukan.', status_code=404)
        return dict(row)

    def _course(self, code):
        row = self.conn.execute('SELECT * FROM matakuliah WHERE code=?', (code,)).fetchone()
        if row is None:
            raise KRSException('course_not_found', f'Mata kuliah {code} tidak ditemukan.', status_code=404)
        return dict(row)

    def _krs(self, nim, create=False):
        self._student(nim)
        row = self.conn.execute('SELECT * FROM krs WHERE nim=? AND semester=?',
                                (nim, self.semester)).fetchone()
        if row is None and create:
            self.conn.execute('INSERT INTO krs(nim,semester) VALUES(?,?)', (nim, self.semester))
            row = self.conn.execute('SELECT * FROM krs WHERE nim=? AND semester=?',
                                    (nim, self.semester)).fetchone()
        if row is None:
            raise KRSException('krs_not_found', 'KRS semester ini belum dibuat.', status_code=404)
        return dict(row)

    def _courses(self, krs_id):
        return [dict(r) for r in self.conn.execute('''SELECT m.* FROM krs_detail d
            JOIN matakuliah m ON m.code=d.kode_mk WHERE d.krs_id=? ORDER BY m.code''', (krs_id,))]

    def _validate(self, nim, courses):
        missing = {c['code']: [dict(r) for r in self.conn.execute(
            MISSING_PREREQUISITES_SQL, (c['code'], nim, self.semester))] for c in courses}
        return self.validators.validate(ValidationContext(courses, missing))

    @staticmethod
    def _enforce(result):
        if not result.passed:
            raise KRSException(result.code, result.message, result.details)

    @staticmethod
    def _editable(krs):
        if krs['status'] not in (KRSStatus.DRAFT.value, KRSStatus.REVISION.value):
            raise KRSException('krs_locked', 'KRS hanya dapat diubah saat draft atau revision.', status_code=409)

    def add_student(self, nim, nama, dosen_pa_id):
        nim, nama, pa = (self._text(nim, 'NIM'), self._text(nama, 'Nama'),
                         self._text(dosen_pa_id, 'Dosen PA'))
        with self._transaction():
            if self.conn.execute('SELECT 1 FROM mahasiswa WHERE nim=?', (nim,)).fetchone():
                raise KRSException('student_exists', 'NIM sudah terdaftar.', status_code=409)
            self.conn.execute('INSERT INTO mahasiswa VALUES(?,?,?)', (nim, nama, pa))
        return {'nim': nim, 'nama': nama, 'dosen_pa_id': pa}

    def list_students(self):
        with self._lock:
            return [dict(r) for r in self.conn.execute('SELECT * FROM mahasiswa ORDER BY nim')]

    def add_matakuliah(self, code, name, credits, day, start_time, end_time):
        code, name = self._text(code, 'Kode MK'), self._text(name, 'Nama MK')
        if type(credits) is not int or not 1 <= credits <= 4:
            raise KRSException('invalid_sks', 'SKS mata kuliah harus 1–4.')
        pattern = r'(?:[01]\d|2[0-3]):[0-5]\d'
        if (day not in DAYS or not isinstance(start_time, str) or not isinstance(end_time, str)
                or not re.fullmatch(pattern, start_time) or not re.fullmatch(pattern, end_time)
                or start_time >= end_time):
            raise KRSException('invalid_schedule', 'Hari/jam tidak valid. Gunakan HH:MM; mulai harus sebelum selesai.')
        with self._transaction():
            if self.conn.execute('SELECT 1 FROM matakuliah WHERE code=?', (code,)).fetchone():
                raise KRSException('course_exists', 'Kode mata kuliah sudah ada.', status_code=409)
            self.conn.execute('INSERT INTO matakuliah VALUES(?,?,?,?,?,?)',
                              (code, name, credits, day, start_time, end_time))
        return {'code': code, 'name': name, 'credits': credits, 'day': day,
                'start_time': start_time, 'end_time': end_time}

    def list_courses(self):
        with self._lock:
            return [dict(r) for r in self.conn.execute('SELECT * FROM matakuliah ORDER BY code')]

    def add_prerequisite(self, kode_mk, prereq_kode):
        with self._transaction():
            self._course(kode_mk)
            self._course(prereq_kode)
            # Reject cycles, including indirect A -> B -> C -> A.
            cyclic = self.conn.execute('''WITH RECURSIVE deps(code) AS (
                SELECT ? UNION SELECT p.prereq_kode FROM prerequisite p JOIN deps d ON p.kode_mk=d.code
                ) SELECT 1 FROM deps WHERE code=?''', (prereq_kode, kode_mk)).fetchone()
            if cyclic:
                raise KRSException('cyclic_prerequisite', 'Prasyarat tidak boleh membentuk siklus.')
            if self.conn.execute('SELECT 1 FROM prerequisite WHERE kode_mk=? AND prereq_kode=?',
                                  (kode_mk, prereq_kode)).fetchone():
                raise KRSException('prerequisite_exists', 'Prasyarat sudah terdaftar.', status_code=409)
            self.conn.execute('INSERT INTO prerequisite VALUES(?,?)', (kode_mk, prereq_kode))
        return {'kode_mk': kode_mk, 'prereq_kode': prereq_kode}

    def set_grade(self, nim, kode_mk, grade, semester):
        if grade not in ('A','B','C','D','E') or type(semester) is not int or semester < 1:
            raise KRSException('invalid_grade', 'Nilai harus A/B/C/D/E dan semester harus positif.')
        with self._transaction():
            self._student(nim)
            self._course(kode_mk)
            # A grade used by a submitted/approved KRS is frozen for this assignment.
            # Require revision before changing it to avoid invalidating an approval silently.
            locked = self.conn.execute('''SELECT 1 FROM krs k JOIN krs_detail d ON d.krs_id=k.id
                JOIN prerequisite p ON p.kode_mk=d.kode_mk
                WHERE k.nim=? AND k.status IN ('submitted','approved')
                AND p.prereq_kode=? AND k.semester>? LIMIT 1''', (nim, kode_mk, semester)).fetchone()
            if locked:
                raise KRSException('grade_locked', 'Nilai digunakan oleh KRS submitted/approved; lakukan revisi terlebih dahulu.', status_code=409)
            self.conn.execute('''INSERT INTO grades VALUES(?,?,?,?)
                ON CONFLICT(nim,kode_mk,semester) DO UPDATE SET grade=excluded.grade''',
                (nim, kode_mk, semester, grade))
        return {'nim': nim, 'kode_mk': kode_mk, 'grade': grade, 'semester': semester}

    def create_krs(self, nim):
        with self._transaction():
            return self._krs(nim, create=True)

    def add_course(self, nim, kode_mk):
        with self._transaction():
            course = self._course(kode_mk)
            krs = self._krs(nim, create=True)
            self._editable(krs)
            courses = self._courses(krs['id']) + [course]
            self._enforce(self._validate(nim, courses))
            self.conn.execute('INSERT INTO krs_detail VALUES(?,?)', (krs['id'], kode_mk))
            return {'ok': True, 'message': f'{course["name"]} berhasil ditambahkan.',
                    'total_sks': sum(c['credits'] for c in courses)}

    def remove_course(self, nim, kode_mk):
        with self._transaction():
            krs = self._krs(nim)
            self._editable(krs)
            cur = self.conn.execute('DELETE FROM krs_detail WHERE krs_id=? AND kode_mk=?',
                                    (krs['id'], kode_mk))
            if cur.rowcount == 0:
                raise KRSException('not_enrolled', 'Mata kuliah tidak ada di KRS.', status_code=404)
            return {'ok': True, 'message': 'Mata kuliah berhasil dihapus.'}

    def validate_krs(self, nim):
        with self._transaction():
            krs = self._krs(nim)
            courses = self._courses(krs['id'])
            result = self._validate(nim, courses).to_dict()
            if result['passed'] and not courses:
                result.update(passed=False, code='empty_krs', message='Pilih minimal satu mata kuliah.')
            result['total_sks'] = sum(c['credits'] for c in courses)
            return result

    def _change_status(self, krs, target, actor, note=None):
        try:
            target = transition(KRSStatus(krs['status']), target)
        except ValueError as exc:
            raise KRSException('invalid_transition', str(exc), status_code=409) from exc
        approver = actor if target == KRSStatus.APPROVED else None
        self.conn.execute('UPDATE krs SET status=?, dosen_pa_id=?, revision_note=? WHERE id=?',
                          (target.value, approver, note, krs['id']))
        self.conn.execute('''INSERT INTO krs_history(krs_id,from_status,to_status,actor_id,note)
            VALUES(?,?,?,?,?)''', (krs['id'], krs['status'], target.value, actor, note))
        return {'ok': True, 'status': target.value, 'message': 'Status KRS berhasil diubah.'}

    def submit_krs(self, nim):
        with self._transaction():
            krs = self._krs(nim)
            courses = self._courses(krs['id'])
            if not courses:
                raise KRSException('empty_krs', 'Pilih minimal satu mata kuliah sebelum submit.')
            self._enforce(self._validate(nim, courses))
            return self._change_status(krs, KRSStatus.SUBMITTED, nim)

    def _authorize_pa(self, nim, dosen_pa_id):
        if self._student(nim)['dosen_pa_id'] != dosen_pa_id:
            raise KRSException('wrong_advisor', 'Hanya dosen PA mahasiswa ini yang dapat memproses KRS.', status_code=403)

    def approve_krs(self, nim, dosen_pa_id):
        with self._transaction():
            self._authorize_pa(nim, dosen_pa_id)
            krs = self._krs(nim)
            self._enforce(self._validate(nim, self._courses(krs['id'])))
            return self._change_status(krs, KRSStatus.APPROVED, dosen_pa_id)

    def reject_krs(self, nim, dosen_pa_id, note):
        note = self._text(note, 'Alasan revisi')
        with self._transaction():
            self._authorize_pa(nim, dosen_pa_id)
            return self._change_status(self._krs(nim), KRSStatus.REVISION, dosen_pa_id, note)

    def get_krs(self, nim):
        with self._transaction():
            krs = self._krs(nim)
            courses = self._courses(krs['id'])
            history = [dict(r) for r in self.conn.execute(
                'SELECT * FROM krs_history WHERE krs_id=? ORDER BY id', (krs['id'],))]
            return {**krs, 'courses': courses, 'total_sks': sum(c['credits'] for c in courses), 'history': history}

    def close(self):
        with self._lock:
            self.conn.close()
