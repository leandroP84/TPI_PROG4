from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Request, status

_failed_attempts: dict[str, list[datetime]] = defaultdict(list)
_WINDOW = timedelta(minutes=15)
_MAX_ATTEMPTS = 5


def check_auth_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = datetime.now(timezone.utc)
    _failed_attempts[ip] = [t for t in _failed_attempts[ip] if now - t < _WINDOW]
    if len(_failed_attempts[ip]) >= _MAX_ATTEMPTS:
        oldest = min(_failed_attempts[ip])
        retry_after = int((oldest + _WINDOW - now).total_seconds())
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos fallidos. Intentá de nuevo en unos minutos.",
            headers={"Retry-After": str(max(retry_after, 1))},
        )


def record_failed_attempt(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    _failed_attempts[ip].append(datetime.now(timezone.utc))


def clear_failed_attempts(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    _failed_attempts[ip] = []
