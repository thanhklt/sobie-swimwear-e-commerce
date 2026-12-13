# N07 — POST /portal/inventory/suppliers/{supplier_key}/delete

Coverage: UC-32 AC-5,8. Authority: Inventory Todoist endpoint N07 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_suppliers
    participant Forms as inventory._forms
    participant Service as inventory.services.suppliers
    participant Repo as inventory.repository.suppliers
    participant ReceiptRepo as inventory.repository.goods_receipts
    participant DB as PostgreSQL

    Browser->>Router: supplier_delete() — POST /portal/inventory/suppliers/{supplier_key}/delete
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _supplier_action(session_factory, request, path, delete_supplier)
    Router->>Router: path.key()
    Router->>Forms: _read_form(request, ConfirmationForm)
    Forms-->>Router: ConfirmationForm
    Router->>Router: form.require_confirmation()
    alt Khóa sai hoặc confirm khác "yes"
        Router-->>Browser: 400 view=error (_error)
    end
    Router->>Service: delete_supplier(session_factory, supplier_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>Service: _supplier(db, supplier_key, lock=True)
        Service->>Repo: read_a_supplier_for_update(db, supplier_key)
        Repo->>DB: _supplier_by_key() — SELECT supplier FOR UPDATE
        DB-->>Repo: Supplier | None
        Repo-->>Service: dict | None
        alt Không tìm thấy
            Service-->>Router: InventoryError 404
            Router-->>Browser: 404 view=error
        end
        Service->>ReceiptRepo: read_a_goods_receipt_exists_for_supplier(db, supplier_key)
        ReceiptRepo->>DB: read_a_goods_receipt_exists_for_supplier() — SELECT goods_receipt LIMIT 1
        DB-->>ReceiptRepo: row | None
        ReceiptRepo-->>Service: bool
        alt Đã có phiếu nhập
            Service-->>Router: InventoryError 409 "hãy chọn Ngừng hợp tác"
            Router-->>Browser: 409 view=error
        end
        Service->>Repo: delete_a_supplier(db, supplier_key)
        Repo->>DB: delete_a_supplier() — DELETE supplier
        DB-->>Repo: ok
        Repo-->>Service: None
    end
    Service-->>Router: None
    Router->>Router: _redirect("/portal/inventory/suppliers")
    Router-->>Browser: 303 → /portal/inventory/suppliers
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_supplier_for_update; read_a_goods_receipt_exists_for_supplier (all states); refuse references or delete_a_supplier.
