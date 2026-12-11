"""Cấu hình Jinja dùng chung để render HTML phía server.

Layout chung và trang lỗi dùng tên trần. Template của module dùng tiền tố module.
"""

from pathlib import Path
from datetime import datetime, timedelta, timezone

from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, Environment, FileSystemLoader, PrefixLoader

from app.config.settings import Config
from app.config.store import STORE_HOTLINE, STORE_SHIPPING_FEE, STORE_ZALO_URL

_APP_DIR = Path(__file__).resolve().parents[2]
_modules: dict[str, FileSystemLoader] = {}

templates = Jinja2Templates(
    context_processors=[lambda _request: {"qr_payment_enabled": Config.QR_PAYMENT_ENABLED}],
    env=Environment(
        autoescape=True,
        loader=ChoiceLoader([
            FileSystemLoader([
                _APP_DIR / "shared" / "web" / "templates",
                _APP_DIR / "error" / "templates",
            ]),
            PrefixLoader(_modules),
        ]),
    ),
)


def format_vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "₫"


def format_vnd_admin(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + " đ"


templates.env.filters["vnd"] = format_vnd
templates.env.filters["vnd_admin"] = format_vnd_admin
templates.env.filters["vntime"] = lambda value: value.astimezone(timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")).strftime("%d/%m/%Y %H:%M")
_VN_TZ = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")
_VN_WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")
# Giờ hiện tại theo Asia/Ho_Chi_Minh cho đồng hồ trên header portal (render sẵn trước khi JS chạy).
templates.env.globals["vn_now"] = lambda: datetime.now(_VN_TZ)
templates.env.filters["vn_weekday"] = lambda value: _VN_WEEKDAYS[value.weekday()]
templates.env.globals["store"] = {
    "hotline": STORE_HOTLINE,
    "zalo_url": STORE_ZALO_URL,
    "shipping_fee": STORE_SHIPPING_FEE,
}


def register_templates(module: str, directory: Path) -> None:
    _modules[module] = FileSystemLoader(directory)
