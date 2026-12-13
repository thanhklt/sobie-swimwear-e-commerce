# N03 — POST /portal/inventory/suppliers/new

Coverage: UC-32 AC-1–3,9. Authority: Inventory Todoist endpoint N03 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_suppliers
    participant Forms as inventory._forms
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers
    participant Codes as inventory.repository._codes
    participant DB as PostgreSQL

    Browser->>Router: supplier_create() — POST /portal/inventory/suppliers/new
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _save_supplier(session_factory, request)
    Router->>Forms: _read_form(request, SupplierForm)
    Forms-->>Router: SupplierForm (InventoryError 400 nếu body lỗi hoặc có tệp)
    Router->>Router: form.to_input() → SupplierInput
    alt ValidationError hoặc InventoryError 400 khi đọc form
        Router-->>Browser: 400 supplier_form, giữ dữ liệu và lỗi theo trường
    end
    Router->>Service: save_supplier(session_factory, data, supplier_key=None)
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>Repo: create_a_supplier(db, **data.model_dump())
        Repo->>Codes: _allocate_code(db, _SUPPLIER_NUMBER, "NCC", "supplier_code_exhausted")
        Codes->>DB: _allocate_code() — SELECT nextval(inventory.supplier_number_seq)
        DB-->>Codes: number
        Codes-->>Repo: "NCC-0001"
        Repo->>DB: create_a_supplier() — INSERT supplier (flush)
        DB-->>Repo: supplier
        Repo-->>Service: dict
    end
    alt Thành công
        Service-->>Router: dict
        Router->>Router: _redirect("/portal/inventory/suppliers")
        Router-->>Browser: 303 → /portal/inventory/suppliers
    else IntegrityError trùng tên
        Service-->>Router: InventoryError 409, field_errors name
        Router-->>Browser: 409 supplier_form, giữ dữ liệu đã nhập
    else Hết dải mã (SQLSTATE 2200H)
        Service-->>Router: InventoryError 409
        Router-->>Browser: 409 supplier_form
    else Lỗi DB khác
        Service-->>Router: InventoryError 503
        Router-->>Browser: 503 supplier_form
    end
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

advisory transaction lock; normalized name check; sequence allocation; create_a_supplier (insert ACTIVE supplier).
