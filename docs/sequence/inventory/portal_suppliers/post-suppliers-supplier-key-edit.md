# N05 — POST /portal/inventory/suppliers/{supplier_key}/edit

Coverage: UC-32 AC-2,3,6,7,9. Authority: Inventory Todoist endpoint N05 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_suppliers
    participant Forms as inventory._forms
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers
    participant DB as PostgreSQL

    Browser->>Router: supplier_update() — POST /portal/inventory/suppliers/{supplier_key}/edit
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _save_supplier(session_factory, request, path)
    Router->>Router: path.key()
    Router->>Service: get_supplier(session_factory, supplier_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: Transaction 1 — _database(session_factory)
        Service->>Service: _supplier(db, supplier_key)
        Service->>Repo: read_a_supplier(db, supplier_key)
        Repo->>DB: _supplier_by_key() — SELECT supplier
        DB-->>Repo: Supplier | None
        Repo-->>Service: dict | None
    end
    Service-->>Router: dict supplier (InventoryError 404 nếu không có)
    alt Không tìm thấy (404)
        Router-->>Browser: 404 view=error (_error)
    else supplier_key không phải UUID (400)
        Router-->>Browser: 400 supplier_form kèm thông báo lỗi
    end
    Router->>Forms: _read_form(request, SupplierForm)
    Forms-->>Router: SupplierForm
    Router->>Router: form.to_input() → SupplierInput
    alt ValidationError
        Router-->>Browser: 400 supplier_form, giữ dữ liệu và lỗi theo trường
    end
    Router->>Service: save_supplier(session_factory, data, supplier_key=supplier_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: Transaction 2 — _database(session_factory)
        Service->>Service: _supplier(db, supplier_key, lock=True)
        Service->>Repo: read_a_supplier_for_update(db, supplier_key)
        Repo->>DB: _supplier_by_key() — SELECT supplier FOR UPDATE
        DB-->>Repo: Supplier | None
        Repo-->>Service: dict | None
        Service->>Repo: update_a_supplier(db, supplier_key, **data.model_dump())
        Repo->>DB: _supplier_by_key() — SELECT supplier
        Repo->>DB: update_a_supplier() — UPDATE supplier (sqlmodel_update + flush)
        DB-->>Repo: ok
        Repo-->>Service: dict
    end
    alt Thành công
        Service-->>Router: dict
        Router-->>Browser: 303 → /portal/inventory/suppliers
    else Không tìm thấy khi khóa
        Service-->>Router: InventoryError 404
        Router-->>Browser: 404 view=error (_error)
    else Trùng tên hoặc lỗi DB
        Service-->>Router: InventoryError 409 hoặc 503
        Router-->>Browser: 409/503 supplier_form, giữ dữ liệu đã nhập
    end
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_supplier_for_update; advisory lock; normalized name check excluding self; update_a_supplier (preserve status).
