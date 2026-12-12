"""Transaction và xử lý lỗi cơ sở dữ liệu của inventory."""

import logging
from contextlib import asynccontextmanager

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.database.transaction import transaction
from app.modules.inventory.errors import InventoryError


_logger = logging.getLogger(__name__)
_PAGE_SIZE = 20


@asynccontextmanager
async def _database():
    from app.database.engine import session_factory

    try:
        async with session_factory() as db, transaction(db):
            yield db
    except IntegrityError as exc:
        if any(name in str(exc.orig) for name in ("supplier_name_normalized_uq", "supplier_supplier_name_key")):
            raise InventoryError("Tên nhà cung cấp đã tồn tại", status_code=409,
                                 field_errors={"name": "Tên nhà cung cấp đã tồn tại"}) from exc
        _logger.error("Inventory database integrity failure: %s", type(exc).__name__)
        raise InventoryError("Không thể lưu dữ liệu; vui lòng thử lại", status_code=503) from exc
    except (SQLAlchemyError, OSError) as exc:
        _logger.error("Inventory database operation failed: %s", type(exc).__name__)
        raise InventoryError("Không thể xử lý dữ liệu; vui lòng thử lại", status_code=503) from exc
    except ValueError as exc:
        code = str(exc)
        if code in {"supplier_code_exhausted", "receipt_code_exhausted"}:
            raise InventoryError("Đã hết dải mã tự nhiên được cấp", status_code=409) from exc
        if code == "supplier_not_found":
            raise InventoryError("Không tìm thấy nhà cung cấp", status_code=404) from exc
        raise


def _page(page: int) -> int:
    if type(page) is not int or page < 1:
        raise InventoryError("Trang không hợp lệ")
    return (page - 1) * _PAGE_SIZE
