from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / 'api.db', semester=3)) as test_client:
        yield test_client


def add_student_and_courses(client):
    assert client.post('/students', json={'nim':'2001','nama':'Mahasiswa API','dosen_pa_id':'PA001'}).status_code == 201
    for code, day in [('A','Senin'),('B','Selasa'),('C','Senin')]:
        assert client.post('/courses', json={'code':code,'name':f'MK {code}','credits':3,
            'day':day,'start_time':'08:00','end_time':'10:00'}).status_code == 201


def test_docs_and_worker_thread_database(client):
    assert client.get('/docs').status_code == 200
    assert client.get('/openapi.json').status_code == 200
    assert client.get('/health').json()['semester'] == 3
    add_student_and_courses(client)
    assert len(client.get('/courses').json()) == 3
    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(lambda _: client.get('/courses').status_code, range(12)))
    assert statuses == [200] * 12


def test_api_complete_lifecycle_and_clear_errors(client):
    add_student_and_courses(client)
    assert client.post('/courses/B/prerequisites', json={'prereq_kode':'A'}).status_code == 201
    response = client.post('/krs/2001/add/B')
    assert response.status_code == 400
    assert response.json()['code'] == 'prereq_not_met'
    assert 'MK A' in response.json()['message']
    assert client.put('/grades/2001/A',json={'grade':'C','semester':2}).status_code == 200
    assert client.post('/krs/2001/add/B').status_code == 200
    assert client.post('/krs/2001/add/A').status_code == 200
    assert client.get('/krs/2001/validate').json()['passed']
    assert client.post('/krs/2001/add/A').json()['code'] == 'already_enrolled'
    assert client.post('/krs/2001/add/C').json()['code'] == 'schedule_conflict'
    assert client.post('/krs/2001/approve/PA001').status_code == 409
    assert client.post('/krs/2001/submit').status_code == 200
    assert client.post('/krs/2001/approve/WRONG').status_code == 403
    assert client.post('/krs/2001/reject/PA001',json={'note':'Hapus MK A'}).json()['status'] == 'revision'
    assert client.delete('/krs/2001/courses/A').status_code == 200
    assert client.post('/krs/2001/submit').status_code == 200
    assert client.post('/krs/2001/approve/PA001').json()['status'] == 'approved'
    assert client.post('/krs/2001/add/A').status_code == 409
    assert client.delete('/krs/2001/courses/B').status_code == 409
    assert client.post('/krs/2001/submit').status_code == 409
    final = client.get('/krs/2001').json()
    assert final['status'] == 'approved' and final['total_sks'] == 3
    assert len(final['history']) == 4


def test_request_validation_and_not_found(client):
    add_student_and_courses(client)
    assert client.get('/krs/missing').status_code == 404
    assert client.post('/courses',json={'code':'X'}).status_code == 422
    assert client.put('/grades/2001/A',json={'grade':'Z','semester':2}).status_code == 400
    assert client.post('/courses', json={'code':'X','name':'X','credits':-1,'day':'Senin',
        'start_time':'08:00','end_time':'09:00'}).status_code == 422
    assert client.post('/courses',json={'code':'X','name':'X','credits':3,'day':'Senin',
        'start_time':'25:00','end_time':'26:00'}).status_code == 400
    assert client.post('/students', json={'nim':'2001','nama':'Duplikat','dosen_pa_id':'PA001'}).status_code == 409


def test_api_sks_overflow_keeps_existing_data(client):
    assert client.post('/students',json={'nim':'N','nama':'Nama','dosen_pa_id':'P'}).status_code == 201
    for i in range(7):
        assert client.post('/courses',json={'code':str(i),'name':str(i),'credits':4,'day':'Senin',
            'start_time':f'{8+i:02}:00','end_time':f'{9+i:02}:00'}).status_code == 201
        response = client.post(f'/krs/N/add/{i}')
        assert response.status_code == (200 if i < 6 else 400)
    assert client.get('/krs/N').json()['total_sks'] == 24
