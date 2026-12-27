from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance.models.attendance_correction_request import AttendanceCorrectionRequest
from app.attendance.schemas import AttendanceCorrectionRequestCreate, AttendanceCorrectionRequestReview, AttendanceEventListResponse, AttendanceEventResponse, AttendanceManagerRegisterRequest, AttendanceQRResolveResponse, AttendanceQRResponse, AttendanceQRShiftResponse, AttendanceSettingsOverrideCreate, AttendanceSettingsOverrideUpdate
from app.core.logger import get_logger
from app.attendance.models.attendance_settings_override import AttendanceSettingsOverride
from app.core.utils import create_attendance_qr_token, verify_attendance_qr_token
from app.workplaces.model import Workplace
from app.exceptions import (
    AttendanceAccessDeniedException, 
    AttendanceAlreadyRegisteredException, 
    AttendanceCheckInNotRegisteredException,
    AttendanceCorrectionRequestAlreadyExistsException,
    AttendanceCorrectionRequestNotAvailableException,
    AttendanceCorrectionRequestNotFoundException, 
    AttendanceMethodNotAllowedException,
    AttendanceQRTokenInvalidException, 
    AttendanceSettingsOverrideAlreadyExistsException, 
    AttendanceSettingsOverrideNotFoundException, 
    AttendanceShiftNotAvailableException, 
    AttendanceTimeNotAllowedException, 
    EmployeeNotFoundException, 
    InvalidAttendanceSettingsException, 
    ShiftNotFoundException, 
    WorkplaceNotFoundException
)
from app.attendance.models.attendance_settings_history import AttendanceSettingsHistory
from app.attendance.models.attendance_event import AttendanceEvent
from app.attendance.types import AttendanceAction, AttendanceMethod, AttendanceRequestStatus, AttendanceType
from app.employees.model import Employee
from app.shifts.model import Shift

logger = get_logger(__name__)


class AttendanceServices:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _add_settings_history(
        self,
        workplace_id: int,
        actor_id: int,
        action: str,
        attendance_date: date | None,
        old_qr_enabled: bool | None,
        new_qr_enabled: bool | None,
        old_manual_enabled: bool | None,
        new_manual_enabled: bool | None,
        override_id: int | None = None,
    ) -> None:
        history = AttendanceSettingsHistory(
            workplace_id=workplace_id,
            override_id=override_id,
            actor_id=actor_id,
            date=attendance_date,
            action=action,
            old_qr_enabled=old_qr_enabled,
            new_qr_enabled=new_qr_enabled,
            old_manual_enabled=old_manual_enabled,
            new_manual_enabled=new_manual_enabled,
        )

        self.db.add(history)

        logger.info(
            "Добавлена запись истории настроек: "
            "workplace_id=%s, actor_id=%s, action=%s, date=%s",
            workplace_id,
            actor_id,
            action,
            attendance_date,
        )

    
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

    async def get_attendance_settings_overrides(
        self,
        workplace_id: int,
        date_from: date,
        date_to: date,
    ) -> list[AttendanceSettingsOverride]:
        """Получить индивидуальные настройки за период."""
        logger.info(
            "Получение индивидуальных настроек посещаемости: "
            "workplace_id=%s, date_from=%s, date_to=%s",
            workplace_id,
            date_from,
            date_to,
        )

        if date_from > date_to:
            raise InvalidAttendanceSettingsException(
                "Начальная дата периода не может быть позже конечной."
            )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active,
            )
        )
        if workplace is None:
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        result = await self.db.scalars(
            select(AttendanceSettingsOverride)
            .where(
                AttendanceSettingsOverride.workplace_id == workplace_id,
                AttendanceSettingsOverride.date >= date_from,
                AttendanceSettingsOverride.date <= date_to,
            )
            .order_by(AttendanceSettingsOverride.date)
        )

        return list(result.all())

    async def create_attendance_settings_override(
        self,
        workplace_id: int,
        actor_id: int,
        data: AttendanceSettingsOverrideCreate,
    ) -> AttendanceSettingsOverride:
        logger.info(
            "Создание настроек посещаемости: workplace_id=%s, date=%s",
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
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        existing_override = await self.db.scalar(
            select(AttendanceSettingsOverride).where(
                AttendanceSettingsOverride.workplace_id == workplace_id,
                AttendanceSettingsOverride.date == data.date,
            )
        )

        if existing_override is not None:
            raise AttendanceSettingsOverrideAlreadyExistsException("Attendance settings already exists")

        override = AttendanceSettingsOverride(
            workplace_id=workplace_id,
            date=data.date,
            qr_enabled=data.qr_enabled,
            manual_enabled=data.manual_enabled,
        )

        self.db.add(override)

        await self.db.flush()

        self._add_settings_history(
            workplace_id=workplace_id,
            override_id=override.id,
            actor_id=actor_id,
            action="created",
            attendance_date=override.date,
            old_qr_enabled=None,
            new_qr_enabled=override.qr_enabled,
            old_manual_enabled=None,
            new_manual_enabled=override.manual_enabled,
        )

        await self.db.commit()
        await self.db.refresh(override)

        logger.info(
            "Настройки посещаемости созданы: override_id=%s",
            override.id,
        )

        return override

    async def update_attendance_settings_override(
        self,
        workplace_id: int,
        override_id: int,
        actor_id: int,
        data: AttendanceSettingsOverrideUpdate,
    ) -> AttendanceSettingsOverride:
        logger.info(
            "Обновление настроек посещаемости: override_id=%s",
            override_id,
        )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        override = await self.db.scalar(
            select(AttendanceSettingsOverride).where(
                AttendanceSettingsOverride.id == override_id,
                AttendanceSettingsOverride.workplace_id == workplace_id,
            )
            .with_for_update()
        )

        if override is None:
            raise AttendanceSettingsOverrideNotFoundException("Attendance settings override not found exception")

        update_data = data.model_dump(exclude_unset=True)

        if not update_data or any(value is None for value in update_data.values()):
            raise InvalidAttendanceSettingsException("Invalid attendance settings exception")

        # Сохраняем старые значения
        old_qr_enabled = override.qr_enabled
        old_manual_enabled = override.manual_enabled

        # Определяем итоговые значения
        new_qr_enabled = update_data.get("qr_enabled", old_qr_enabled)
        new_manual_enabled = update_data.get("manual_enabled", old_manual_enabled)

        if not new_qr_enabled and not new_manual_enabled:
            raise InvalidAttendanceSettingsException("Invalid attendance settings exception")

        # Если значения не изменились, историю не создаём
        if (
            old_qr_enabled == new_qr_enabled
            and old_manual_enabled == new_manual_enabled
        ):
            logger.info(
                "Настройки не изменились: override_id=%s",
                override_id,
            )
            return override

        override.qr_enabled = new_qr_enabled
        override.manual_enabled = new_manual_enabled

        self._add_settings_history(
            workplace_id=workplace_id,
            override_id=override.id,
            actor_id=actor_id,
            action="updated",
            attendance_date=override.date,
            old_qr_enabled=old_qr_enabled,
            new_qr_enabled=new_qr_enabled,
            old_manual_enabled=old_manual_enabled,
            new_manual_enabled=new_manual_enabled,
        )

        await self.db.commit()
        await self.db.refresh(override)

        logger.info(
            "Настройки посещаемости обновлены: override_id=%s",
            override.id,
        )

        return override

    async def delete_attendance_settings_override(
        self,
        workplace_id: int,
        override_id: int,
        actor_id: int,
    ) -> None:
        logger.info(
            "Удаление настроек посещаемости: override_id=%s",
            override_id,
        )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        override = await self.db.scalar(
            select(AttendanceSettingsOverride).where(
                AttendanceSettingsOverride.id == override_id,
                AttendanceSettingsOverride.workplace_id == workplace_id,
            )
            .with_for_update()
        )

        if override is None:
            raise AttendanceSettingsOverrideNotFoundException("Attendance settings override not found exception")

        self._add_settings_history(
            workplace_id=workplace_id,
            override_id=override.id,
            actor_id=actor_id,
            action="deleted",
            attendance_date=override.date,
            old_qr_enabled=override.qr_enabled,
            new_qr_enabled=None,
            old_manual_enabled=override.manual_enabled,
            new_manual_enabled=None,
        )

        await self.db.flush()

        await self.db.delete(override)
        await self.db.commit()

        logger.info(
            "Настройки посещаемости удалены: override_id=%s",
            override_id,
        )

    async def get_attendance_settings_history(
        self,
        workplace_id: int,
        attendance_date: date | None = None,
    ) -> list[AttendanceSettingsHistory]:
        """
        Получить историю изменения настроек посещаемости рабочей точки.
        """
        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active,
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        query = (
            select(AttendanceSettingsHistory)
            .options(
                selectinload(AttendanceSettingsHistory.actor),
            )
            .where(
                AttendanceSettingsHistory.workplace_id == workplace_id,
            )
        )

        if attendance_date is not None:
            query = query.where(
                AttendanceSettingsHistory.date == attendance_date,
            )

        query = query.order_by(
            AttendanceSettingsHistory.created_at.desc(),
            AttendanceSettingsHistory.id.desc(),
        )

        result = await self.db.scalars(query)
        logger.info("Получена история настроек для workplace_id=%d на attendance_date=%s", workplace_id, attendance_date)
        return list(result.all())


    async def register_check_in(
        self,
        shift_id: int,
        user_id: int,
        method: AttendanceMethod,
        qr_token: str | None = None,
    ) -> Shift:
        """
        Зарегистрировать фактическое начало смены сотрудника.
        """
        logger.info(
            "Регистрация Check-in: shift_id=%s, user_id=%s, method=%s",
            shift_id,
            user_id,
            method,
        )

        # Получаем смену с блокировкой от параллельных изменений
        shift = await self.db.scalar(
            select(Shift)
            .where(Shift.id == shift_id)
            .with_for_update()
        )

        if shift is None:
            raise ShiftNotFoundException("Shift not found")

        if not shift.is_active or shift.status != "planned":
            raise AttendanceShiftNotAvailableException(
                "Shift is inactive or not planned"
            )

        # Проверяем сотрудника, которому принадлежит смена
        employee = await self.db.scalar(
            select(Employee).where(
                Employee.id == shift.employee_id,
                Employee.workplace_id == shift.workplace_id,
                Employee.is_active.is_(True),
            )
        )

        if employee is None:
            raise EmployeeNotFoundException("Employee not found or inactive")

        if employee.user_id != user_id:
            raise AttendanceAccessDeniedException(
                "User does not have access to this shift"
            )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == shift.workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException(
                "Workplace not found or inactive"
            )

        # Проверяем, что Check-in ещё не зарегистрирован
        if shift.actual_start_at is not None:
            raise AttendanceAlreadyRegisteredException(
                "Check-in already registered"
            )

        # Проверяем разрешённый способ отметки
        if method not in (AttendanceMethod.QR, AttendanceMethod.MANUAL):
            raise AttendanceMethodNotAllowedException(
                "This attendance method is not allowed"
            )

        # Проверяем QR-токен и принадлежность рабочей точке
        if method == AttendanceMethod.QR:
            if qr_token is None:
                raise AttendanceQRTokenInvalidException(
                    "QR token is required"
                )

            token_workplace_id = verify_attendance_qr_token(qr_token)

            if token_workplace_id != shift.workplace_id:
                raise AttendanceQRTokenInvalidException(
                    "QR token belongs to another workplace"
                )

        # Получаем настройки рабочей точки на дату смены
        qr_enabled, manual_enabled = await self.get_attendance_settings(
            workplace_id=shift.workplace_id,
            attendance_date=shift.date,
        )

        if method == AttendanceMethod.QR and not qr_enabled:
            raise AttendanceMethodNotAllowedException(
                "QR attendance is disabled"
            )

        if method == AttendanceMethod.MANUAL and not manual_enabled:
            raise AttendanceMethodNotAllowedException(
                "Manual attendance is disabled"
            )

        # Проверяем временное ограничение
        now = datetime.now().astimezone()

        planned_start = datetime.combine(
            shift.date,
            shift.start_time,
        ).replace(tzinfo=now.tzinfo)

        if now < planned_start - timedelta(minutes=30):
            raise AttendanceTimeNotAllowedException(
                "Check-in is allowed no earlier than 30 minutes before shift"
            )

        # Регистрируем фактическое начало смены
        shift.actual_start_at = now
        shift.check_in_method = method

        event = AttendanceEvent(
            shift_id=shift.id,
            attendance_type=AttendanceType.CHECK_IN,
            action=AttendanceAction.REGISTERED,
            old_value=None,
            new_value=now,
            method=method,
            actor_id=user_id,
            reason=None,
        )

        self.db.add(event)

        await self.db.commit()
        await self.db.refresh(shift)

        logger.info(
            "Check-in успешно зарегистрирован: shift_id=%s, user_id=%s",
            shift.id,
            user_id,
        )

        return shift


    async def register_check_out(
        self,
        shift_id: int,
        user_id: int,
        method: AttendanceMethod,
        qr_token: str | None = None,
    ) -> Shift:
        """
        Зарегистрировать фактическое окончание смены сотрудника.
        """
        logger.info(
            "Регистрация Check-out: shift_id=%s, user_id=%s, method=%s",
            shift_id,
            user_id,
            method,
        )

        # Получаем смену с блокировкой от параллельных изменений
        shift = await self.db.scalar(
            select(Shift)
            .where(Shift.id == shift_id)
            .with_for_update()
        )

        if shift is None:
            raise ShiftNotFoundException("Shift not found")

        if not shift.is_active:
            raise AttendanceShiftNotAvailableException(
                "Shift is inactive"
            )

        # Проверяем сотрудника, которому принадлежит смена
        employee = await self.db.scalar(
            select(Employee).where(
                Employee.id == shift.employee_id,
                Employee.workplace_id == shift.workplace_id,
                Employee.is_active.is_(True),
            )
        )

        if employee is None:
            raise EmployeeNotFoundException("Employee not found or inactive")

        if employee.user_id != user_id:
            raise AttendanceAccessDeniedException(
                "User does not have access to this shift"
            )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == shift.workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException(
                "Workplace not found or inactive"
            )

        # Проверяем, что Check-out ещё не зарегистрирован
        if shift.actual_end_at is not None:
            raise AttendanceAlreadyRegisteredException(
                "Check-out already registered"
            )

        if shift.status != "planned":
            raise AttendanceShiftNotAvailableException(
                "Shift is not planned"
            )

        # Проверяем наличие Check-in
        if shift.actual_start_at is None:
            raise AttendanceCheckInNotRegisteredException(
                "Check-in is not registered"
            )

        # Проверяем разрешённый способ отметки
        if method not in (AttendanceMethod.QR, AttendanceMethod.MANUAL):
            raise AttendanceMethodNotAllowedException(
                "This attendance method is not allowed"
            )

        # Проверяем QR-токен и принадлежность рабочей точке
        if method == AttendanceMethod.QR:
            if qr_token is None:
                raise AttendanceQRTokenInvalidException(
                    "QR token is required"
                )

            token_workplace_id = verify_attendance_qr_token(qr_token)

            if token_workplace_id != shift.workplace_id:
                raise AttendanceQRTokenInvalidException(
                    "QR token belongs to another workplace"
                )

        # Получаем настройки рабочей точки на дату смены
        qr_enabled, manual_enabled = await self.get_attendance_settings(
            workplace_id=shift.workplace_id,
            attendance_date=shift.date,
        )

        if method == AttendanceMethod.QR and not qr_enabled:
            raise AttendanceMethodNotAllowedException(
                "QR attendance is disabled"
            )

        if method == AttendanceMethod.MANUAL and not manual_enabled:
            raise AttendanceMethodNotAllowedException(
                "Manual attendance is disabled"
            )

        # Проверяем временное ограничение
        now = datetime.now().astimezone()

        planned_end = datetime.combine(
            shift.date,
            shift.end_time,
        ).replace(tzinfo=now.tzinfo)

        if now < shift.actual_start_at:
            raise AttendanceTimeNotAllowedException(
                "Check-out cannot be earlier than check-in"
            )

        if now < planned_end:
            raise AttendanceTimeNotAllowedException(
                "Check-out is allowed only after planned shift end"
            )

        # Регистрируем фактическое окончание смены
        shift.actual_end_at = now
        shift.check_out_method = method
        shift.status = "completed"

        event = AttendanceEvent(
            shift_id=shift.id,
            attendance_type=AttendanceType.CHECK_OUT,
            action=AttendanceAction.REGISTERED,
            old_value=None,
            new_value=now,
            method=method,
            actor_id=user_id,
            reason=None,
        )

        self.db.add(event)

        await self.db.commit()
        await self.db.refresh(shift)

        logger.info(
            "Check-out успешно зарегистрирован: shift_id=%s, user_id=%s",
            shift.id,
            user_id,
        )

        return shift


    async def register_or_correct_attendance(
        self,
        shift_id: int,
        user_id: int,
        data: AttendanceManagerRegisterRequest,
    ) -> Shift:
        """Зарегистрировать или скорректировать отметку сотрудника."""

        logger.info(
            "Административная отметка: shift_id=%s, user_id=%s, type=%s",
            shift_id,
            user_id,
            data.attendance_type,
        )

        result = await self.db.execute(
            select(Shift)
            .where(
                Shift.id == shift_id,
                Shift.is_active.is_(True),
            )
            .with_for_update()
        )
        shift = result.scalar_one_or_none()

        if not shift:
            raise ShiftNotFoundException("Shift not found")

        if shift.status == "cancelled":
            raise AttendanceShiftNotAvailableException(
                "Cannot register attendance for a cancelled shift"
            )

        employee_result = await self.db.execute(
            select(Employee).where(
                Employee.id == shift.employee_id,
                Employee.workplace_id == shift.workplace_id,
            )
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise EmployeeNotFoundException("Employee not found")

        workplace_result = await self.db.execute(
            select(Workplace).where(
                Workplace.id == shift.workplace_id,
                Workplace.is_active.is_(True),
            )
        )
        workplace = workplace_result.scalar_one_or_none()

        if not workplace:
            raise WorkplaceNotFoundException(
                "Workplace not found or inactive"
            )

        is_owner = workplace.owner_id == user_id

        is_admin = await self.db.scalar(
            select(Employee.id).where(
                Employee.workplace_id == shift.workplace_id,
                Employee.user_id == user_id,
                Employee.role == "admin",
                Employee.is_active.is_(True),
            )
        )

        if not is_owner and not is_admin:
            raise AttendanceAccessDeniedException(
                "User does not have access to this shift"
            )

        if data.attendance_type == AttendanceType.CHECK_IN:
            old_value = shift.actual_start_at

            if (
                shift.actual_end_at is not None
                and data.actual_at > shift.actual_end_at
            ):
                raise AttendanceTimeNotAllowedException(
                    "Check-in cannot be later than the registered check-out"
                )

            shift.actual_start_at = data.actual_at
            shift.check_in_method = AttendanceMethod.MANAGER

        else:
            if shift.actual_start_at is None:
                raise AttendanceCheckInNotRegisteredException(
                    "Check-in is not registered"
                )

            old_value = shift.actual_end_at

            if data.actual_at < shift.actual_start_at:
                raise AttendanceTimeNotAllowedException(
                    "Check-out cannot be earlier than check-in"
                )

            shift.actual_end_at = data.actual_at
            shift.check_out_method = AttendanceMethod.MANAGER
            shift.status = "completed"

        action = (
            AttendanceAction.CORRECTED
            if old_value is not None
            else AttendanceAction.REGISTERED
        )

        event = AttendanceEvent(
            shift_id=shift.id,
            attendance_type=data.attendance_type,
            action=action,
            old_value=old_value,
            new_value=data.actual_at,
            method=AttendanceMethod.MANAGER,
            actor_id=user_id,
            reason=data.reason,
        )

        self.db.add(event)

        await self.db.commit()
        await self.db.refresh(shift)

        logger.info(
            "Административная отметка сохранена: shift_id=%s, action=%s",
            shift_id,
            action,
        )

        return shift

    async def create_correction_request(
        self,
        user_id: int,
        data: AttendanceCorrectionRequestCreate,
    ) -> AttendanceCorrectionRequest:
        """Создать запрос на корректировку фактического времени смены."""
        logger.info(
            "Создание запроса на корректировку: shift_id=%s, user_id=%s",
            data.shift_id,
            user_id,
        )

        result = await self.db.execute(
            select(Shift)
            .where(
                Shift.id == data.shift_id,
                Shift.is_active.is_(True),
            )
            .with_for_update()
        )
        shift = result.scalar_one_or_none()

        if not shift:
            raise ShiftNotFoundException("Shift not found")

        if shift.status == "cancelled":
            raise AttendanceShiftNotAvailableException(
                "Cannot register attendance for a cancelled shift"
            )

        employee_result = await self.db.execute(
            select(Employee).where(
                Employee.id == shift.employee_id,
                Employee.workplace_id == shift.workplace_id,
                Employee.user_id == user_id,
                Employee.is_active.is_(True),
            )
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise AttendanceAccessDeniedException(
                "User does not have access to this shift"
            )

        pending_request = await self.db.scalar(
            select(AttendanceCorrectionRequest.id).where(
                AttendanceCorrectionRequest.shift_id == shift.id,
                AttendanceCorrectionRequest.status
                == AttendanceRequestStatus.PENDING,
            )
        )

        if pending_request:
            raise AttendanceCorrectionRequestAlreadyExistsException(
                "Attendance correction request already exists"
            )

        if data.attendance_type == AttendanceType.CHECK_IN:
            if (
                shift.actual_end_at is not None
                and data.requested_at > shift.actual_end_at
            ):
                raise AttendanceTimeNotAllowedException(
                    "Check-in cannot be later than the registered check-out"
                )

        else:
            if shift.actual_start_at is None:
                raise AttendanceCheckInNotRegisteredException(
                    "Check-in is not registered"
                )

            if data.requested_at < shift.actual_start_at:
                raise AttendanceTimeNotAllowedException(
                    "Check-out cannot be earlier than check-in"
                )

        correction_request = AttendanceCorrectionRequest(
            shift_id=shift.id,
            attendance_type=data.attendance_type,
            requested_at=data.requested_at,
            reason=data.reason,
            status=AttendanceRequestStatus.PENDING,
        )

        self.db.add(correction_request)
        await self.db.commit()
        result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .where(AttendanceCorrectionRequest.id == correction_request.id)
            .options(
                selectinload(AttendanceCorrectionRequest.reviewed_by),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.workplace),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.employee).selectinload(Employee.user),
            )
        )

        correction_request = result.scalar_one()

        logger.info(
            "Создан запрос на корректировку: request_id=%s, shift_id=%s",
            correction_request.id,
            shift.id,
        )

        return correction_request


    
    async def get_my_correction_requests(
        self,
        user_id: int,
        workplace_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[AttendanceCorrectionRequest], int]:
        """Получить запросы на корректировку своих смен."""
        logger.info(
            "Получение запросов на корректировку: "
            "user_id=%s, workplace_id=%s, limit=%s, offset=%s",
            user_id,
            workplace_id,
            limit,
            offset,
        )

        conditions = [
            Employee.user_id == user_id,
        ]

        if workplace_id is not None:
            conditions.append(
                Shift.workplace_id == workplace_id,
            )

        total = await self.db.scalar(
            select(func.count(AttendanceCorrectionRequest.id))
            .join(
                Shift,
                AttendanceCorrectionRequest.shift_id == Shift.id,
            )
            .join(
                Employee,
                Shift.employee_id == Employee.id,
            )
            .where(*conditions)
        )

        result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .join(
                Shift,
                AttendanceCorrectionRequest.shift_id == Shift.id,
            )
            .join(
                Employee,
                Shift.employee_id == Employee.id,
            )
            .options(
                selectinload(AttendanceCorrectionRequest.reviewed_by),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.workplace),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.employee).selectinload(Employee.user),
            )
            .where(*conditions)
            .order_by(
                AttendanceCorrectionRequest.created_at.desc(),
                AttendanceCorrectionRequest.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        requests = list(result.scalars().all())

        logger.info(
            "Получены запросы на корректировку: "
            "user_id=%s, workplace_id=%s, count=%s, total=%s",
            user_id,
            workplace_id,
            len(requests),
            total,
        )

        return requests, total or 0



    async def cancel_correction_request(
        self,
        request_id: int,
        user_id: int,
    ) -> AttendanceCorrectionRequest:
        """Отменить собственный запрос на корректировку."""
        logger.info(
            "Отмена запроса на корректировку: request_id=%s, user_id=%s",
            request_id,
            user_id,
        )

        result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .join(
                Shift,
                AttendanceCorrectionRequest.shift_id == Shift.id,
            )
            .join(
                Employee,
                Shift.employee_id == Employee.id,
            )
            .where(
                AttendanceCorrectionRequest.id == request_id,
                Employee.user_id == user_id,
            )
            .options(
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.workplace),
            )
            .with_for_update(of=AttendanceCorrectionRequest)
        )
        correction_request = result.scalar_one_or_none()

        if not correction_request:
            raise AttendanceCorrectionRequestNotFoundException(
                "Attendance correction request not found"
            )

        if correction_request.status != AttendanceRequestStatus.PENDING:
            raise AttendanceCorrectionRequestNotAvailableException(
                "Only pending requests can be cancelled"
            )

        correction_request.status = AttendanceRequestStatus.CANCELLED

        await self.db.commit()
        result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .where(AttendanceCorrectionRequest.id == request_id)
            .options(
                selectinload(AttendanceCorrectionRequest.reviewed_by),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.workplace),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.employee).selectinload(Employee.user),
            )
        )

        correction_request = result.scalar_one()

        logger.info(
            "Запрос на корректировку отменён: request_id=%s",
            correction_request.id,
        )

        return correction_request


    async def get_workplace_correction_requests(
        self,
        workplace_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[AttendanceCorrectionRequest], int]:
        """Получить запросы на корректировку по рабочей точке."""
        logger.info(
            "Получение запросов на корректировку: workplace_id=%s, limit=%s, offset=%s",
            workplace_id,
            limit,
            offset,
        )

        total = await self.db.scalar(
            select(func.count(AttendanceCorrectionRequest.id))
            .join(
                Shift,
                AttendanceCorrectionRequest.shift_id == Shift.id,
            )
            .where(
                Shift.workplace_id == workplace_id,
            )
        )

        result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .join(
                Shift,
                AttendanceCorrectionRequest.shift_id == Shift.id,
            )
            .options(
                selectinload(AttendanceCorrectionRequest.reviewed_by),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.workplace),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.employee).selectinload(Employee.user),
            )
            .where(
                Shift.workplace_id == workplace_id,
            )
            .order_by(
                AttendanceCorrectionRequest.created_at.desc(),
                AttendanceCorrectionRequest.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        requests = list(result.scalars().all())

        logger.info(
            "Получены запросы на корректировку: workplace_id=%s, count=%s, total=%s",
            workplace_id,
            len(requests),
            total,
        )

        return requests, total or 0

    async def review_correction_request(
        self,
        request_id: int,
        workplace_id: int,
        user_id: int,
        data: AttendanceCorrectionRequestReview,
    ) -> AttendanceCorrectionRequest:
        """Рассмотреть запрос на корректировку фактического времени смены."""
        logger.info(
            "Рассмотрение запроса: request_id=%s, user_id=%s, status=%s",
            request_id,
            user_id,
            data.status,
        )

        # Сначала получаем идентификатор смены.
        correction_request = await self.db.get(
            AttendanceCorrectionRequest,
            request_id,
        )

        if not correction_request:
            raise AttendanceCorrectionRequestNotFoundException(
                "Attendance correction request not found"
            )

        # Блокируем смену.
        shift_result = await self.db.execute(
            select(Shift)
            .where(
                Shift.id == correction_request.shift_id,
                Shift.workplace_id == workplace_id,
                Shift.is_active.is_(True),
            )
            .with_for_update()
        )
        shift = shift_result.scalar_one_or_none()

        if not shift:
            raise AttendanceCorrectionRequestNotFoundException(
                "Attendance correction request not found"
            )

        # Блокируем запрос и повторно проверяем его статус.
        request_result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .where(
                AttendanceCorrectionRequest.id == request_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        correction_request = request_result.scalar_one_or_none()

        if (
            not correction_request
            or correction_request.status != AttendanceRequestStatus.PENDING
        ):
            raise AttendanceCorrectionRequestNotAvailableException(
                "Only pending requests can be reviewed"
            )

        reviewed_at = datetime.now().astimezone()

        if data.status == "rejected":
            correction_request.status = AttendanceRequestStatus.REJECTED
            correction_request.rejection_reason = data.rejection_reason

        else:
            if shift.status == "cancelled":
                raise AttendanceShiftNotAvailableException(
                    "Cannot approve a request for a cancelled shift"
                )

            if data.status != "approved":
                raise AttendanceCorrectionRequestNotAvailableException(
                    "Invalid correction request status"
                )

            if correction_request.attendance_type == AttendanceType.CHECK_IN:
                old_value = shift.actual_start_at

                if (
                    shift.actual_end_at is not None
                    and correction_request.requested_at > shift.actual_end_at
                ):
                    raise AttendanceTimeNotAllowedException(
                        "Check-in time cannot be later than check-out time"
                    )

                shift.actual_start_at = correction_request.requested_at
                shift.check_in_method = AttendanceMethod.MANAGER

            else:
                if shift.actual_start_at is None:
                    raise AttendanceCheckInNotRegisteredException(
                        "Check-in must be registered before check-out"
                    )

                old_value = shift.actual_end_at

                if correction_request.requested_at < shift.actual_start_at:
                    raise AttendanceTimeNotAllowedException(
                        "Check-out time cannot be earlier than check-in time"
                    )

                shift.actual_end_at = correction_request.requested_at
                shift.check_out_method = AttendanceMethod.MANAGER
                shift.status = "completed"

            action = (
                AttendanceAction.CORRECTED
                if old_value is not None
                else AttendanceAction.REGISTERED
            )

            event = AttendanceEvent(
                shift_id=shift.id,
                attendance_type=correction_request.attendance_type,
                action=action,
                old_value=old_value,
                new_value=correction_request.requested_at,
                method=AttendanceMethod.MANAGER,
                actor_id=user_id,
                reason=correction_request.reason,
                request_id=correction_request.id,
            )
            self.db.add(event)

            correction_request.status = AttendanceRequestStatus.APPROVED
            correction_request.rejection_reason = None

        correction_request.reviewed_by_id = user_id
        correction_request.reviewed_at = reviewed_at

        await self.db.commit()

        result = await self.db.execute(
            select(AttendanceCorrectionRequest)
            .where(AttendanceCorrectionRequest.id == correction_request.id)
            .options(
                selectinload(AttendanceCorrectionRequest.reviewed_by),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.workplace),
                selectinload(
                    AttendanceCorrectionRequest.shift
                ).selectinload(Shift.employee).selectinload(Employee.user),
            )
        )

        correction_request = result.scalar_one()

        logger.info(
            "Запрос рассмотрен: request_id=%s, status=%s, user_id=%s",
            correction_request.id,
            correction_request.status,
            user_id,
        )

        return correction_request
    
    async def get_my_attendance_events(
        self,
        user_id: int,
        workplace_id: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> AttendanceEventListResponse:
        """Получить историю событий посещаемости сотрудника."""

        logger.info(
            "Получение истории посещаемости: "
            "user_id=%s, workplace_id=%s, limit=%s, offset=%s",
            user_id,
            workplace_id,
            limit,
            offset,
        )

        conditions = [
            Employee.user_id == user_id,
        ]

        if workplace_id is not None:
            conditions.append(
                Shift.workplace_id == workplace_id,
            )

        base_query = (
            select(AttendanceEvent)
            .join(Shift, AttendanceEvent.shift_id == Shift.id)
            .join(Employee, Shift.employee_id == Employee.id)
            .where(*conditions)
        )

        count_result = await self.db.execute(
            select(func.count(AttendanceEvent.id))
            .select_from(AttendanceEvent)
            .join(Shift, AttendanceEvent.shift_id == Shift.id)
            .join(Employee, Shift.employee_id == Employee.id)
            .where(*conditions)
        )

        total = count_result.scalar_one()

        result = await self.db.execute(
            base_query
            .options(
                selectinload(AttendanceEvent.actor),
                selectinload(AttendanceEvent.shift)
                    .selectinload(Shift.workplace),
                selectinload(AttendanceEvent.shift)
                    .selectinload(Shift.employee)
                    .selectinload(Employee.user),
            )
            .order_by(
                AttendanceEvent.created_at.desc(),
                AttendanceEvent.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        events = result.scalars().all()

        logger.info(
            "Получена история посещаемости: "
            "user_id=%s, workplace_id=%s, count=%s, total=%s",
            user_id,
            workplace_id,
            len(events),
            total,
        )

        return AttendanceEventListResponse(
            items=[
                AttendanceEventResponse.model_validate(event)
                for event in events
            ],
            total=total,
            limit=limit,
            offset=offset,
        )


    async def get_workplace_attendance_events(
        self,
        workplace_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> AttendanceEventListResponse:
        """Получить историю событий посещаемости рабочей точки."""

        logger.info(
            "Получение истории посещаемости рабочей точки: "
            "workplace_id=%s, limit=%s, offset=%s",
            workplace_id,
            limit,
            offset,
        )

        base_query = (
            select(AttendanceEvent)
            .join(Shift, AttendanceEvent.shift_id == Shift.id)
            .where(Shift.workplace_id == workplace_id)
        )

        count_result = await self.db.execute(
            select(func.count(AttendanceEvent.id))
            .select_from(AttendanceEvent)
            .join(Shift, AttendanceEvent.shift_id == Shift.id)
            .where(Shift.workplace_id == workplace_id)
        )
        total = count_result.scalar_one()

        result = await self.db.execute(
            base_query
            .options(
                selectinload(AttendanceEvent.actor),
                selectinload(AttendanceEvent.shift)
                    .selectinload(Shift.workplace),
                selectinload(AttendanceEvent.shift)
                    .selectinload(Shift.employee)
                    .selectinload(Employee.user),
            )
            .order_by(
                AttendanceEvent.created_at.desc(),
                AttendanceEvent.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        events = result.scalars().all()

        return AttendanceEventListResponse(
            items=[
                AttendanceEventResponse.model_validate(event)
                for event in events
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_workplace_qr_token(
        self,
        workplace_id: int,
    ) -> AttendanceQRResponse:
        """Создать QR-токен для рабочей точки."""

        logger.info(
            "Генерация QR-токена: workplace_id=%s",
            workplace_id,
        )

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        token, expires_at = create_attendance_qr_token(workplace_id)

        logger.info(
            "QR-токен создан: workplace_id=%s, expires_at=%s",
            workplace_id,
            expires_at,
        )

        return AttendanceQRResponse(
            token=token,
            expires_at=expires_at,
        )


    async def resolve_attendance_qr(
        self,
        token: str,
        user_id: int,
    ) -> AttendanceQRResolveResponse:
        """Найти смены сотрудника после сканирования QR-кода."""

        logger.info(
            "Обработка QR-сканирования: user_id=%s",
            user_id,
        )

        workplace_id = verify_attendance_qr_token(token)

        workplace = await self.db.scalar(
            select(Workplace).where(
                Workplace.id == workplace_id,
                Workplace.is_active.is_(True),
            )
        )

        if workplace is None:
            raise WorkplaceNotFoundException("Workplace not found or inactive")

        today = date.today()

        result = await self.db.execute(
            select(Shift)
            .join(Employee, Employee.id == Shift.employee_id)
            .where(
                Employee.user_id == user_id,
                Employee.workplace_id == workplace_id,
                Employee.is_active.is_(True),
                Shift.workplace_id == workplace_id,
                Shift.date == today,
                Shift.is_active.is_(True),
            )
            .order_by(Shift.start_time)
        )

        shifts = result.scalars().all()

        qr_enabled, _ = await self.get_attendance_settings(
            workplace_id=workplace_id,
            attendance_date=today,
        )

        now = datetime.now().astimezone()

        shift_responses = []

        for shift in shifts:
            available_action = None

            if qr_enabled and shift.status == "planned":
                planned_start = datetime.combine(
                    shift.date,
                    shift.start_time,
                ).replace(tzinfo=now.tzinfo)

                planned_end = datetime.combine(
                    shift.date,
                    shift.end_time,
                ).replace(tzinfo=now.tzinfo)

                if shift.actual_start_at is None:
                    if now >= planned_start - timedelta(minutes=30):
                        available_action = "check_in"

                elif shift.actual_end_at is None:
                    if (
                        now >= planned_end
                        and now >= shift.actual_start_at
                    ):
                        available_action = "check_out"

            shift_responses.append(
                AttendanceQRShiftResponse(
                    id=shift.id,
                    date=shift.date,
                    start_time=shift.start_time,
                    end_time=shift.end_time,
                    actual_start_at=shift.actual_start_at,
                    actual_end_at=shift.actual_end_at,
                    available_action=available_action,
                )
            )

        logger.info(
            "QR-сканирование обработано: user_id=%s, "
            "workplace_id=%s, shifts_count=%s",
            user_id,
            workplace_id,
            len(shift_responses),
        )

        return AttendanceQRResolveResponse(
            workplace_id=workplace_id,
            shifts=shift_responses,
        )