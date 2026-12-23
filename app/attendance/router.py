from datetime import date as dt

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_owner_or_admin
from app.users.model import User as UserModel
from app.attendance.services import AttendanceServices
from app.attendance.schemas import (
    AttendanceSettingsOverrideCreate, 
    AttendanceSettingsOverrideResponse, 
    AttendanceSettingsResponse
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
    """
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


@router.post("", response_model=AttendanceSettingsOverrideResponse)
async def create_attendance_settings_override(
    workplace_id: int,
    data: AttendanceSettingsOverrideCreate,
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Создать настройки посещаемости для конкретной даты.
    """
    service = AttendanceServices(db)

    return await service.create_attendance_settings_override(
        workplace_id=workplace_id,
        actor_id=current_user.id,
        data=data,
    )