# GET /account/orders/{order_code}/placed

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Khách hàng)
    participant Router as ordering.routers.storefront_orders
    participant Service as ordering.services.customer_orders
    participant OrderRepo as ordering.repository.orders
    participant CatLookups as catalog.services.lookups
    participant CatVariantsRepo as catalog.repository.variants
    participant DB as PostgreSQL

    Browser->>Router: order_placed() — GET /account/orders/{order_code}/placed
    Note over Router: _PAGE_DEPENDENCIES chạy trước. OrderCodeParams sai trả trang 404 (register_validation_page)
    Router->>Router: _require_customer(request)
    alt Chưa đăng nhập
        Router-->>Browser: 303 → /login?return_url=/account/orders/{order_code}/placed
    else Vai trò khác Khách hàng
        Router-->>Browser: SessionAccessError 403
    end
    Router->>Service: get_customer_order(session_factory, account_key, order_code)
    Note over Service,DB: session_factory() — chỉ đọc, không mở transaction
    Service->>OrderRepo: read_a_order_for_account(db, account_key, code)
    OrderRepo->>DB: read_a_order_for_account() — SELECT order JOIN payment theo account và mã
    DB-->>OrderRepo: row | None
    OrderRepo-->>Service: dict | None
    alt Không có đơn
        Service-->>Router: None
        Router->>Router: _customer_orders_page(..., not_found=True)
        Note over Router,DB: Gọi list_customer_orders() như get-account-orders.md
        Router-->>Browser: 404 ordering/storefront/orders/list.html "Không tìm thấy đơn hàng."
    end
    Service->>OrderRepo: read_order_details(db, order_key)
    OrderRepo->>DB: read_order_details() — SELECT order_detail
    DB-->>OrderRepo: rows
    OrderRepo-->>Service: list[dict]
    Service->>OrderRepo: read_order_status_histories(db, order_key)
    OrderRepo->>DB: read_order_status_histories() — SELECT order_status_history
    DB-->>OrderRepo: rows
    OrderRepo-->>Service: list[dict]
    opt Có dòng hàng
        Service->>CatLookups: get_cart_variants(db, variant_keys)
        CatLookups->>CatVariantsRepo: read_variants_for_cart(db, variant_keys)
        CatVariantsRepo->>DB: read_variants_for_cart() — SELECT variant JOIN product, size + ảnh đầu
        DB-->>CatVariantsRepo: rows
        CatVariantsRepo-->>CatLookups: dict[variant_key, row]
        CatLookups-->>Service: variants
    end
    Service->>Service: net_line_amounts(row), _payment_status_label(...), _vietqr_image_url(...) khi show_qr
    Service-->>Router: order dict (lines, timeline, payment_note, ...)
    alt order_status khác PENDING
        Router-->>Browser: 303 → /account/orders/{order_code}
    else PENDING
        Router-->>Browser: 200 ordering/storefront/orders/placed.html
    end
```
