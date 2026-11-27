"""FastAPI entry point. No database is opened merely by importing this module."""
import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from krs_service import KRSException, KRSService

NonEmpty = Annotated[str, Field(min_length=1, max_length=200)]


class StudentIn(BaseModel):
    nim: NonEmpty
    nama: NonEmpty
    dosen_pa_id: NonEmpty


class CourseIn(BaseModel):
    code: NonEmpty
    name: NonEmpty
    credits: Annotated[int, Field(strict=True, ge=1, le=4)]
    day: NonEmpty
    start_time: NonEmpty
    end_time: NonEmpty


class PrerequisiteIn(BaseModel):
    prereq_kode: NonEmpty


class GradeIn(BaseModel):
    grade: NonEmpty
    semester: Annotated[int, Field(strict=True, ge=1)]


class RevisionIn(BaseModel):
    note: NonEmpty


def create_app(db_path=None, semester=None):
    db_path = db_path if db_path is not None else os.getenv('KRS_DB_PATH', 'krs.db')
    semester = semester if semester is not None else int(os.getenv('KRS_SEMESTER', '3'))

    @asynccontextmanager
    async def lifespan(api):
        api.state.service = KRSService(db_path, semester)
        try:
            yield
        finally:
            api.state.service.close()

    api = FastAPI(title='Modul KRS Minggu 5–6', version='2.0.0', lifespan=lifespan,
                  description='Pengisian KRS, validasi otomatis, submit, revisi, dan approval PA. '
                              'Gunakan POST /students dan /courses untuk mengisi data awal. '
                              'ID aktor disuplai untuk demonstrasi tugas; autentikasi belum diterapkan.')

    @api.exception_handler(KRSException)
    async def business_error(request, exc):
        return JSONResponse(status_code=exc.status_code, content={
            'ok': False, 'code': exc.code, 'message': exc.message, 'details': exc.details})

    @api.get('/', include_in_schema=False)
    def home():
        return RedirectResponse('/docs')

    @api.get('/health')
    def health():
        return {'status': 'ok', 'semester': semester}

    @api.post('/students', status_code=201)
    def add_student(body: StudentIn, request: Request):
        return request.app.state.service.add_student(**body.model_dump())

    @api.get('/students')
    def students(request: Request):
        return request.app.state.service.list_students()

    @api.post('/courses', status_code=201)
    def add_course(body: CourseIn, request: Request):
        return request.app.state.service.add_matakuliah(**body.model_dump())

    @api.get('/courses')
    def courses(request: Request):
        return request.app.state.service.list_courses()

    @api.post('/courses/{kode_mk}/prerequisites', status_code=201)
    def prerequisite(kode_mk: str, body: PrerequisiteIn, request: Request):
        return request.app.state.service.add_prerequisite(kode_mk, body.prereq_kode)

    @api.put('/grades/{nim}/{kode_mk}')
    @api.post('/grades/{nim}/{kode_mk}', include_in_schema=False)
    def grade(nim: str, kode_mk: str, body: GradeIn, request: Request):
        return request.app.state.service.set_grade(nim, kode_mk, body.grade, body.semester)

    @api.post('/krs/{nim}', status_code=201)
    def create_krs(nim: str, request: Request):
        return request.app.state.service.create_krs(nim)

    @api.get('/krs/{nim}')
    def get_krs(nim: str, request: Request):
        return request.app.state.service.get_krs(nim)

    @api.post('/krs/{nim}/add/{kode_mk}')
    def enroll(nim: str, kode_mk: str, request: Request):
        return request.app.state.service.add_course(nim, kode_mk)

    @api.delete('/krs/{nim}/courses/{kode_mk}')
    @api.post('/krs/{nim}/remove/{kode_mk}', include_in_schema=False)
    def remove(nim: str, kode_mk: str, request: Request):
        return request.app.state.service.remove_course(nim, kode_mk)

    @api.get('/krs/{nim}/validate')
    def validate(nim: str, request: Request):
        return request.app.state.service.validate_krs(nim)

    @api.post('/krs/{nim}/submit')
    def submit(nim: str, request: Request):
        return request.app.state.service.submit_krs(nim)

    @api.post('/krs/{nim}/approve/{dosen_pa_id}')
    def approve(nim: str, dosen_pa_id: str, request: Request):
        return request.app.state.service.approve_krs(nim, dosen_pa_id)

    @api.post('/krs/{nim}/reject/{dosen_pa_id}')
    def reject(nim: str, dosen_pa_id: str, body: RevisionIn, request: Request):
        return request.app.state.service.reject_krs(nim, dosen_pa_id, body.note)

    return api


app = create_app()
