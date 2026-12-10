from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, collaborations, dashboard, followups, integrations, payments

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(collaborations.router)
api_router.include_router(payments.router)
api_router.include_router(dashboard.router)
api_router.include_router(followups.router)
api_router.include_router(integrations.router)
api_router.include_router(admin.router)
