from enum import Enum


class KRSStatus(str, Enum):
    DRAFT = 'draft'
    SUBMITTED = 'submitted'
    APPROVED = 'approved'
    REVISION = 'revision'


ALLOWED_TRANSITIONS = {
    KRSStatus.DRAFT: {KRSStatus.SUBMITTED},
    KRSStatus.SUBMITTED: {KRSStatus.APPROVED, KRSStatus.REVISION},
    KRSStatus.REVISION: {KRSStatus.SUBMITTED},
    KRSStatus.APPROVED: set(),
}


def transition(current: KRSStatus, target: KRSStatus) -> KRSStatus:
    if target not in ALLOWED_TRANSITIONS[current]:
        raise ValueError(f'Perubahan status {current.value} → {target.value} tidak diizinkan.')
    return target
