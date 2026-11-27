"""Repeatable demonstration data. Never overwrites grades or student records."""
import argparse
from krs_service import KRSService


def seed(service):
    if not any(s['nim'] == '2001' for s in service.list_students()):
        service.add_student('2001', 'Mahasiswa Demo', 'PA001')
    courses = [
        ('CS101', 'Algoritma', 3, 'Senin', '08:00', '10:00'),
        ('CS102', 'Struktur Data', 3, 'Selasa', '08:00', '10:00'),
        ('CS103', 'Basis Data', 3, 'Rabu', '08:00', '10:00'),
        ('CS104', 'Pemrograman Web', 3, 'Senin', '09:00', '11:00'),
    ]
    existing = {c['code'] for c in service.list_courses()}
    for course in courses:
        if course[0] not in existing:
            service.add_matakuliah(*course)
    with service._transaction():
        service.conn.execute("INSERT OR IGNORE INTO prerequisite VALUES('CS102','CS101')")
    print('Data demo siap: NIM 2001, dosen PA PA001. CS102 memerlukan CS101; CS104 bentrok dengan CS101.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', default='krs.db')
    args = parser.parse_args()
    service = KRSService(args.db)
    try:
        seed(service)
    finally:
        service.close()
