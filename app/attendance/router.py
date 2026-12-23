from datetime import date as dt

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_owner_or_admin
from app.users.model import User as UserModel
from app.attendance.services import AttendanceServices
from app.attendance.schemas import AttendanceSettingsResponse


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