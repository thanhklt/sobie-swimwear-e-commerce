# GET /portal/search/suggestions

[UC-41](../../../../specs/use-cases/search/UC-41-portal-global-search.md) · Gợi ý trên header

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as search.routers.portal_search
    participant S as search.services.global_search
    participant OSO as ordering.services.staff_orders
    participant OOR as ordering.repository.orders
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant IAd as identity.services.admin
    participant IAR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: search_suggest() — GET /portal/search/suggestions
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE, ADMIN) chặn 401/403
    R->>R: _render(session_factory, request, actor, query.q, suggest=True)
    opt Từ khóa dưới 2 ký tự
        R-->>B: 200 rỗng, no-store
    end
    R->>S: search(session_factory, actor.role, q, limit=5)
    opt Từ khóa dưới 2 ký tự
        S-->>R: []
    end
    alt Nhân viên
        S->>OSO: search_staff_orders(db, q, limit)
        OSO->>OOR: read_staff_orders(db, q, limit)
        OOR->>DB: read_staff_orders() — SELECT order theo từ khóa LIMIT
        OSO->>OOR: read_a_staff_order_count(db, q)
        OOR->>DB: read_a_staff_order_count() — SELECT count(*) cùng điều kiện
        S->>CL: search_staff_products(db, q, limit)
        CL->>CPR: read_products_for_staff(db, q, limit)
        CPR->>DB: read_products_for_staff() — SELECT product theo từ khóa kèm tổng
        S->>IAd: search_accounts(db, q, (Role.CUSTOMER,), limit)
        IAd->>IAR: read_accounts(db, roles, search, offset=0, limit, sort=code)
        IAR->>DB: read_accounts() — SELECT account JOIN role theo tên, email, số điện thoại
        IAd->>IAR: read_a_account_count(db, roles, search)
        IAR->>DB: read_a_account_count() — SELECT count(*) cùng điều kiện
    else Admin
        S->>IAd: search_accounts(db, q, mọi Role, limit)
        IAd->>IAR: read_accounts(db, roles, search, offset=0, limit, sort=name_asc)
        IAR->>DB: read_accounts() — SELECT account JOIN role theo tên, email, số điện thoại
        IAd->>IAR: read_a_account_count(db, roles, search)
        IAR->>DB: read_a_account_count() — SELECT count(*) cùng điều kiện
    end
    S-->>R: SearchGroup có kết quả
    R-->>B: 200 search/portal/search/_suggest.html, no-store
```

Nếu truy vấn lỗi, toàn bộ yêu cầu thất bại. Header báo lỗi và giữ chức năng Enter.
