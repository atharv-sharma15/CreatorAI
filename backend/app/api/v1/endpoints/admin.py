from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import require_admin
from app.db.session import get_db
from app.jobs.daily_scan import run_daily_scan
from app.models.user import User
from app.schemas.common import success_response
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["Admin"])


class AdminUserUpdateRequest(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None


@router.get("/overview", status_code=status.HTTP_200_OK)
async def admin_overview(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AdminService(db).get_overview()
    return success_response("Admin overview fetched successfully.", data)


@router.get("/users", status_code=status.HTTP_200_OK)
async def admin_list_users(
    search: str | None = Query(default=None),
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, meta = await AdminService(db).list_users(search=search, page=page, page_size=page_size)
    return success_response("Users fetched successfully.", rows, meta=meta)


@router.patch("/users/{user_id}", status_code=status.HTTP_200_OK)
async def admin_update_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await AdminService(db).update_user(
        admin_user=admin_user,
        target_user_id=user_id,
        is_active=payload.is_active,
        is_admin=payload.is_admin,
    )
    return success_response("User updated successfully.", data)


@router.get("/collaborations", status_code=status.HTTP_200_OK)
async def admin_list_collaborations(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, meta = await AdminService(db).list_collaborations(
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )
    return success_response("Platform collaborations fetched successfully.", rows, meta=meta)


@router.post("/scan-all", status_code=status.HTTP_200_OK)
async def admin_scan_all(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    summary = await run_daily_scan(db, force=True)
    return success_response(
        "Global AI scan completed.",
        {
            "scanned": summary.scanned,
            "updated": summary.updated,
            "drafts_created": summary.drafts_created,
            "errors": summary.errors,
            "duration_seconds": summary.duration_seconds,
        },
    )
