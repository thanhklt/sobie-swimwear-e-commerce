# GET /portal/inventory/goods-receipts/new — Lập phiếu nhập

Đặc tả: `specs/use-cases/inventory/UC-33-create-goods-receipt.md`, AC-1–4, AC-6.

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

    Browser->>Router: receipt_new() — GET /portal/inventory/goods-receipts/new
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Service: receipt_form_data(session_factory)
    rect rgb(235, 245, 255)
        Note over Service,DB: TXN 1 — _database(session_factory)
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
    Service-->>Router: dict(suppliers, variants)
    Router->>Router: _receipt_page(session_factory, request, query, "receipt_form", context)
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
    Router->>Router: _render(request, "receipt_form", {receipt: {}, lines: [{}], suppliers, variants, receipt_list})
    Router-->>Browser: 200 inventory/portal/page.html hoặc _content.html (HX-Request)
    Note over Router,Browser: InventoryError ở bất kỳ bước nào → _error()
```

Mở form và chọn size không ghi DB, không đổi tồn kho hay giá vốn. Form sửa phiếu nháp dùng cùng lưới, khôi phục các size đã lưu theo sản phẩm; khi báo lỗi, giữ giá trị và lỗi của từng dòng. Trùng biến thể vẫn được backend từ chối theo UC-33 AC-4.
