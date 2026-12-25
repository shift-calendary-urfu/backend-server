from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from app.config import settings
from app.exceptions import AttendanceQRTokenInvalidException


def create_attendance_qr_token(workplace_id: int) -> tuple[str, datetime]:
    """Создать подписанный QR-токен рабочей точки."""

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(
        seconds=settings.ATTENDANCE_QR_TTL_SECONDS
    )

    payload = {
        "workplace_id": workplace_id,
        "iat": now,
        "exp": expires_at,
        "jti": str(uuid4()),
        "type": "attendance_qr",
    }

    token = jwt.encode(
        payload,
        settings.ATTENDANCE_QR_SECRET_KEY,
        algorithm=settings.ATTENDANCE_QR_ALGORITHM,
    )

    return token, expires_at


def verify_attendance_qr_token(token: str) -> int:
    """Проверить QR-токен и получить ID рабочей точки."""

    try:
        payload = jwt.decode(
            token,
            settings.ATTENDANCE_QR_SECRET_KEY,
            algorithms=[settings.ATTENDANCE_QR_ALGORITHM],
        )
    except jwt.InvalidTokenError as e:
        raise AttendanceQRTokenInvalidException(
            "QR token invalid or expired"
        ) from e

    workplace_id = payload.get("workplace_id")

    if (
        payload.get("type") != "attendance_qr"
        or not isinstance(workplace_id, int)
        or isinstance(workplace_id, bool)
    ):
        raise AttendanceQRTokenInvalidException("QR token invalid")

    return workplace_id