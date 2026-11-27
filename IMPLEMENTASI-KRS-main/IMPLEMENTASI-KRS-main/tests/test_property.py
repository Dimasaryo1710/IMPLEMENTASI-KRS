from hypothesis import given, settings, strategies as st
from krs_service import KRSException, KRSService, DAYS


@settings(max_examples=1000, deadline=None, derandomize=True)
@given(st.lists(st.integers(min_value=1, max_value=4), min_size=0, max_size=60))
def test_total_sks_never_exceeds_limit(credits):
    service = KRSService(':memory:')
    try:
        service.add_student('P1', 'Property Test', 'PA1')
        service.create_krs('P1')
        expected = 0
        for i, sks in enumerate(credits):
            hour = i // len(DAYS)
            code = f'M{i}'
            service.add_matakuliah(code, code, sks, DAYS[i % len(DAYS)],
                                    f'{hour:02}:00', f'{hour+1:02}:00')
            before = service.get_krs('P1')
            if expected + sks <= 24:
                result = service.add_course('P1', code)
                expected += sks
                assert result['total_sks'] == expected
            else:
                try:
                    service.add_course('P1', code)
                except KRSException as exc:
                    assert exc.code == 'exceed_sks'
                else:
                    raise AssertionError('Enrollment over 24 SKS was accepted')
                assert service.get_krs('P1') == before
            after = service.get_krs('P1')
            assert after['total_sks'] == expected <= 24
            assert len({c['code'] for c in after['courses']}) == len(after['courses'])
    finally:
        service.close()
