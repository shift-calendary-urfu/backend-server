from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

from app.config import settings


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