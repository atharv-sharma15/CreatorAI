from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.collaboration import CollaborationCreate, CollaborationUpdate
from app.schemas.common import success_response
from app.services.collaboration_service import CollaborationService

router = APIRouter(prefix="/collaborations", tags=["Collaborations"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_collaboration(
    payload: CollaborationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await CollaborationService(db).create(current_user.id, payload)
    return success_response("Collaboration created successfully.", data)


@router.get("", status_code=status.HTTP_200_OK)
async def list_collaborations(
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    sort: str = Query(default="due_date"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data, meta = await CollaborationService(db).list_collaborations(
        current_user.id,
        page=page,
        page_size=page_size,
        status=status_filter,
        search=search,
        sort=sort,
    )
    return success_response("Collaborations fetched successfully.", data, meta=meta)


@router.get("/{collaboration_id}", status_code=status.HTTP_200_OK)
async def get_collaboration(
    collaboration_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await CollaborationService(db).get_one(current_user.id, collaboration_id)
    return success_response("Collaboration fetched successfully.", data)


@router.put("/{collaboration_id}", status_code=status.HTTP_200_OK)
async def update_collaboration(
    collaboration_id: UUID,
    payload: CollaborationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await CollaborationService(db).update(current_user.id, collaboration_id, payload)
    return success_response("Collaboration updated successfully.", data)


@router.delete("/{collaboration_id}", status_code=status.HTTP_200_OK)
async def delete_collaboration(
    collaboration_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await CollaborationService(db).delete(current_user.id, collaboration_id)
    return success_response("Collaboration deleted successfully.", data)
