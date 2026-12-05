from enum import Enum

from sqlalchemy import (
    Integer, 
    String, 
    Text, 
    DateTime, 
    Date, 
    ForeignKey, 
    func, 
    Time, 
    CheckConstraint, 
    Boolean
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime, time, date as dt_date

from app.attendance.types import AttendanceMethodType, AttendanceMethod

from app.core.database import Base


# === type checking for SQLAlchemy models ===
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.workplaces.model import Workplace
    from app.employees.model import Employee
    from app.attendance.models.attendance_correction_request import AttendanceCorrectionRequest
    from app.attendance.models.attendance_event import AttendanceEvent
# ===========================================

class Shift(Base):
    __tablename__ = "shifts"

    __table_args__ = (
        CheckConstraint(
            "status IN ('planned', 'completed', 'cancelled')",
            name="ck_shift_status",
        ),
        CheckConstraint(
            "actual_end_at IS NULL OR actual_start_at IS NOT NULL",
            name="ck_shift_actual_end_requires_start",
        ),
        CheckConstraint(
            "actual_end_at IS NULL OR actual_end_at >= actual_start_at",
            name="ck_shift_actual_time_order",
        ),
        CheckConstraint(
            "(actual_start_at IS NULL) = (check_in_method IS NULL)",
            name="ck_shift_check_in_method",
        ),
        CheckConstraint(
            "(actual_end_at IS NULL) = (check_out_method IS NULL)",
            name="ck_shift_check_out_method",
        ),
        CheckConstraint(
            "check_in_method IS NULL OR "
            "check_in_method IN ('qr', 'manual', 'manager')",
            name="ck_shift_check_in_method_values",
        ),
        CheckConstraint(
            "check_out_method IS NULL OR "
            "check_out_method IN ('qr', 'manual', 'manager')",
            name="ck_shift_check_out_method_values",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    workplace_id: Mapped[int] = mapped_column(
        ForeignKey("workplaces.id"),
        nullable=False,
        index=True,
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
        index=True,
    )

    date: Mapped[dt_date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )

    start_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    end_time: Mapped[time] = mapped_column(
        Time,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="planned",
        nullable=False,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
    )

    # Фактическое время
    actual_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    actual_end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Способы регистрации
    check_in_method: Mapped[AttendanceMethod | None] = mapped_column(
        AttendanceMethodType(),
        nullable=True,
    )

    check_out_method: Mapped[AttendanceMethod | None] = mapped_column(
        AttendanceMethodType(),
        nullable=True,
    )

    workplace: Mapped["Workplace"] = relationship(
        "Workplace",
        back_populates="shifts",
    )

    employee: Mapped["Employee"] = relationship(
        "Employee",
        back_populates="shifts",
    )
    attendance_correction_requests: Mapped[list["AttendanceCorrectionRequest"]] = relationship(
        "AttendanceCorrectionRequest",
        back_populates="shift",
    )

    attendance_events: Mapped[list["AttendanceEvent"]] = relationship(
        "AttendanceEvent",
        back_populates="shift",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )