from datetime import date as dt

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_owner_or_admin
from app.exceptions import AttendanceSettingsOverrideAlreadyExistsException, AttendanceSettingsOverrideNotFoundException, InvalidAttendanceSettingsException, WorkplaceNotFoundException
from app.users.model import User as UserModel
from app.attendance.services import AttendanceServices
from app.attendance.schemas import (
    AttendanceSettingsOverrideCreate, 
    AttendanceSettingsOverrideResponse,
    AttendanceSettingsOverrideUpdate, 
    AttendanceSettingsResponse,
    AttendanceSettingsHistoryResponse,
)

router = APIRouter(
    prefix="/workplaces/{workplace_id}/attendance/settings",
    tags=["Attendance"],
)


@router.get(
    "",
    response_model=AttendanceSettingsResponse,
)
async def get_attendance_settings(
    workplace_id: int,
    attendance_date: dt = Query(alias="date"),
    _: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Получить настройки способов отметки посещаемости на указанную дату.
    Только администраторы или собственники может получит эти данные.
    """
    try:
        service = AttendanceServices(db)

        qr_enabled, manual_enabled = await service.get_attendance_settings(
            workplace_id=workplace_id,
            attendance_date=attendance_date,
        )

        return AttendanceSettingsResponse(
            workplace_id=workplace_id,
            date=attendance_date,
            qr_enabled=qr_enabled,
            manual_enabled=manual_enabled,
        )
    except WorkplaceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        )


@router.post(
        "", 
        response_model=AttendanceSettingsOverrideResponse,
        status_code=status.HTTP_201_CREATED)
async def create_attendance_settings_override(
    workplace_id: int,
    data: AttendanceSettingsOverrideCreate,
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Создать настройки посещаемости для конкретной даты.
    Только адмнины и владельцы могут создавать.
    """
    try:
        service = AttendanceServices(db)

        return await service.create_attendance_settings_override(
            workplace_id=workplace_id,
            actor_id=current_user.id,
            data=data,
        )
    except (WorkplaceNotFoundException, AttendanceSettingsOverrideAlreadyExistsException) as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        )

@router.put(
    "/{override_id}",
    response_model=AttendanceSettingsOverrideResponse,
)
async def update_attendance_settings_override(
    workplace_id: int,
    override_id: int,
    data: AttendanceSettingsOverrideUpdate,
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Обновить настройки посещаемости на конкретную дату.
    Только адмнины и владельцы могут обновлять.
    """
    try: 
        service = AttendanceServices(db)

        return await service.update_attendance_settings_override(
            workplace_id=workplace_id,
            override_id=override_id,
            actor_id=current_user.id,
            data=data,
        )
    except (WorkplaceNotFoundException, 
            AttendanceSettingsOverrideAlreadyExistsException,
            InvalidAttendanceSettingsException) as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        ) 


@router.delete(
    "/{override_id}",
)
async def delete_attendance_settings_override(
    workplace_id: int,
    override_id: int,
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Удалить переопределение настроек посещаемости на конкретную дату.
    Только адмнины и владельцы могут удалять.
    """
    service = AttendanceServices(db)

    try:
        await service.delete_attendance_settings_override(
            workplace_id=workplace_id,
            override_id=override_id,
            actor_id=current_user.id,
        )
    except (WorkplaceNotFoundException, AttendanceSettingsOverrideNotFoundException) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        )


@router.get(
    "/history",
    response_model=list[AttendanceSettingsHistoryResponse],
)
async def get_attendance_settings_history(
    workplace_id: int,
    attendance_date: dt | None = Query(
        default=None,
        alias="date",
        description="Дата для фильтрации истории изменений",
    ),
    _: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Получить историю изменений настроек посещаемости рабочей точки.
    Только администраторы или собственники имеют доступ.
    """
    service = AttendanceServices(db)

    try:
        return await service.get_attendance_settings_history(
            workplace_id=workplace_id,
            attendance_date=attendance_date,
        )
    except WorkplaceNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc