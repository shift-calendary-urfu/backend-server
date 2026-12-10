from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance.schemas import AttendanceSettingsOverrideCreate, AttendanceSettingsOverrideUpdate
from app.core.logger import get_logger
from app.attendance.models.attendance_settings_override import AttendanceSettingsOverride
from app.workplaces.model import Workplace
from app.exceptions import AttendanceSettingsOverrideAlreadyExistsException, AttendanceSettingsOverrideNotFoundException, InvalidAttendanceSettingsException, WorkplaceNotFoundException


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

    async def create_attendance_settings_override(
    self,
    workplace_id: int,
    data: AttendanceSettingsOverrideCreate,
) -> AttendanceSettingsOverride:
        logger.info(
            "Создание переопределения настроек: workplace_id=%s, date=%s",
            workplace_id,
            data.date,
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

        existing_override = await self.db.scalar(
            select(AttendanceSettingsOverride).where(
                AttendanceSettingsOverride.workplace_id == workplace_id,
                AttendanceSettingsOverride.date == data.date,
            )
        )

        if existing_override is not None:
            logger.warning(
                "Переопределение настроек уже существует: "
                "workplace_id=%s, date=%s",
                workplace_id,
                data.date,
            )
            raise AttendanceSettingsOverrideAlreadyExistsException("Overriding settings already exists")

        override = AttendanceSettingsOverride(
            workplace_id=workplace_id,
            date=data.date,
            qr_enabled=data.qr_enabled,
            manual_enabled=data.manual_enabled,
        )

        self.db.add(override)
        await self.db.commit()
        await self.db.refresh(override)

        logger.info(
            "Переопределение настроек успешно создано: id=%s, workplace_id=%s",
            override.id,
            workplace_id,
        )

        return override

    async def update_attendance_settings_override(
        self,
        workplace_id: int,
        override_id: int,
        data: AttendanceSettingsOverrideUpdate,
    ) -> AttendanceSettingsOverride:
        logger.info(
            "Обновление переопределения настроек: "
            "workplace_id=%s, override_id=%s",
            workplace_id,
            override_id,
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
                AttendanceSettingsOverride.id == override_id,
                AttendanceSettingsOverride.workplace_id == workplace_id,
            )
        )

        if override is None:
            logger.warning(
                "Переопределение настроек не найдено: override_id=%s",
                override_id,
            )
            raise AttendanceSettingsOverrideNotFoundException("Overriding settings not found")

        update_data = data.model_dump(exclude_unset=True)

        if not update_data:
            raise InvalidAttendanceSettingsException("Invalid attendace settings")

        if any(value is None for value in update_data.values()):
            raise InvalidAttendanceSettingsException("Invalid attendace settings")

        qr_enabled = update_data.get("qr_enabled", override.qr_enabled)
        manual_enabled = update_data.get("manual_enabled", override.manual_enabled)

        if not qr_enabled and not manual_enabled:
            raise InvalidAttendanceSettingsException("Invalid attendace settings")

        for field, value in update_data.items():
            setattr(override, field, value)

        await self.db.commit()
        await self.db.refresh(override)

        logger.info(
            "Переопределение настроек обновлено: "
            "override_id=%s, workplace_id=%s",
            override_id,
            workplace_id,
        )

        return override