"""Đọc biểu mẫu kho tại thời điểm xử lý để giữ phản hồi lỗi HTML."""

from typing import TypeVar

from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.requests import Request

from app.modules.inventory.errors import InventoryError

_FormModel = TypeVar("_FormModel", bound=BaseModel)


async def _read_form(request: Request, model: type[_FormModel]) -> _FormModel:
    # FastAPI Form() đọc body trước dependency xác thực và trả lỗi parser theo cơ chế chung.
    try:
        form = await request.form()
    except (HTTPException, ValueError) as exc:
        raise InventoryError("Dữ liệu biểu mẫu không hợp lệ") from exc
    try:
        if any(not isinstance(value, str) for _, value in form.multi_items()):
            raise InventoryError("Biểu mẫu không chấp nhận tệp đính kèm")
        return model.model_validate(form)
    finally:
        await form.close()
