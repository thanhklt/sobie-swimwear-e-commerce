"""Tổng hợp kết quả UC-41 theo vai trò của phiên portal."""

from app.modules.catalog import facade as catalog
from app.modules.identity import facade as identity
from app.modules.ordering import facade as ordering

from app.modules.search.schemas import SearchGroup


# UC-41 – bước 2, 3 và luồng 1a (specs/use-cases/search/UC-41-portal-global-search.md)
async def search(session_factory, role: identity.Role, q: str, *, limit: int) -> list[SearchGroup]:
    async with session_factory() as db:
        if len(q) < 2:
            return []

        groups = []
        if role == identity.Role.EMPLOYEE:
            orders = await ordering.search_staff_orders(db, q, limit)
            groups.append(SearchGroup("orders", "Đơn hàng", "employee_orders", *orders))
            products = await catalog.search_staff_products(db, q, limit)
            groups.append(SearchGroup("products", "Sản phẩm", "staff_products", *products))
            customers = await identity.search_accounts(db, q, (identity.Role.CUSTOMER,), limit)
            groups.append(SearchGroup("customers", "Khách hàng", "employee_customers", *customers))
        elif role == identity.Role.ADMIN:
            accounts = await identity.search_accounts(db, q, tuple(identity.Role), limit)
            groups.append(SearchGroup("accounts", "Tài khoản", "admin_accounts", *accounts))

        return [group for group in groups if group.rows]
