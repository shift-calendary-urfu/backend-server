from datetime import datetime

from sqlalchemy import (
    Integer,
    ForeignKey,
    String,
    Text,
    DateTime,
    CheckConstraint,
    Index,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

from app.attendance.types import (
    AttendanceType, 
    AttendanceRequestStatus,
    AttendanceTypeType,
    AttendanceRequestStatusType,
)

# === type checking for SQLAlchemy models ===
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.users.model import User
    from app.shifts.model import Shift
    
# ===========================================


class AttendanceCorrectionRequest(Base):
    __tablename__ = "attendance_correction_requests"

    __table_args__ = (
        CheckConstraint(
            "attendance_type IN ('check_in', 'check_out')",
            name="ck_attendance_request_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')",
            name="ck_attendance_request_status",
        ),
        CheckConstraint(
            "(status = 'rejected' AND rejection_reason IS NOT NULL) "
            "OR (status != 'rejected' AND rejection_reason IS NULL)",
            name="ck_attendance_request_rejection_reason",
        ),
        Index(
            "uq_attendance_request_pending_shift",
            "shift_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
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

    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[AttendanceRequestStatus] = mapped_column(
        AttendanceRequestStatusType(),
        nullable=False,
        default=AttendanceRequestStatus.PENDING,
        server_default=AttendanceRequestStatus.PENDING.value,
    )

    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rejection_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    shift: Mapped["Shift"] = relationship(
        "Shift",
        back_populates="attendance_correction_requests",
    )

    reviewed_by: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[reviewed_by_id],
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