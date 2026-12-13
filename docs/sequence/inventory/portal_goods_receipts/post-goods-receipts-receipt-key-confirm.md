# N14 — POST /portal/inventory/goods-receipts/{receipt_key}/confirm

Coverage: UC-34 AC-1–18. Authority: Inventory Todoist endpoint N14 and specs/use-cases/inventory/.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as inventory.routers.portal_goods_receipts
    participant Forms as inventory._forms
    participant Service as inventory.services.goods_receipts
    participant ReceiptRepo as inventory.repository.goods_receipts
    participant CatStock as catalog.services.stock
    participant CatVariantsRepo as catalog.repository.variants
    participant CatCache as catalog.cache
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: receipt_confirm() — POST /portal/inventory/goods-receipts/{receipt_key}/confirm
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _receipt_action(session_factory, request, path, confirm_receipt)
    Router->>Router: path.key()
    Router->>Forms: _read_form(request, ConfirmationForm)
    Forms-->>Router: ConfirmationForm
    Router->>Router: form.require_confirmation()
    alt Khóa sai hoặc confirm khác "yes"
        Router-->>Browser: 400 view=error (_error)
    end
    Router->>Service: confirm_receipt(session_factory, receipt_key)
    rect rgb(235, 245, 255)
        Note over Service,DB: _database(session_factory): một session + transaction
        Service->>Service: _receipt(db, receipt_key, lock=True)
        Service->>ReceiptRepo: read_a_goods_receipt_for_update(db, receipt_key)
        ReceiptRepo->>DB: _read_receipt() — SELECT goods_receipt FOR UPDATE
        DB-->>ReceiptRepo: row | None
        ReceiptRepo-->>Service: dict | None (InventoryError 404 nếu None)
        Service->>Service: _draft(receipt)
        alt goods_receipt_status khác DRAFT
            Service-->>Router: InventoryError 409
        end
        Service->>ReceiptRepo: read_goods_receipt_details(db, receipt_key)
        ReceiptRepo->>DB: read_goods_receipt_details() — SELECT goods_receipt_detail ORDER BY variant_key
        DB-->>ReceiptRepo: rows
        ReceiptRepo-->>Service: list[dict]
        Service->>Service: ReceiptInput(...) dựng lại từ dòng đã lưu, so total_price với goods_receipt_final_price
        alt Chi tiết không hợp lệ hoặc tổng không khớp
            Service-->>Router: InventoryError 503
        end
        Service->>CatStock: lock_stock(db, variant_keys, mode="update")
        CatStock->>CatVariantsRepo: read_variants_stock_for_update(db, variant_keys, mode="update")
        CatVariantsRepo->>DB: read_variants_stock_for_update() — SELECT product FOR UPDATE ORDER BY product_key
        CatVariantsRepo->>DB: read_variants_stock_for_update() — SELECT variant quantity, cost_price FOR UPDATE
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatStock: dict[variant_key, quantity + cost_price]
        CatStock-->>Service: stocks
        alt Thiếu biến thể
            Service-->>Router: InventoryError 404
        end
        loop Mỗi dòng theo variant_key tăng dần
            Note over Service: quantity mới = tồn + nhập (vượt MAX_QUANTITY thì 409), giá vốn bình quân ROUND_HALF_UP
            Service->>CatStock: set_stock(db, variant_key, quantity=quantity, cost_price=cost)
            CatStock->>CatVariantsRepo: update_a_variant_stock(db, variant_key, quantity=quantity, cost_price=cost_price)
            CatVariantsRepo->>DB: update_a_variant_stock() — UPDATE variant SET quantity, cost_price
            DB-->>CatVariantsRepo: ok
        end
        Service->>ReceiptRepo: update_a_goods_receipt_to_confirmed(db, receipt_key)
        ReceiptRepo->>DB: _update_receipt_status() — UPDATE goods_receipt SET status CONFIRMED
        DB-->>ReceiptRepo: ok
    end
    Note over Service,DB: COMMIT khi thoát _database. Lỗi bất kỳ thì rollback toàn bộ
    Service->>Redis: bump_catalog_version() — INCR catalog:version (timeout 1s)
    Service->>CatCache: invalidate(PRODUCTS)
    CatCache->>Redis: invalidate() — DEL catalog:products
    Note over Service,Redis: Lỗi Redis chỉ ghi logger.warning, không hoàn tác phiếu đã xác nhận
    Service-->>Router: None
    alt Thành công
        Router->>Router: _receipt_redirect(request, receipt_key)
        Router-->>Browser: 303 → /portal/inventory/goods-receipts/{receipt_key} giữ query lọc
    else InventoryError (404/409/503)
        Router-->>Browser: 404/409/503 view=error (_error)
    end
```

Input errors: 400; missing entity: 404; business conflict: 409; persistence failure: 503. Destructive/status actions require `confirm=yes`. Unauthenticated requests use the shared portal-login/error flow; authenticated Admin and Customer requests are denied (403).

The receipt lock comes first, followed by parent products and variants in ascending key order. The weighted cost and CONFIRMED status commit together. UC-16 writes the selling price independently under the same product lock.
