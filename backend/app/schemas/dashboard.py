from pydantic import BaseModel


class DashboardResponse(BaseModel):
    total_revenue: float
    pending_amount: float
    overdue_amount: float
    paid_amount: float
