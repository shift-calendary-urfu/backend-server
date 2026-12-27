from datetime import datetime, date as dt
from typing import TYPE_CHECKING

from sqlalchemy import (
    Integer,
    ForeignKey,
    Text,
    DateTime,
    CheckConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

from app.attendance.types import (
    AttendanceType, 
    AttendanceMethod, 
    AttendanceAction,
    AttendanceTypeType,
    AttendanceMethodType,
    AttendanceActionType,
)

# ===============
if TYPE_CHECKING:
    from app.shifts.model import Shift
    from app.users.model import User
    from app.workplaces.model import Workplace
    from app.attendance.models.attendance_correction_request import AttendanceCorrectionRequest
# ===============

class AttendanceEvent(Base):
    __tablename__ = "attendance_events"

    __table_args__ = (
        CheckConstraint(
            "attendance_type IN ('check_in', 'check_out')",
            name="ck_attendance_event_type",
        ),
        CheckConstraint(
            "action IN ('registered', 'corrected')",
            name="ck_attendance_event_action",
        ),
        CheckConstraint(
            "method IN ('qr', 'manual', 'manager')",
            name="ck_attendance_event_method",
        ),
        CheckConstraint(
            "action != 'corrected' OR old_value IS NOT NULL",
            name="ck_attendance_event_old_value",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    shift_id: Mapped[int] = mapped_column(
        ForeignKey("shifts.id"),
        nullable=False,
        index=True,
    )

    attendance_type: Mapped[AttendanceType] = mapped_column(
        AttendanceTypeType(),
        nullable=False,
    )

    action: Mapped[AttendanceAction] = mapped_column(
        AttendanceActionType(),
        nullable=False,
    )

    old_value: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    new_value: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    method: Mapped[AttendanceMethod] = mapped_column(
        AttendanceMethodType(),
        nullable=False,
    )

    actor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    request_id: Mapped[int | None] = mapped_column(
        ForeignKey("attendance_correction_requests.id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    shift: Mapped["Shift"] = relationship(
        "Shift",
        back_populates="attendance_events",
    )

    actor: Mapped["User"] = relationship(
        "User",
        foreign_keys=[actor_id],
    )

    request: Mapped["AttendanceCorrectionRequest | None"] = relationship(
        "AttendanceCorrectionRequest",
        foreign_keys=[request_id],
    )

    @property
    def date(self) -> dt:
        return self.shift.date

    @property
    def workplace(self) -> 'Workplace':
        return self.shift.workplace