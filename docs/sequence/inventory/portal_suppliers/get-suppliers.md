# N01 — GET /portal/inventory/suppliers

Coverage: UC-32 AC-1,4,6,8,10–12. Authority: Inventory Todoist endpoint N01 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=suppliers`). HTMX responses render `inventory/portal/_content.html`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_suppliers
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers
    participant DB as PostgreSQL

    Browser->>Router: suppliers() — GET /portal/inventory/suppliers
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: query.page_number()
    alt page không hợp lệ
        Router-->>Browser: 400 view=error (_error)
    end
    Router->>Service: list_suppliers(session_factory, q=query.q, page=page)
    Service->>Service: _page(page) → offset
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>Repo: read_suppliers(db, q=q, offset=offset, limit=20)
        Repo->>DB: read_suppliers() — SELECT count(*) supplier theo tên
        Repo->>DB: read_suppliers() — SELECT supplier ORDER BY tên, mã OFFSET/LIMIT
        DB-->>Repo: rows
        Repo-->>Service: list[dict], total
    end
    Service-->>Router: dict(suppliers, total, page, page_size, q)
    Router->>Router: _render(request, "suppliers", context)
    Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
    Note over Router,Browser: Lỗi DB trong _database đổi thành InventoryError 503 rồi _error()
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_suppliers (list and count); trimmed literal name search; stable pagination.
