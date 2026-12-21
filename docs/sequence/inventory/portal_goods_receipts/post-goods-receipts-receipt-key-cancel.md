# N13 — POST /portal/inventory/goods-receipts/{receipt_key}/cancel

Coverage: UC-33 AC-8,11–13. Authority: Inventory Todoist endpoint N13 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_goods_receipts
    participant Forms as inventory._forms
    participant Service as inventory.services.goods_receipts
    participant ReceiptRepo as inventory.repository.goods_receipts
    participant DB as PostgreSQL

    Browser->>Router: receipt_cancel() — POST /portal/inventory/goods-receipts/{receipt_key}/cancel
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _receipt_action(session_factory, request, path, cancel_receipt)
    Router->>Router: path.key()
    Router->>Forms: _read_form(request, ConfirmationForm)
    Forms-->>Router: ConfirmationForm
    Router->>Router: form.require_confirmation()
    alt Khóa sai hoặc confirm khác "yes"
        Router-->>Browser: 400 view=error (_error)
    end
    Router->>Service: cancel_receipt(session_factory, receipt_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>Service: _receipt(db, receipt_key, lock=True)
        Service->>ReceiptRepo: read_a_goods_receipt_for_update(db, receipt_key)
        ReceiptRepo->>DB: _read_receipt() — SELECT goods_receipt FOR UPDATE
        DB-->>ReceiptRepo: row | None
        ReceiptRepo-->>Service: dict | None
        alt Không tìm thấy
            Service-->>Router: InventoryError 404
            Router-->>Browser: 404 view=error
        end
        Service->>Service: _draft(receipt)
        alt goods_receipt_status khác DRAFT
            Service-->>Router: InventoryError 409
            Router-->>Browser: 409 view=error
        end
        Service->>ReceiptRepo: update_a_goods_receipt_to_cancelled(db, receipt_key)
        ReceiptRepo->>DB: _update_receipt_status() — UPDATE goods_receipt SET status CANCELLED
        DB-->>ReceiptRepo: ok
        ReceiptRepo-->>Service: None
    end
    Service-->>Router: None
    Router->>Router: _receipt_redirect(request, receipt_key)
    Router-->>Browser: 303 → /portal/inventory/goods-receipts/{receipt_key} giữ query lọc
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_goods_receipt_for_update FIRST; recheck DRAFT; update_a_goods_receipt_to_cancelled; keep details, stock and cost unchanged.
