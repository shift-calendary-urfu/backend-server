from datetime import date as dt, datetime

from sqlalchemy import (
    Integer,
    ForeignKey,
    Date,
    Boolean,
    DateTime,
    UniqueConstraint,
    CheckConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# === type checking for SQLAlchemy models ===
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.workplaces.model import Workplace
    
# ===========================================


class AttendanceSettingsOverride(Base):
    __tablename__ = "attendance_settings_overrides"

    __table_args__ = (
        UniqueConstraint(
            "workplace_id",
            "date",
            name="uq_attendance_settings_workplace_date",
        ),
        CheckConstraint(
            "qr_enabled OR manual_enabled",
            name="ck_attendance_settings_methods",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    workplace_id: Mapped[int] = mapped_column(
        ForeignKey("workplaces.id"),
        nullable=False,
        index=True,
    )

    date: Mapped[dt] = mapped_column(
        Date,
        nullable=False,
    )

    qr_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    manual_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    workplace: Mapped["Workplace"] = relationship(
        "Workplace",
        back_populates="attendance_settings_overrides",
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