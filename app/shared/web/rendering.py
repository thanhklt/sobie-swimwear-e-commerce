"""Cấu hình Jinja dùng chung để render HTML phía server.

Layout chung và trang lỗi dùng tên trần. Template của module dùng tiền tố module.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, Environment, FileSystemLoader, PrefixLoader

from app.config.store import STORE_HOTLINE, STORE_SHIPPING_FEE, STORE_ZALO_URL

_APP_DIR = Path(__file__).resolve().parents[2]
_modules: dict[str, FileSystemLoader] = {}
# Asia/Ho_Chi_Minh = UTC+7 cố định (VN không DST); tránh phụ thuộc tzdata trên Windows.
_ICT = timezone(timedelta(hours=7))

templates = Jinja2Templates(
    env=Environment(
        autoescape=True,
        loader=ChoiceLoader(
            [
                # Tên trần: layout chung + base shopping/ordering (extends không có tiền tố).
                FileSystemLoader(
                    [
                        _APP_DIR / "shared" / "web" / "templates",
                        _APP_DIR / "error" / "templates",
                        _APP_DIR / "modules" / "shopping" / "templates",
                        _APP_DIR / "modules" / "ordering" / "templates",
                    ]
                ),
                # Tiền tố module: identity/..., catalog/..., shopping/..., ordering/...
                PrefixLoader(_modules),
            ]
        ),
    ),
)


def format_vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "₫"


def format_ict(value: datetime | None, fmt: str = "%d/%m/%Y %H:%M") -> str:
    """Hiển thị thời gian DB (UTC) theo Asia/Ho_Chi_Minh."""
    if value is None:
        return ""
    dt = value
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(_ICT).strftime(fmt)


templates.env.filters["vnd"] = format_vnd
templates.env.filters["ict"] = format_ict
templates.env.globals["store"] = {
    "hotline": STORE_HOTLINE,
    "zalo_url": STORE_ZALO_URL,
    "shipping_fee": STORE_SHIPPING_FEE,
}


def register_templates(module: str, directory: Path) -> None:
    _modules[module] = FileSystemLoader(directory)
