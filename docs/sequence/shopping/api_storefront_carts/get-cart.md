# UC-18 — GET /api/v1/storefront/shopping/cart

UC-18 Quản lý giỏ hàng, xem giỏ của Khách hàng trong ngăn giỏ sidebar. Chỉ vai trò Khách hàng (`require_roles(CUSTOMER)`). Cache: `Cache-Control: no-store`. Chỉ đọc, không mở transaction và không khóa tồn kho. `subtotal`, `original_subtotal`, `product_discount` và `cart_count` chỉ tính trên dòng còn bán và còn hàng; dòng ngừng bán hoặc hết hàng vẫn trả về để hiển thị cảnh báo.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as shopping.routers.api_storefront_carts
    participant CS as shopping.services.carts
    participant CaR as shopping.repository.carts
    participant CL as catalog.services.lookups
    participant CSt as catalog.services.stock
    participant CV as catalog.repository.variants
    participant PD as promotion.services.discounts
    participant PR as promotion.repository.promotions
    participant DB as PostgreSQL
    B->>R: cart_get() — GET /api/v1/storefront/shopping/cart
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>CS: get_cart_view(session_factory, actor.account_key)
    CS->>CS: get_checkout_items(db, account_key)
    CS->>CaR: read_cart_item_quantities(db, account_key)
    CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
    CS->>CS: _cart_lines(db, quantities)
    opt Không có dòng
        CS->>CS: trả []
    end
    CS->>CL: get_cart_variants(db, quantities)
    CL->>CV: read_variants_for_cart(db, variant_keys)
    CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
    CS->>PD: product_promotions_for_products(db, product_keys)
    PD->>PR: read_promotions_for_products(db, product_keys)
    PR->>DB: read_promotions_for_products() — SELECT product_promotion đang hiệu lực
    CS->>CSt: get_stock(db, variants)
    CSt->>CV: read_variants_stock(db, variant_keys)
    CV->>DB: read_variants_stock() — SELECT variant_quantity, không khóa
    CS->>PD: filter_affordable_product_promotions(promotions, product_usages)
    CS->>CS: summarize_cart_lines(lines)
    CS-->>R: items, cart_count, subtotal, original_subtotal, product_discount
    R-->>B: 200 JSON CartView, no-store
```
