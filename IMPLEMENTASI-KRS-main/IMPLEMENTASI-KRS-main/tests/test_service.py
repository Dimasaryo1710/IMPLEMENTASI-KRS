from concurrent.futures import ThreadPoolExecutor
import sqlite3
import pytest
from krs_service import KRSException, KRSService
from state_machine import KRSStatus, ALLOWED_TRANSITIONS, transition
from validators import ValidationContext, SKSValidator, Validator, ValidationResult


def error(code):
    return pytest.raises(KRSException, match='.')


def test_missing_prerequisite_and_transaction_rollback(courses):
    with error('prereq_not_met') as exc:
        courses.add_course('2001', 'CS102')
    assert exc.value.code == 'prereq_not_met'
    assert 'Algoritma' in exc.value.message
    assert courses.conn.execute('SELECT COUNT(*) FROM krs').fetchone()[0] == 0
    assert courses.conn.execute('SELECT COUNT(*) FROM krs_detail').fetchone()[0] == 0


@pytest.mark.parametrize('grade,semester,passes', [
    ('A', 1, True), ('B', 2, True), ('C', 2, True), ('D', 2, False), ('E', 2, False),
    ('A', 3, False), ('A', 4, False)])
def test_grade_threshold_and_previous_semester(courses, grade, semester, passes):
    courses.set_grade('2001', 'CS101', grade, semester)
    if passes:
        assert courses.add_course('2001', 'CS102')['ok']
    else:
        with error('prereq_not_met') as exc:
            courses.add_course('2001', 'CS102')
        assert exc.value.code == 'prereq_not_met'


def test_passing_attempt_can_follow_failing_attempt(courses):
    courses.set_grade('2001', 'CS101', 'D', 1)
    courses.set_grade('2001', 'CS101', 'C', 2)
    assert courses.add_course('2001', 'CS102')['ok']


def test_all_prerequisites_required(courses):
    courses.add_prerequisite('CS102', 'CS104')
    courses.set_grade('2001', 'CS101', 'A', 1)
    with error('prereq_not_met') as exc:
        courses.add_course('2001', 'CS102')
    assert exc.value.details['missing'] == [{'code': 'CS104', 'name': 'Matematika'}]


def test_overlap_and_adjacent_boundary(courses):
    courses.add_course('2001', 'CS101')
    with error('schedule_conflict') as exc:
        courses.add_course('2001', 'CS103')
    assert exc.value.code == 'schedule_conflict'
    assert courses.add_course('2001', 'CS104')['total_sks'] == 6
    assert courses.validate_krs('2001')['passed']


def test_duplicate_and_remove(courses):
    courses.add_course('2001', 'CS101')
    with error('already_enrolled') as exc:
        courses.add_course('2001', 'CS101')
    assert exc.value.code == 'already_enrolled'
    assert len(courses.get_krs('2001')['courses']) == 1
    assert courses.remove_course('2001', 'CS101')['ok']
    with error('not_enrolled') as exc:
        courses.remove_course('2001', 'CS101')
    assert exc.value.code == 'not_enrolled'


def test_limit_24_and_overflow(svc):
    for i in range(7):
        svc.add_matakuliah(f'M{i}', f'MK {i}', 4, 'Senin', f'{i+8:02}:00', f'{i+9:02}:00')
    for i in range(6):
        svc.add_course('2001', f'M{i}')
    with error('exceed_sks') as exc:
        svc.add_course('2001', 'M6')
    assert exc.value.code == 'exceed_sks'
    assert svc.get_krs('2001')['total_sks'] == 24


def test_full_revision_lifecycle_and_history(courses):
    courses.add_course('2001', 'CS101')
    with error('invalid_transition') as exc:
        courses.approve_krs('2001', 'PA001')
    assert exc.value.code == 'invalid_transition'
    assert courses.submit_krs('2001')['status'] == 'submitted'
    with error('wrong_advisor') as exc:
        courses.reject_krs('2001', 'PA002', 'Perbaiki')
    assert exc.value.status_code == 403
    assert courses.reject_krs('2001', 'PA001', 'Ganti mata kuliah')['status'] == 'revision'
    assert courses.get_krs('2001')['revision_note'] == 'Ganti mata kuliah'
    courses.remove_course('2001', 'CS101')
    courses.add_course('2001', 'CS104')
    courses.submit_krs('2001')
    courses.approve_krs('2001', 'PA001')
    krs = courses.get_krs('2001')
    assert krs['dosen_pa_id'] == 'PA001'
    assert krs['revision_note'] is None
    assert [h['to_status'] for h in krs['history']] == ['submitted','revision','submitted','approved']
    assert all(h['changed_at'].endswith('Z') for h in krs['history'])


@pytest.mark.parametrize('state', ['submitted', 'approved'])
def test_locked_krs_cannot_be_edited_or_resubmitted(courses, state):
    courses.add_course('2001', 'CS101')
    courses.submit_krs('2001')
    if state == 'approved':
        courses.approve_krs('2001', 'PA001')
    for action in [lambda: courses.add_course('2001', 'CS104'),
                   lambda: courses.remove_course('2001', 'CS101'),
                   lambda: courses.submit_krs('2001')]:
        with pytest.raises(KRSException):
            action()
    assert courses.get_krs('2001')['status'] == state
    assert len(courses.get_krs('2001')['courses']) == 1


@pytest.mark.parametrize('source', list(KRSStatus))
@pytest.mark.parametrize('target', list(KRSStatus))
def test_all_state_transition_pairs(source, target):
    if target in ALLOWED_TRANSITIONS[source]:
        assert transition(source, target) == target
    else:
        with pytest.raises(ValueError):
            transition(source, target)


def test_empty_missing_unknown(courses):
    courses.create_krs('2001')
    assert not courses.validate_krs('2001')['passed']
    with pytest.raises(KRSException):
        courses.submit_krs('2001')
    with pytest.raises(KRSException):
        courses.add_course('missing', 'CS101')
    with pytest.raises(KRSException):
        courses.add_course('2001', 'missing')


@pytest.mark.parametrize('credits,day,start,end', [
    (0,'Senin','08:00','09:00'), (-3,'Senin','08:00','09:00'),
    (5,'Senin','08:00','09:00'), (True,'Senin','08:00','09:00'),
    (3,'Mon','08:00','09:00'), (3,'Senin','8:00','09:00'),
    (3,'Senin','25:00','26:00'), (3,'Senin','10:00','09:00'),
    (3,'Senin','08:00','08:00'), (3,'Senin','08:70','09:00')])
def test_invalid_course_input(svc, credits, day, start, end):
    with pytest.raises(KRSException):
        svc.add_matakuliah('BAD', 'Invalid', credits, day, start, end)
    assert svc.list_courses() == []


def test_cycle_and_foreign_keys(courses):
    with error('cyclic_prerequisite') as exc:
        courses.add_prerequisite('CS101', 'CS102')
    assert exc.value.code == 'cyclic_prerequisite'
    with courses._lock, pytest.raises(sqlite3.IntegrityError):
        courses.conn.execute("INSERT INTO krs_detail VALUES(999,'CS101')")


def test_chain_stops_at_first_failure():
    class MustNotRun(Validator):
        def check(self, context):
            raise AssertionError('Chain continued after failure')
    root = SKSValidator()
    root.set_next(MustNotRun())
    result = root.validate(ValidationContext([{'credits': 4}] * 7, {}))
    assert isinstance(result, ValidationResult) and not result.passed
    assert result.code == 'exceed_sks'


def test_semesters_are_isolated_and_data_persists(tmp_path):
    path = tmp_path / 'data.db'
    a = KRSService(path, 1)
    a.add_student('N1', 'Nama', 'P1')
    a.add_matakuliah('A', 'Mata Kuliah', 3, 'Senin', '08:00', '09:00')
    a.add_course('N1', 'A')
    a.close()
    b = KRSService(path, 2)
    b.add_course('N1', 'A')
    b.close()
    c = KRSService(path, 1)
    try:
        assert c.get_krs('N1')['total_sks'] == 3
        assert c.conn.execute('SELECT COUNT(*) FROM krs').fetchone()[0] == 2
    finally:
        c.close()


def test_concurrent_enrollment_cannot_exceed_24_across_connections(tmp_path):
    path = tmp_path / 'parallel.db'
    a, b = KRSService(path), KRSService(path)
    try:
        a.add_student('N1', 'Nama', 'P1')
        for i in range(8):
            a.add_matakuliah(f'M{i}', f'MK {i}', 4, 'Senin', f'{8+i:02}:00', f'{9+i:02}:00')
        for i in range(5):
            a.add_course('N1', f'M{i}')
        def enroll(pair):
            service, code = pair
            try:
                service.add_course('N1', code)
                return 'ok'
            except KRSException as exc:
                return exc.code
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(enroll, [(a, 'M5'), (b, 'M6')]))
        assert sorted(outcomes) == ['exceed_sks', 'ok']
        assert a.get_krs('N1')['total_sks'] == 24
    finally:
        a.close()
        b.close()


def test_grade_update_requires_revision(courses):
    courses.set_grade('2001','CS101','C',1)
    courses.add_course('2001','CS102')
    courses.submit_krs('2001')
    with error('grade_locked') as exc:
        courses.set_grade('2001','CS101','E',1)
    assert exc.value.code == 'grade_locked'
    courses.reject_krs('2001','PA001','Koreksi nilai')
    courses.set_grade('2001','CS101','E',1)
    assert not courses.validate_krs('2001')['passed']
    with pytest.raises(KRSException):
        courses.submit_krs('2001')


def test_status_and_history_roll_back_together(courses):
    courses.add_course('2001', 'CS101')
    courses.conn.execute("""CREATE TRIGGER fail_history BEFORE INSERT ON krs_history
        BEGIN SELECT RAISE(ABORT, 'simulated disk/write failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        courses.submit_krs('2001')
    result = courses.get_krs('2001')
    assert result['status'] == 'draft'
    assert result['history'] == []
    assert result['total_sks'] == 3
