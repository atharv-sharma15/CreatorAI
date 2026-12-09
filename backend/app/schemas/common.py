from typing import Any

from pydantic import BaseModel


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


def success_response(message: str, data: Any, meta: PaginationMeta | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "success": True,
        "message": message,
        "data": data,
    }
    if meta is not None:
        body["meta"] = meta.model_dump()
    return body
