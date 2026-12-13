# N04 — GET /portal/inventory/suppliers/{supplier_key}/edit

Coverage: UC-32 AC-6,7. Authority: Inventory Todoist endpoint N04 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=suppliers`). HTMX responses render `inventory/portal/_content.html`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_suppliers
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers
    participant DB as PostgreSQL

    Browser->>Router: supplier_edit() — GET /portal/inventory/suppliers/{supplier_key}/edit
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: path.key()
    alt supplier_key không phải UUID
        Router-->>Browser: 400 view=error (_error)
    end
    Router->>Service: get_supplier(session_factory, supplier_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>Service: _supplier(db, supplier_key)
        Service->>Repo: read_a_supplier(db, supplier_key)
        Repo->>DB: _supplier_by_key() — SELECT supplier WHERE supplier_key
        DB-->>Repo: Supplier | None
        Repo-->>Service: dict | None
    end
    alt Không tìm thấy
        Service-->>Router: InventoryError 404
        Router-->>Browser: 404 view=error (_error)
    else Có nhà cung cấp
        Service-->>Router: dict supplier
        Router->>Router: _render(request, "supplier_form", {supplier, form: {}})
        Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
    end
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_supplier (including inactive); 404 if missing.
