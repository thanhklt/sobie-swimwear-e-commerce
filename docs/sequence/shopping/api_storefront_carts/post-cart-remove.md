# UC-18 — POST /api/v1/storefront/shopping/cart/remove

UC-18 Quản lý giỏ hàng, xóa một dòng trong ngăn giỏ của Khách hàng (kể cả dòng ngừng bán hoặc hết hàng). Chỉ vai trò Khách hàng. Body `CartRemoveBody`: `variant_key` UUID. `remove_cart_item` gọi `set_cart_item_quantity(..., 0)` nên không kiểm trạng thái bán, không khóa tồn kho và không trả 409; xóa dòng không có trong giỏ vẫn trả 200 với `quantity = 0`. Cache: `Cache-Control: no-store`. Khách vãng lai xóa thẳng trong `localStorage`, không gọi route này.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as shopping.routers.api_storefront_carts
    participant CS as shopping.services.carts
    participant CaR as shopping.repository.carts
    participant CL as catalog.services.lookups
    participant CSt as catalog.services.stock
    participant CV as catalog.repository.variants
    participant DB as PostgreSQL
    B->>R: cart_remove() — POST /api/v1/storefront/shopping/cart/remove
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>CS: remove_cart_item(session_factory, account_key, variant_key)
    CS->>CS: set_cart_item_quantity(session_factory, account_key, variant_key, 0)
    rect rgb(240, 245, 250)
        Note over CS,DB: transaction(db)
        CS->>CaR: read_a_cart_for_update(db, account_key)
        CaR->>DB: read_a_cart_for_update() — INSERT cart ON CONFLICT DO NOTHING, SELECT cart_key FOR UPDATE
        CS->>CaR: read_cart_item_quantities(db, account_key)
        CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        opt Giỏ có dòng
            CS->>CL: get_cart_variants(db, current)
            CL->>CV: read_variants_for_cart(db, variant_keys)
            CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
        end
        CS->>CaR: update_a_cart_item_quantity(db, cart_key, variant_key, quantity)
        CaR->>DB: update_a_cart_item_quantity() — DELETE cart_item khi quantity bằng 0, ngược lại UPSERT
        CS->>CaR: read_cart_item_quantities(db, account_key)
        CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        CS->>CS: _count_sellable_quantities(db, current, variants)
        CS->>CSt: get_stock(db, sellable)
        CSt->>CV: read_variants_stock(db, variant_keys)
        CV->>DB: read_variants_stock() — SELECT variant_quantity
        Note over CS,DB: Commit khi thành công, rollback khi lỗi
    end
    CS-->>R: cart_count, quantity=0
    R-->>B: 200 JSON CartItemUpdated
```
