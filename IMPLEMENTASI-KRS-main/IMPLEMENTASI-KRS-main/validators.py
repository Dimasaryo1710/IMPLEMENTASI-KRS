"""Chain of Responsibility: stop at the first failed business rule."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class ValidationResult:
    passed: bool
    message: str
    code: str = 'ok'
    details: dict = field(default_factory=dict)

    def to_dict(self):
        return {'passed': self.passed, 'message': self.message,
                'code': self.code, 'details': self.details}


@dataclass
class ValidationContext:
    courses: list[dict]
    missing_prerequisites: dict[str, list[dict]]


class Validator(ABC):
    def __init__(self):
        self.next: Optional['Validator'] = None

    def set_next(self, validator: 'Validator') -> 'Validator':
        self.next = validator
        return validator

    def validate(self, context: ValidationContext) -> ValidationResult:
        result = self.check(context)
        if not result.passed or self.next is None:
            return result
        return self.next.validate(context)

    @abstractmethod
    def check(self, context: ValidationContext) -> ValidationResult:
        raise NotImplementedError


class SKSValidator(Validator):
    def check(self, context):
        total = sum(c['credits'] for c in context.courses)
        if total > 24:
            return ValidationResult(False, f'Total SKS {total} melebihi batas 24.',
                                    'exceed_sks', {'total_sks': total, 'limit': 24})
        return ValidationResult(True, 'Batas SKS terpenuhi.')


class PrerequisiteValidator(Validator):
    def check(self, context):
        for course in context.courses:
            missing = context.missing_prerequisites.get(course['code'], [])
            if missing:
                names = ', '.join(p['name'] for p in missing)
                return ValidationResult(False, f'Prasyarat tidak terpenuhi: {names}. '
                                        'Harus lulus minimal C pada semester sebelumnya.',
                                        'prereq_not_met', {'course': course['code'], 'missing': missing})
        return ValidationResult(True, 'Semua prasyarat terpenuhi.')


class ConflictValidator(Validator):
    def check(self, context):
        for i, a in enumerate(context.courses):
            for b in context.courses[i + 1:]:
                if a['code'] == b['code']:
                    continue  # handled explicitly by DuplicateValidator
                if (a['day'] == b['day'] and
                        a['start_time'] < b['end_time'] and
                        b['start_time'] < a['end_time']):
                    return ValidationResult(False, f'Jadwal bentrok: {a["name"]} dan {b["name"]} '
                                            f'pada hari {a["day"]}.', 'schedule_conflict',
                                            {'courses': [a['code'], b['code']]})
        return ValidationResult(True, 'Tidak ada jadwal bentrok.')


class DuplicateValidator(Validator):
    def check(self, context):
        seen = set()
        for course in context.courses:
            if course['code'] in seen:
                return ValidationResult(False, f'Mata kuliah {course["name"]} sudah diambil.',
                                        'already_enrolled', {'course': course['code']})
            seen.add(course['code'])
        return ValidationResult(True, 'KRS valid.')


def build_validation_chain() -> Validator:
    root = SKSValidator()
    root.set_next(PrerequisiteValidator()).set_next(ConflictValidator()).set_next(DuplicateValidator())
    return root
