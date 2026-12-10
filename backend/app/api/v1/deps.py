from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repo import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError("UNAUTHORIZED", "Missing authentication token.", status_code=401)

    user_id = decode_access_token(credentials.credentials)
    user = await UserRepository(db).get_by_id(user_id)
    if user is None:
        raise AppError("USER_NOT_FOUND", "User does not exist.", status_code=404)
    if not user.is_active:
        raise AppError(
            "ACCOUNT_DISABLED",
            "Your account has been disabled. Contact support for help.",
            status_code=403,
        )

    if not user.is_admin and user.email.lower() in get_settings().admin_email_set:
        user.is_admin = True
        await db.commit()

    return user


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise AppError("FORBIDDEN", "Admin access is required.", status_code=403)
    return current_user
