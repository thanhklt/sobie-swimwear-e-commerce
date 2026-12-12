"""Phần dùng chung của các router portal trong ordering (đơn hàng, hóa đơn)."""

from pydantic import ValidationError

_NO_STORE = {"Cache-Control": "no-store", "Vary": "HX-Request", "Referrer-Policy": "strict-origin"}


def _reason_message(exc: ValidationError) -> str:
    """Câu lỗi đầu tiên của bộ lọc, bỏ tiền tố "Value error, " của Pydantic."""
    message = exc.errors()[0].get("msg") or "Tham số không hợp lệ."
    prefix = "Value error, "
    return message[len(prefix):] if message.startswith(prefix) else message
