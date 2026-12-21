# N11 — GET /portal/inventory/goods-receipts/{receipt_key}

Coverage: UC-33 AC-7,14; UC-34 AC-1,4,7. Authority: Inventory Todoist endpoint N11 and specs/use-cases/inventory/.

Full pages render `inventory/portal/page.html` in the shared employee portal (`active_nav=receipts`). HTMX responses render `inventory/portal/_content.html`. Both show the filtered, paginated receipt list on the left and a detail/form subform on the right. The list endpoint shows a selection prompt until a receipt is opened. List links, form actions and redirects retain the current filter/page query string.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_goods_receipts
    participant Service as inventory.services.goods_receipts
    participant SupplierService as inventory.services.suppliers
    participant ReceiptRepo as inventory.repository.goods_receipts
    participant SupplierRepo as inventory.repository.suppliers
    participant CatLookups as catalog.services.lookups
    participant CatVariantsRepo as catalog.repository.variants
    participant DB as PostgreSQL

    Browser->>Router: receipt_detail() — GET /portal/inventory/goods-receipts/{receipt_key}
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: path.key() (InventoryError 400 nếu không phải UUID)
    Router->>Service: get_receipt(session_factory, receipt_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: TXN 1 — _database(session_factory)
        Service->>Service: _receipt(db, receipt_key)
        Service->>ReceiptRepo: read_a_goods_receipt(db, receipt_key)
        ReceiptRepo->>DB: _read_receipt() — SELECT goods_receipt
        DB-->>ReceiptRepo: row | None
        ReceiptRepo-->>Service: dict | None (InventoryError 404 nếu None)
        Service->>SupplierService: _supplier(db, goods_receipt_supplier_key)
        SupplierService->>SupplierRepo: read_a_supplier(db, supplier_key)
        SupplierRepo->>DB: _supplier_by_key() — SELECT supplier
        DB-->>SupplierRepo: Supplier
        SupplierRepo-->>SupplierService: dict
        SupplierService-->>Service: dict supplier
        Service->>ReceiptRepo: read_goods_receipt_details(db, receipt_key)
        ReceiptRepo->>DB: read_goods_receipt_details() — SELECT goods_receipt_detail ORDER BY variant_key
        DB-->>ReceiptRepo: rows
        ReceiptRepo-->>Service: list[dict]
        Service->>CatLookups: get_inventory_variants(db, variant_keys)
        CatLookups->>CatVariantsRepo: read_variants_for_inventory(db, variant_keys, lock=False)
        CatVariantsRepo->>DB: read_variants_for_inventory() — SELECT variant JOIN product, size
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: list[dict]
        CatLookups-->>Service: thông tin biến thể cho từng dòng
        Service->>Service: _form_data(db)
        Service->>CatLookups: list_inventory_variants(db, limit=None)
        CatLookups->>CatVariantsRepo: read_variants_for_inventory_page(db, q, category_key, offset, limit=None, sort, max_quantity)
        CatVariantsRepo->>DB: read_variants_for_inventory_page() — SELECT count(*) + SELECT variant JOIN product, size
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: list[dict], total
        CatLookups-->>Service: variants
        Service->>SupplierRepo: read_suppliers_active(db)
        SupplierRepo->>DB: read_suppliers_active() — SELECT supplier WHERE status ACTIVE
        DB-->>SupplierRepo: rows
        SupplierRepo-->>Service: list[dict]
    end
    alt Không tìm thấy phiếu
        Service-->>Router: InventoryError 404
        Router-->>Browser: 404 view=error (_error)
    end
    Service-->>Router: dict(receipt, lines, suppliers, variants)
    Router->>Router: _receipt_page(session_factory, request, query, "receipt_detail", context)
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
    Router->>Router: _render(request, "receipt_detail", context)
    Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
```

Invalid filters/page/UUID: 400 where applicable; missing entity: 404; data-access failure: 503. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

read_a_goods_receipt, read_a_supplier and read_goods_receipt_details; enrich variant metadata via Catalog; show form only if DRAFT.

The draft subform uses the saved receipt-line quantity rather than Catalog stock metadata. Saved unit prices render as integer VND strings, including when PostgreSQL returns a Decimal in scientific notation; invalid submitted strings remain unchanged for validation feedback.

The saved/submitted variant preselects its product and size radio box. Only that product's existing variants are shown; choosing a different product clears the old variant selection. Each line still submits one `variant_key` to the existing create/edit flow.
