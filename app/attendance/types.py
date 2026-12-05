from enum import Enum

from sqlalchemy import String
from sqlalchemy.types import TypeDecorator


class AttendanceMethod(str, Enum):
    QR = "qr"
    MANUAL = "manual"
    MANAGER = "manager"


class AttendanceType(str, Enum):
    CHECK_IN = "check_in"
    CHECK_OUT = "check_out"


class AttendanceRequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"

class AttendanceAction(str, Enum):
    REGISTERED = "registered"
    CORRECTED = "corrected"


class AttendanceMethodType(TypeDecorator[AttendanceMethod]):
    impl = String(20)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None

        if not isinstance(value, AttendanceMethod):
            raise ValueError("Недопустимый способ отметки")

        return value.value

    def process_result_value(self, value, dialect):
        if value is None:
            return None

        return AttendanceMethod(value)


class AttendanceTypeType(TypeDecorator[AttendanceType]):
    impl = String(20)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if not isinstance(value, AttendanceType):
            raise ValueError("Недопустимый тип отметки")
        return value.value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return AttendanceType(value)


class AttendanceRequestStatusType(TypeDecorator[AttendanceRequestStatus]):
    impl = String(20)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if not isinstance(value, AttendanceRequestStatus):
            raise ValueError("Недопустимый статус запроса")
        return value.value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return AttendanceRequestStatus(value)


class AttendanceActionType(TypeDecorator[AttendanceAction]):
    impl = String(20)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None

        if not isinstance(value, AttendanceAction):
            raise ValueError("Недопустимый тип действия")

        return value.value

    def process_result_value(self, value, dialect):
        if value is None:
            return None

        return AttendanceAction(value)