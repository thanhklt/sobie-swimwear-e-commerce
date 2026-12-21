# N08 — GET /portal/inventory/goods-receipts

Coverage: UC-33 AC-14. Authority: Inventory Todoist endpoint N08 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=receipts`). HTMX responses render `inventory/portal/_content.html`. Both show the filtered, paginated receipt list on the left and a detail/form subform on the right. The list endpoint shows a selection prompt until a receipt is opened. List links, form actions and redirects retain the current filter/page query string.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_goods_receipts
    participant Service as inventory.services.goods_receipts
    participant SupplierService as inventory.services.suppliers
    participant ReceiptRepo as inventory.repository.goods_receipts
    participant SupplierRepo as inventory.repository.suppliers
    participant DB as PostgreSQL

    Browser->>Router: receipts() — GET /portal/inventory/goods-receipts
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _receipt_page(session_factory, request, query, "receipts", context)
    Router->>Router: query.supplier_filter(), query.page_number()
    Router->>Service: list_receipts(session_factory, status, supplier_key, page)
    Service->>Service: _page(page), kiểm tra status thuộc ReceiptStatus (400)
    rect rgb(235, 245, 255)
        Note over Service,DB: TXN của list_receipts — _database(session_factory)
        opt Có lọc supplier_key
            Service->>SupplierService: _supplier(db, supplier_key)
            SupplierService->>SupplierRepo: read_a_supplier(db, supplier_key)
            SupplierRepo->>DB: _supplier_by_key() — SELECT supplier
            DB-->>SupplierRepo: Supplier | None
            SupplierRepo-->>SupplierService: dict | None
            SupplierService-->>Service: dict (InventoryError 404 nếu không có)
        end
        Service->>ReceiptRepo: read_goods_receipts(db, status, supplier_key, offset, limit=20)
        ReceiptRepo->>DB: read_goods_receipts() — SELECT count(*) goods_receipt
        ReceiptRepo->>DB: read_goods_receipts() — SELECT goods_receipt JOIN supplier ORDER BY ngày tạo DESC
        DB-->>ReceiptRepo: rows
        ReceiptRepo-->>Service: list[dict], total
        Service->>SupplierRepo: read_suppliers(db, limit=None)
        SupplierRepo->>DB: read_suppliers() — SELECT count(*) + SELECT supplier ORDER BY tên
        DB-->>SupplierRepo: rows
        SupplierRepo-->>Service: list[dict], total
    end
    Service-->>Router: receipt_list dict(receipts, total, page, status, supplier_key, suppliers)
    Router->>Router: _render(request, "receipts", {receipt_list})
    Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
    Note over Router,Browser: InventoryError (page, status, supplier_key sai 400, NCC không có 404, DB 503) → _error()
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_goods_receipts and read_suppliers for filter choices, including inactive suppliers.
