from datetime import date as dt

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.attendance.types import AttendanceMethod
from app.core.database import get_db
from app.core.security import get_current_user, get_owner_or_admin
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
from app.shifts.schemas import ShiftResponse
from app.shifts.services import ShiftServices
from app.users.model import User as UserModel
from app.attendance.services import AttendanceServices
from app.attendance.schemas import (
    AttendanceCorrectionRequestCreate,
    AttendanceCorrectionRequestListResponse,
    AttendanceCorrectionRequestResponse,
    AttendanceCorrectionRequestReview,
    AttendanceEventListResponse,
    AttendanceManagerRegisterRequest,
    AttendanceQRResolveRequest,
    AttendanceQRResolveResponse,
    AttendanceQRResponse,
    AttendanceRegisterRequest,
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

attendance_router = APIRouter(
    prefix="/attendance/shifts",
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
    except WorkplaceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        ) from e
    except AttendanceSettingsOverrideAlreadyExistsException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.msg,
        ) from e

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
    except (
        WorkplaceNotFoundException,
        AttendanceSettingsOverrideNotFoundException,
    ) as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        )
    except InvalidAttendanceSettingsException as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=e.msg,
        )


@router.delete(
    "/{override_id}",
    status_code=status.HTTP_204_NO_CONTENT,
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
    "/overrides",
    response_model=list[AttendanceSettingsOverrideResponse],
)
async def get_attendance_settings_overrides(
    workplace_id: int,
    date_from: dt = Query(
        ...,
        description="Начальная дата периода (включительно)",
    ),
    date_to: dt = Query(
        ...,
        description="Конечная дата периода (включительно)",
    ),
    _: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Получить индивидуальные настройки посещаемости за период."""
    service = AttendanceServices(db)

    try:
        return await service.get_attendance_settings_overrides(
            workplace_id=workplace_id,
            date_from=date_from,
            date_to=date_to,
        )
    except WorkplaceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        )
    except InvalidAttendanceSettingsException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=e.msg,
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


# ============= ROUTER FOR ATTENDANCE CHECKS ================


@attendance_router.post(
    "/{shift_id}/check-in",
    response_model=ShiftResponse,
    summary="Зарегистрировать Check-in",
)
async def register_check_in(
    shift_id: int,
    data: AttendanceRegisterRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Зарегистрировать фактическое начало своей смены."""
    service = AttendanceServices(db)

    try:
        shift = await service.register_check_in(
            shift_id=shift_id,
            user_id=current_user.id,
            method=AttendanceMethod(data.method),
            qr_token=data.qr_token,
        )

        shift_service = ShiftServices(db)

        return await shift_service.get_shift_by_id(
            shift_id=shift.id,
            workplace_id=shift.workplace_id,
        )
    except ShiftNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except EmployeeNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except WorkplaceNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except AttendanceAccessDeniedException as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.msg,
        ) from exc
    except AttendanceQRTokenInvalidException as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.msg,
        ) from exc
    except (
        AttendanceAlreadyRegisteredException,
        AttendanceMethodNotAllowedException,
        AttendanceShiftNotAvailableException,
        AttendanceTimeNotAllowedException,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=exc.msg,
        ) from exc


@attendance_router.post(
    "/{shift_id}/check-out",
    response_model=ShiftResponse,
    summary="Зарегистрировать Check-out",
)
async def register_check_out(
    shift_id: int,
    data: AttendanceRegisterRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Зарегистрировать фактическое окончание своей смены."""
    service = AttendanceServices(db)

    try:
        shift = await service.register_check_out(
            shift_id=shift_id,
            user_id=current_user.id,
            method=AttendanceMethod(data.method),
            qr_token=data.qr_token,
        )

        shift_service = ShiftServices(db)

        return await shift_service.get_shift_by_id(
            shift_id=shift.id,
            workplace_id=shift.workplace_id,
        )
    except ShiftNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except EmployeeNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except WorkplaceNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except AttendanceAccessDeniedException as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.msg,
        ) from exc
    except AttendanceQRTokenInvalidException as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.msg,
        ) from exc
    except (
        AttendanceAlreadyRegisteredException,
        AttendanceCheckInNotRegisteredException,
        AttendanceMethodNotAllowedException,
        AttendanceShiftNotAvailableException,
        AttendanceTimeNotAllowedException,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=exc.msg,
        ) from exc


@attendance_router.post(
    "/{shift_id}/manager",
    response_model=ShiftResponse,
    summary="Административная регистрация или корректировка отметки",
)
async def register_or_correct_attendance(
    shift_id: int,
    data: AttendanceManagerRegisterRequest,
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Зарегистрировать или скорректировать отметку сотрудника.
    Доступно только для администраторов и владельцев.
    """
    service = AttendanceServices(db)

    try:
        shift = await service.register_or_correct_attendance(
            shift_id=shift_id,
            user_id=current_user.id,
            data=data,
        )

        shift_service = ShiftServices(db)

        return await shift_service.get_shift_by_id(
            shift_id=shift.id,
            workplace_id=shift.workplace_id,
        )
    except ShiftNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except EmployeeNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except WorkplaceNotFoundException as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.msg,
        ) from exc
    except AttendanceAccessDeniedException as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.msg,
        ) from exc
    except (
        AttendanceAlreadyRegisteredException,
        AttendanceCheckInNotRegisteredException,
        AttendanceShiftNotAvailableException,
        AttendanceTimeNotAllowedException,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=exc.msg,
        ) from exc


@attendance_router.post(
    "/correction-requests",
    response_model=AttendanceCorrectionRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_correction_request(
    data: AttendanceCorrectionRequestCreate,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Создать запрос на корректировку фактического времени своей смены.
    Должен быть зарегестрирован в системе.
    """
    service = AttendanceServices(db)

    try:
        return await service.create_correction_request(
            user_id=current_user.id,
            data=data,
        )
    except ShiftNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        )
    except AttendanceAccessDeniedException as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=e.msg,
        )
    except (
        AttendanceShiftNotAvailableException,
        AttendanceCorrectionRequestAlreadyExistsException,
        AttendanceTimeNotAllowedException,
        AttendanceCheckInNotRegisteredException,
    ) as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.msg,
        )


@attendance_router.get(
    "/correction-requests",
    response_model=AttendanceCorrectionRequestListResponse,
)
async def get_my_correction_requests(
    workplace_id: int | None = Query(
        default=None,
        ge=1,
        description="Фильтр по рабочей точке",
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Максимальное количество запросов",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Количество пропущенных запросов",
    ),
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Получить список своих запросов на корректировку времени."""

    service = AttendanceServices(db)

    requests, total = await service.get_my_correction_requests(
        user_id=current_user.id,
        workplace_id=workplace_id,
        limit=limit,
        offset=offset,
    )

    return AttendanceCorrectionRequestListResponse(
        items=[
            AttendanceCorrectionRequestResponse.model_validate(request)
            for request in requests
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@attendance_router.post(
    "/correction-requests/{request_id}/cancel",
    response_model=AttendanceCorrectionRequestResponse,
)
async def cancel_correction_request(
    request_id: int,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Отменить собственный запрос на корректировку времени.
    Отмена доступна только для запросов со статусом PENDING.
    """
    service = AttendanceServices(db)

    try:
        correction_request = await service.cancel_correction_request(
            request_id=request_id,
            user_id=current_user.id,
        )

        return AttendanceCorrectionRequestResponse.model_validate(
            correction_request
        )

    except AttendanceCorrectionRequestNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        )
    except AttendanceCorrectionRequestNotAvailableException as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=e.msg,
        )

@attendance_router.get(
    "/workplaces/{workplace_id}/correction-requests",
    response_model=AttendanceCorrectionRequestListResponse,
)
async def get_workplace_correction_requests(
    workplace_id: int,
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Максимальное количество запросов",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Количество пропущенных запросов",
    ),
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Получить запросы на корректировку по рабочей точке."""
    service = AttendanceServices(db)

    requests, total = await service.get_workplace_correction_requests(
        workplace_id=workplace_id,
        limit=limit,
        offset=offset,
    )

    return AttendanceCorrectionRequestListResponse(
        items=[
            AttendanceCorrectionRequestResponse.model_validate(request)
            for request in requests
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@attendance_router.put(
    "/workplaces/{workplace_id}/correction-requests/{request_id}",
    response_model=AttendanceCorrectionRequestResponse,
)
async def review_correction_request(
    workplace_id: int,
    request_id: int,
    data: AttendanceCorrectionRequestReview,
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Одобрить или отклонить запрос на корректировку фактического времени.
    Только администратор и владелец могут принимать решения о заявках.
    """
    service = AttendanceServices(db)

    try:
        correction_request = await service.review_correction_request(
            request_id=request_id,
            workplace_id=workplace_id,
            user_id=current_user.id,
            data=data,
        )

        return AttendanceCorrectionRequestResponse.model_validate(
            correction_request
        )

    except AttendanceCorrectionRequestNotFoundException as e:
        raise HTTPException(
            status_code=404,
            detail=e.msg,
        )
    except AttendanceCorrectionRequestNotAvailableException as e:
        raise HTTPException(
            status_code=409,
            detail=e.msg,
        )
    except (
        AttendanceShiftNotAvailableException,
        AttendanceCheckInNotRegisteredException,
        AttendanceTimeNotAllowedException,
    ) as e:
        raise HTTPException(
            status_code=409,
            detail=e.msg,
        )


@attendance_router.get(
    "/events",
    response_model=AttendanceEventListResponse,
)
async def get_my_attendance_events(
    workplace_id: int | None = Query(
        default=None,
        ge=1,
        description="Фильтр по рабочей точке",
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Количество событий на странице",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Смещение относительно начала списка",
    ),
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Получить историю событий посещаемости сотрудника."""

    service = AttendanceServices(db)

    return await service.get_my_attendance_events(
        user_id=current_user.id,
        workplace_id=workplace_id,
        limit=limit,
        offset=offset,
    )


@attendance_router.get(
    "/workplaces/{workplace_id}/events",
    response_model=AttendanceEventListResponse,
)
async def get_workplace_attendance_events(
    workplace_id: int,
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Количество событий на странице",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Смещение относительно начала списка",
    ),
    current_user: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Получить историю событий посещаемости рабочей точки."""

    service = AttendanceServices(db)

    return await service.get_workplace_attendance_events(
        workplace_id=workplace_id,
        limit=limit,
        offset=offset,
    )


@attendance_router.get(
    "/workplaces/{workplace_id}/qr",
    response_model=AttendanceQRResponse,
)
async def create_workplace_qr_token(
    workplace_id: int,
    _: UserModel = Depends(get_owner_or_admin),
    db: AsyncSession = Depends(get_db),
):
    """Получить новый QR-токен для рабочей точки."""

    service = AttendanceServices(db)

    try:
        return await service.create_workplace_qr_token(
            workplace_id=workplace_id,
        )
    except WorkplaceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        ) from e


@attendance_router.post(
    "/qr/resolve",
    response_model=AttendanceQRResolveResponse,
    summary="Проверить QR-код и получить смены",
)
async def resolve_attendance_qr(
    data: AttendanceQRResolveRequest,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Проверить QR-код и получить смены для отметки."""

    service = AttendanceServices(db)

    try:
        return await service.resolve_attendance_qr(
            token=data.token,
            user_id=current_user.id,
        )
    except AttendanceQRTokenInvalidException as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=e.msg,
        ) from e
    except WorkplaceNotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.msg,
        ) from e