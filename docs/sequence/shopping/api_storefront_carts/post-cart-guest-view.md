# UC-18 — POST /api/v1/storefront/shopping/cart/guest-view

UC-18 Quản lý giỏ hàng, Main 4; 2a, 4a; E2. Xem giỏ vãng lai lưu trong `localStorage` (`sobie.guest-cart`). Route công khai, không kiểm vai trò; chỉ đọc, không mở transaction và không khóa tồn kho. Body `GuestCartViewBody`: tối đa 100 dòng, `variant_key` là UUID, `quantity` số nguyên chặt 1..2147483647. Cache: `Cache-Control: no-store`. Tạm tính và `cart_count` chỉ tính dòng còn bán và còn hàng.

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
    B->>R: cart_guest_view() — POST /api/v1/storefront/shopping/cart/guest-view
    Note over B,R: Route công khai, body GuestCartViewBody
    R->>CS: get_guest_cart_view(session_factory, items)
    CS->>CS: normalize_guest_quantities(items)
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
