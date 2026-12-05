from enum import Enum

from sqlalchemy import String
from sqlalchemy.types import TypeDecorator


class AttendanceMethod(str, Enum):
    QR = "qr"
    MANUAL = "manual"
    MANAGER = "manager"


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