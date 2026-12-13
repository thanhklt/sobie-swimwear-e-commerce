# GET /account/orders

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Khách hàng)
    participant Router as ordering.routers.storefront_orders
    participant Service as ordering.services.customer_orders
    participant CatLookups as catalog.services.lookups
    participant CatVariantsRepo as catalog.repository.variants
    participant OrderRepo as ordering.repository.orders
    participant DB as PostgreSQL

    Browser->>Router: customer_orders() — GET /account/orders
    Note over Router: _PAGE_DEPENDENCIES chạy trước: shopping load_header_counts() và identity load_account_summary()
    Router->>Router: _require_customer(request)
    alt Chưa đăng nhập
        Router-->>Browser: 303 → /login?return_url=/account/orders
    else Vai trò khác Khách hàng
        Router-->>Browser: SessionAccessError 403
    end
    Router->>Router: _customer_orders_page(session_factory, request, account_key, status_filter, page, q, days)
    Router->>Service: list_customer_orders(session_factory, account_key, status, page, q, days)
    Note over Service,DB: session_factory() — chỉ đọc, không mở transaction
    opt Có từ khóa q
        Service->>CatLookups: find_variant_keys_by_product_name(db, q)
        CatLookups->>CatVariantsRepo: read_variants_keys_by_product_name(db, q)
        CatVariantsRepo->>DB: read_variants_keys_by_product_name() — SELECT variant JOIN product theo tên
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: list[UUID]
        CatLookups-->>Service: matching_variant_keys
    end
    Service->>OrderRepo: read_order_counts_for_account(db, account_key, q, matching_variant_keys, created_since)
    OrderRepo->>DB: read_order_counts_for_account() — SELECT order_status, count GROUP BY
    DB-->>OrderRepo: rows
    OrderRepo-->>Service: dict[status, int]
    Service->>OrderRepo: read_orders_for_account(db, account_key, statuses, limit=10, offset, ...)
    OrderRepo->>DB: read_orders_for_account() — SELECT order JOIN payment, ORDER BY created_date DESC
    DB-->>OrderRepo: rows
    OrderRepo-->>Service: list[dict]
    Service->>OrderRepo: read_order_details_for_account(db, account_key, order_codes)
    OrderRepo->>DB: read_order_details_for_account() — SELECT order JOIN order_detail
    DB-->>OrderRepo: rows
    OrderRepo-->>Service: dict[order_code, list[(variant_key, quantity)]]
    opt Có dòng hàng
        Service->>CatLookups: get_cart_variants(db, variant_keys)
        CatLookups->>CatVariantsRepo: read_variants_for_cart(db, variant_keys)
        CatVariantsRepo->>DB: read_variants_for_cart() — SELECT variant JOIN product, size + ảnh đầu
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: dict[variant_key, row]
        CatLookups-->>Service: variants
    end
    Service->>Service: _payment_status_label(order_payment_status)
    Service-->>Router: dict(orders, counts, total_count, page, pages)
    Router-->>Browser: 200 ordering/storefront/orders/list.html
```
