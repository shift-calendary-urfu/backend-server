from datetime import datetime, date as dt, time
from typing import Annotated, Literal

from pydantic import AliasPath, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.attendance.types import (
    AttendanceAction,
    AttendanceMethod,
    AttendanceType,
    AttendanceRequestStatus,
)

class AttendanceCorrectionRequestCreate(BaseModel):
    shift_id: Annotated[
        int,
        Field(ge=1, description="Идентификатор смены"),
    ]

    attendance_type: Annotated[
        AttendanceType,
        Field(description="Тип отметки: Check-in или Check-out"),
    ]

    requested_at: Annotated[
        datetime,
        Field(description="Предполагаемое фактическое время отметки"),
    ]

    reason: Annotated[
        str,
        Field(min_length=1, description="Причина отправки запроса"),
    ]

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Причина запроса не может быть пустой")

        return value

class AttendanceCorrectionRequestReview(BaseModel):
    status: Annotated[
        Literal["approved", "rejected"],
        Field(description="Результат рассмотрения запроса"),
    ]

    rejection_reason: Annotated[
        str | None,
        Field(default=None, description="Причина отклонения запроса"),
    ]

    @model_validator(mode="after")
    def validate_rejection_reason(self):
        if self.status == "rejected":
            if not self.rejection_reason or not self.rejection_reason.strip():
                raise ValueError("Для отклонения запроса необходимо указать причину")

            self.rejection_reason = self.rejection_reason.strip()

        elif self.rejection_reason is not None:
            raise ValueError("При одобрении запроса причина отклонения не указывается")

        return self

class UserShortResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="Идентификатор пользователя"),
    ]

    first_name: Annotated[
        str,
        Field(description="Имя пользователя"),
    ]

    second_name: Annotated[
        str,
        Field(description="Фамилия пользователя"),
    ]


class WorkplaceShortResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="Идентификатор рабочей точки"),
    ]

    name: Annotated[
        str,
        Field(description="Название рабочей точки"),
    ]

    address: Annotated[
        str,
        Field(description="Адрес рабочей точки"),
    ]

class AttendanceCorrectionRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="Идентификатор запроса"),
    ]

    shift_id: Annotated[
        int,
        Field(description="Идентификатор смены"),
    ]

    shift_date: Annotated[
        dt,
        Field(
            validation_alias=AliasPath("shift", "date"),
            description="Дата смены",
        ),
    ]

    start_time: Annotated[
        time,
        Field(
            validation_alias=AliasPath("shift", "start_time"),
            description="Плановое начало смены",
        ),
    ]

    end_time: Annotated[
        time,
        Field(
            validation_alias=AliasPath("shift", "end_time"),
            description="Плановое окончание смены",
        ),
    ]

    actual_start_at: Annotated[
        datetime | None,
        Field(
            validation_alias=AliasPath("shift", "actual_start_at"),
            description="Фактическое начало смены",
        ),
    ]

    actual_end_at: Annotated[
        datetime | None,
        Field(
            validation_alias=AliasPath("shift", "actual_end_at"),
            description="Фактическое окончание смены",
        ),
    ]

    employee: Annotated[
        UserShortResponse,
        Field(
            validation_alias=AliasPath("shift", "employee", "user"),
            description="Сотрудник, отправивший запрос",
        ),
    ]

    attendance_type: Annotated[
        AttendanceType,
        Field(description="Тип отметки"),
    ]

    requested_at: Annotated[
        datetime,
        Field(description="Запрошенное фактическое время"),
    ]

    reason: Annotated[
        str,
        Field(description="Причина отправки запроса"),
    ]

    status: Annotated[
        AttendanceRequestStatus,
        Field(description="Текущий статус запроса"),
    ]

    reviewed_by: Annotated[
        UserShortResponse | None,
        Field(description="Пользователь, рассмотревший запрос"),
    ]

    workplace: Annotated[
        WorkplaceShortResponse,
        Field(
            validation_alias=AliasPath("shift", "workplace"),
            description="Рабочая точка",
        ),
    ]

    reviewed_at: Annotated[
        datetime | None,
        Field(description="Время рассмотрения запроса"),
    ]

    rejection_reason: Annotated[
        str | None,
        Field(description="Причина отклонения запроса"),
    ]

    created_at: Annotated[
        datetime,
        Field(description="Дата создания запроса"),
    ]

    updated_at: Annotated[
        datetime,
        Field(description="Дата последнего обновления запроса"),
    ]


class AttendanceCorrectionRequestListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: Annotated[
        list[AttendanceCorrectionRequestResponse],
        Field(description="Список запросов на корректировку отметок"),
    ]

    total: Annotated[
        int,
        Field(ge=0, description="Общее количество запросов"),
    ]

    limit: Annotated[
        int,
        Field(ge=0, description="Максимальное количество записей на странице"),
    ]

    offset: Annotated[
        int,
        Field(ge=0, description="Количество пропущенных записей"),
    ]

class AttendanceEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="Идентификатор события"),
    ]

    shift_id: Annotated[
        int,
        Field(description="Идентификатор смены"),
    ]
    date: Annotated[
        dt,
        Field(description="Дата смены"),
    ]

    workplace: Annotated[
        WorkplaceShortResponse,
        Field(
            validation_alias=AliasPath("shift", "workplace"),
            description="Рабочая точка",
        ),
    ]
    
    employee: Annotated[
        UserShortResponse,
        Field(
            validation_alias=AliasPath("shift", "employee", "user"),
            description="Сотрудник, чью смену затронуло событие",
        ),
    ]

    attendance_type: Annotated[
        AttendanceType,
        Field(description="Тип отметки: Check-in или Check-out"),
    ]

    action: Annotated[
        AttendanceAction,
        Field(description="Тип действия: регистрация или корректировка"),
    ]

    old_value: Annotated[
        datetime | None,
        Field(description="Предыдущее фактическое время отметки"),
    ]

    new_value: Annotated[
        datetime,
        Field(description="Новое фактическое время отметки"),
    ]

    method: Annotated[
        AttendanceMethod,
        Field(description="Способ регистрации отметки"),
    ]

    actor_id: Annotated[
        int,
        Field(description="Идентификатор пользователя, выполнившего действие"),
    ]

    actor: Annotated[
        UserShortResponse,
        Field(description="Пользователь, выполнивший действие"),
    ]

    reason: Annotated[
        str | None,
        Field(description="Причина действия"),
    ]

    request_id: Annotated[
        int | None,
        Field(description="Идентификатор связанного запроса"),
    ]

    created_at: Annotated[
        datetime,
        Field(description="Время создания события"),
    ]

class AttendanceEventListResponse(BaseModel):
    items: Annotated[
        list[AttendanceEventResponse],
        Field(description="История событий отметок"),
    ]

    total: Annotated[
        int,
        Field(ge=0, description="Общее количество событий"),
    ]

    limit: Annotated[
        int,
        Field(ge=1, le=100, description="Количество событий на странице"),
    ]

    offset: Annotated[
        int,
        Field(ge=0, description="Смещение относительно начала списка"),
    ]

class AttendanceSettingsOverrideCreate(BaseModel):
    date: Annotated[
        dt,
        Field(description="Дата, на которую устанавливаются настройки")
    ]
    qr_enabled: Annotated[
        bool,
        Field(description="Разрешены ли отметки через QR-код")
    ]
    manual_enabled: Annotated[
        bool,
        Field(description="Разрешены ли ручные отметки")
    ]

    @model_validator(mode="after")
    def validate_attendance_methods(self):
        if not self.qr_enabled and not self.manual_enabled:
            raise ValueError(
                "Необходимо включить хотя бы один способ отметки"
            )
        return self

class AttendanceSettingsOverrideUpdate(BaseModel):
    qr_enabled: Annotated[
        bool | None,
        Field(default=None, description="Разрешены ли отметки через QR-код")
    ]
    manual_enabled: Annotated[
        bool | None,
        Field(default=None, description="Разрешены ли ручные отметки")
    ]

    @model_validator(mode="after")
    def validate_attendance_methods(self):
        if self.qr_enabled is False and self.manual_enabled is False:
            raise ValueError(
                "Необходимо включить хотя бы один способ отметки"
            )
        return self

class AttendanceSettingsOverrideResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="Идентификатор переопределения настроек")
    ]
    workplace_id: Annotated[
        int,
        Field(description="Идентификатор рабочей точки")
    ]
    date: Annotated[
        dt,
        Field(description="Дата действия переопределённых настроек")
    ]
    qr_enabled: Annotated[
        bool,
        Field(description="Разрешены ли отметки через QR-код")
    ]
    manual_enabled: Annotated[
        bool,
        Field(description="Разрешены ли ручные отметки")
    ]
    created_at: Annotated[
        datetime,
        Field(description="Дата и время создания записи")
    ]
    updated_at: Annotated[
        datetime,
        Field(description="Дата и время последнего обновления записи")
    ]


class AttendanceSettingsResponse(BaseModel):
    workplace_id: Annotated[
        int,
        Field(description="Идентификатор рабочей точки"),
    ]
    date: Annotated[
        dt,
        Field(description="Дата, для которой получены настройки"),
    ]
    qr_enabled: Annotated[
        bool,
        Field(description="Доступна ли отметка через QR-код"),
    ]
    manual_enabled: Annotated[
        bool,
        Field(description="Доступна ли ручная отметка"),
    ]

class AttendanceSettingsHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="Идентификатор записи истории"),
    ]
    workplace_id: Annotated[
        int,
        Field(description="Идентификатор рабочей точки"),
    ]
    override_id: Annotated[
        int | None,
        Field(description="Идентификатор переопределения настроек"),
    ]
    actor_id: Annotated[
        int,
        Field(description="Идентификатор пользователя, изменившего настройки"),
    ]
    actor: Annotated[
        UserShortResponse,
        Field(description="Пользователь, выполнивший действие"),
    ]
    date: Annotated[
        dt | None,
        Field(description="Дата, для которой изменялись настройки"),
    ]
    action: Annotated[
        Literal["created", "updated", "deleted"],
        Field(description="Тип действия с настройками"),
    ]
    old_qr_enabled: Annotated[
        bool | None,
        Field(description="Предыдущее состояние отметки через QR-код"),
    ]
    new_qr_enabled: Annotated[
        bool | None,
        Field(description="Новое состояние отметки через QR-код"),
    ]
    old_manual_enabled: Annotated[
        bool | None,
        Field(description="Предыдущее состояние ручной отметки"),
    ]
    new_manual_enabled: Annotated[
        bool | None,
        Field(description="Новое состояние ручной отметки"),
    ]
    created_at: Annotated[
        datetime,
        Field(description="Дата и время изменения настроек"),
    ]


class AttendanceRegisterRequest(BaseModel):
    method: Annotated[
        Literal["qr", "manual"],
        Field(description="Способ регистрации фактического времени"),
    ]

    qr_token: Annotated[
        str | None,
        Field(
            default=None,
            min_length=1,
            description="QR-токен рабочей точки",
        ),
    ]

    @model_validator(mode="after")
    def validate_qr_token(self):
        if self.method == "qr" and not self.qr_token:
            raise ValueError("Для отметки через QR необходимо передать токен")

        if self.method == "manual" and self.qr_token is not None:
            raise ValueError("При ручной отметке QR-токен не используется")

        return self

class AttendanceManagerRegisterRequest(BaseModel):
    attendance_type: Annotated[
        AttendanceType,
        Field(description="Тип отметки: Check-in или Check-out"),
    ]

    actual_at: Annotated[
        datetime,
        Field(description="Фактическое время отметки"),
    ]

    reason: Annotated[
        str | None,
        Field(default=None, min_length=1, description="Причина регистрации или корректировки"),
    ]


class AttendanceQRResponse(BaseModel):
    token: Annotated[
        str,
        Field(description="Подписанный токен для QR-кода рабочей точки"),
    ]

    expires_at: Annotated[
        datetime,
        Field(description="Время истечения срока действия токена"),
    ]

class AttendanceQRShiftResponse(BaseModel):
    """Смена, доступная для отметки через QR-код."""

    model_config = ConfigDict(from_attributes=True)

    id: Annotated[
        int,
        Field(description="ID смены"),
    ]

    date: Annotated[
        dt,
        Field(description="Дата смены"),
    ]

    start_time: Annotated[
        time,
        Field(description="Плановое начало смены"),
    ]

    end_time: Annotated[
        time,
        Field(description="Плановое окончание смены"),
    ]

    actual_start_at: Annotated[
        datetime | None,
        Field(description="Фактическое начало смены"),
    ]

    actual_end_at: Annotated[
        datetime | None,
        Field(description="Фактическое окончание смены"),
    ]

    available_action: Annotated[
        Literal["check_in", "check_out"] | None,
        Field(description="Доступное действие: check_in, check_out или None, если отметка недоступна",),
    ]

class AttendanceQRResolveResponse(BaseModel):
    """Смены сотрудника, найденные по QR-коду."""

    workplace_id: Annotated[
        int,
        Field(description="ID рабочей точки"),
    ]

    shifts: Annotated[
        list[AttendanceQRShiftResponse],
        Field(description="Список смен, доступных для отметки"),
    ]


class AttendanceQRResolveRequest(BaseModel):
    """Запрос на проверку QR-токена."""

    token: Annotated[
        str,
        Field(
            min_length=1,
            description="QR-токен рабочей точки",
        ),
    ]