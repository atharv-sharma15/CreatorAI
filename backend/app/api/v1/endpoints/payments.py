from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import success_response
from app.schemas.payment import PaymentCreate
from app.services.payment_service import PaymentService

router = APIRouter(tags=["Payments"])


@router.post("/collaborations/{collaboration_id}/payments", status_code=status.HTTP_201_CREATED)
async def record_payment(
    collaboration_id: UUID,
    payload: PaymentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await PaymentService(db).record_payment(current_user.id, collaboration_id, payload)
    return success_response("Payment recorded successfully.", data)


@router.get("/collaborations/{collaboration_id}/payments", status_code=status.HTTP_200_OK)
async def list_payments(
    collaboration_id: UUID,
    page: int = Query(default=1),
    page_size: int = Query(default=20),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data, meta = await PaymentService(db).list_payments(
        current_user.id,
        collaboration_id,
        page=page,
        page_size=page_size,
    )
    return success_response("Payments fetched successfully.", data, meta=meta)


@router.delete("/payments/{payment_id}", status_code=status.HTTP_200_OK)
async def reverse_payment(
    payment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    data = await PaymentService(db).reverse_payment(current_user.id, payment_id)
    return success_response("Payment reversed successfully.", data)
