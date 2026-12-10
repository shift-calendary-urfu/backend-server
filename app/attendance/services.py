from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import get_logger
from app.attendance.models.attendance_settings_override import AttendanceSettingsOverride
from app.workplaces.model import Workplace as Workplace
from app.exceptions import WorkplaceNotFoundException


logger = get_logger(__name__)


class AttendanceServices:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_attendance_settings(
        self,
        workplace_id: int,
        attendance_date: date,
    ) -> tuple[bool, bool]:
        logger.info(
            "Получение настроек отметок: workplace_id=%s, date=%s",
            workplace_id,
            attendance_date,
        )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            logger.warning(
                "Рабочая точка не найдена или неактивна: workplace_id=%s",
                workplace_id,
            )
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        override = await self.db.scalar(
            select(AttendanceSettingsOverride).where(
                AttendanceSettingsOverride.workplace_id == workplace_id,
                AttendanceSettingsOverride.date == attendance_date,
            )
        )

        if override is not None:
            logger.info(
                "Используются переопределённые настройки: "
                "workplace_id=%s, date=%s",
                workplace_id,
                attendance_date,
            )
            return override.qr_enabled, override.manual_enabled

        logger.info(
            "Используются настройки рабочей точки по умолчанию: "
            "workplace_id=%s",
            workplace_id,
        )

        return workplace.qr_enabled, workplace.manual_enabled