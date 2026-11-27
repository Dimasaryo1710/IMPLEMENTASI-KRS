import pytest
from krs_service import KRSService


@pytest.fixture
def svc():
    service = KRSService(':memory:', semester=3)
    service.add_student('2001', 'Mahasiswa Uji', 'PA001')
    yield service
    service.close()


@pytest.fixture
def courses(svc):
    svc.add_matakuliah('CS101', 'Algoritma', 3, 'Senin', '08:00', '10:00')
    svc.add_matakuliah('CS102', 'Struktur Data', 3, 'Selasa', '08:00', '10:00')
    svc.add_matakuliah('CS103', 'Basis Data', 3, 'Senin', '09:00', '11:00')
    svc.add_matakuliah('CS104', 'Matematika', 3, 'Senin', '10:00', '12:00')
    svc.add_prerequisite('CS102', 'CS101')
    return svc
