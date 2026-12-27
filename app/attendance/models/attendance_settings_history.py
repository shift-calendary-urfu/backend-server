from datetime import datetime, date as dt

from sqlalchemy import (
    Integer,
    String,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    CheckConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

#==============
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.users.model import User
#=============

class AttendanceSettingsHistory(Base):
    __tablename__ = "attendance_settings_history"

    __table_args__ = (
        CheckConstraint(
            "action IN ('created', 'updated', 'deleted')",
            name="ck_attendance_settings_history_action",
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

    override_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "attendance_settings_overrides.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    actor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    actor: Mapped["User"] = relationship(
        "User",
        foreign_keys=[actor_id],
    )
    date: Mapped[dt | None] = mapped_column(
        Date,
        nullable=True,
    )

    action: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    old_qr_enabled: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    new_qr_enabled: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    old_manual_enabled: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    new_manual_enabled: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )