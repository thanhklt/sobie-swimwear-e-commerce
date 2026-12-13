# N12 — POST /portal/inventory/goods-receipts/{receipt_key}/edit

Coverage: UC-33 AC-5,7–10,12. Authority: Inventory Todoist endpoint N12 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_goods_receipts
    participant Forms as inventory._forms
    participant Service as inventory.services.goods_receipts
    participant SupplierService as inventory.services.suppliers
    participant ReceiptRepo as inventory.repository.goods_receipts
    participant SupplierRepo as inventory.repository.suppliers
    participant CatLookups as catalog.services.lookups
    participant CatVariantsRepo as catalog.repository.variants
    participant DB as PostgreSQL

    Browser->>Router: receipt_update() — POST /portal/inventory/goods-receipts/{receipt_key}/edit
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _save_receipt(session_factory, request, query, session, path)
    Router->>Router: path.key()
    Router->>Service: get_receipt(session_factory, receipt_key)
    Note over Service,DB: TXN 1 — chuỗi gọi như get-goods-receipts-receipt-key.md
    Service-->>Router: dict(receipt, lines, suppliers, variants)
    alt Khóa sai hoặc không tìm thấy phiếu (chưa đọc form)
        Router-->>Browser: 400/404 view=error (_error)
    end
    Router->>Forms: _read_form(request, ReceiptForm)
    Forms-->>Router: ReceiptForm
    Router->>Router: form.rows(), form.to_input(lines) → ReceiptInput
    Router->>Service: save_receipt(session_factory, data, session.account_key, receipt_key=receipt_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: TXN 2 — _database(session_factory)
        Service->>Service: _receipt(db, receipt_key, lock=True)
        Service->>ReceiptRepo: read_a_goods_receipt_for_update(db, receipt_key)
        ReceiptRepo->>DB: _read_receipt() — SELECT goods_receipt FOR UPDATE
        DB-->>ReceiptRepo: row | None
        ReceiptRepo-->>Service: dict | None (InventoryError 404 nếu None)
        Service->>Service: _draft(receipt)
        alt goods_receipt_status khác DRAFT
            Service-->>Router: InventoryError 409 "Phiếu không còn ở trạng thái Nháp"
        end
        Service->>SupplierService: _supplier(db, data.supplier_key, lock=True)
        SupplierService->>SupplierRepo: read_a_supplier_for_update(db, supplier_key)
        SupplierRepo->>DB: _supplier_by_key() — SELECT supplier FOR UPDATE
        DB-->>SupplierRepo: Supplier | None
        SupplierRepo-->>SupplierService: dict | None
        SupplierService-->>Service: dict (InventoryError 404 nếu None)
        alt supplier_status khác ACTIVE
            Service-->>Router: InventoryError 409, field_errors supplier_key
        end
        Service->>CatLookups: get_inventory_variants(db, variant_keys, lock=True)
        CatLookups->>CatVariantsRepo: read_variants_for_inventory(db, variant_keys, lock=True)
        CatVariantsRepo->>CatVariantsRepo: read_variants_stock_for_update(db, variant_keys, mode="update")
        CatVariantsRepo->>DB: read_variants_stock_for_update() — SELECT product FOR UPDATE + SELECT variant FOR UPDATE
        CatVariantsRepo->>DB: read_variants_for_inventory() — SELECT variant JOIN product, size
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: list[dict]
        CatLookups-->>Service: variants
        alt Thiếu biến thể
            Service-->>Router: InventoryError 404, field_errors lines
        end
        Service->>ReceiptRepo: update_a_goods_receipt(db, receipt_key, supplier_key, total)
        ReceiptRepo->>DB: update_a_goods_receipt() — UPDATE goods_receipt SET supplier, final_price
        DB-->>ReceiptRepo: ok
        Service->>ReceiptRepo: update_goods_receipt_details_for_receipt(db, receipt_key, lines)
        ReceiptRepo->>DB: update_goods_receipt_details_for_receipt() — DELETE goods_receipt_detail của phiếu
        ReceiptRepo->>DB: update_goods_receipt_details_for_receipt() — INSERT goods_receipt_detail (add_all, ghi khi flush)
        Service->>Service: _receipt(db, receipt_key)
        Service->>ReceiptRepo: read_a_goods_receipt(db, receipt_key)
        ReceiptRepo->>DB: _read_receipt() — SELECT goods_receipt
        DB-->>ReceiptRepo: row
        ReceiptRepo-->>Service: dict
    end
    alt Thành công
        Service-->>Router: dict receipt
        Router->>Router: _receipt_redirect(request, goods_receipt_key)
        Router-->>Browser: 303 → /portal/inventory/goods-receipts/{key} giữ query lọc
    else ValidationError hoặc InventoryError sau khi đã đọc form
        Service-->>Router: InventoryError (400/404/409/503)
        Router->>Service: receipt_form_data(session_factory)
        Service-->>Router: dict(suppliers, variants) (lỗi thì để rỗng)
        Router->>Router: _receipt_page(session_factory, request, query, "receipt_form", context, status)
        Note over Router,Service: _receipt_page gọi lại list_receipts như trong get-goods-receipts.md
        Router-->>Browser: 400/404/409/503 receipt_form, giữ dòng đã nhập và lỗi theo trường
    end
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_goods_receipt_for_update FIRST; recheck DRAFT; read_a_supplier_for_update; require ACTIVE; validate Catalog variants; update_a_goods_receipt (including total); update_goods_receipt_details_for_receipt in the same transaction.

Validation failure: reload form choices and `list_receipts(status,supplier_key,page)`, then render the submitted values and field errors in the right subform with the receipt list on the left. Invalid list filters or a list loading failure use the existing inventory error response.
