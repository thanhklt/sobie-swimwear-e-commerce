# POST /api/v1/storefront/shopping/cart/items

UC-18 kiểm tra trạng thái bán của sản phẩm cha, giá và tồn kho của size trước khi cập nhật giỏ. Khung thêm nhanh trên thẻ gửi số lượng 1 theo UC-18 1a. Khách vãng lai gửi số lượng đang có trong localStorage. Với Khách hàng, backend đọc và ghi giỏ cùng một transaction.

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
    B->>R: cart_add() — POST /api/v1/storefront/shopping/cart/items
    opt Có phiên nhưng không phải Khách hàng
        R-->>B: 403 JSON ErrorMessage
    end
    R->>CS: add_cart_item(session_factory, account_key hoặc None, variant_key, quantity, guest_quantity)
    rect rgb(240, 245, 250)
        Note over CS,DB: transaction(db)
        opt Khách hàng đã đăng nhập
            CS->>CaR: read_a_cart_for_update(db, account_key)
            CaR->>DB: read_a_cart_for_update() — INSERT cart ON CONFLICT DO NOTHING, SELECT cart_key FOR UPDATE
            CS->>CaR: read_cart_item_quantities(db, account_key)
            CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        end
        CS->>CL: get_cart_variants(db, current hợp variant_key)
        CL->>CV: read_variants_for_cart(db, variant_keys)
        CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
        opt Biến thể không còn bán
            CS-->>R: raise CartItemRejected
        end
        CS->>CSt: lock_stock(db, [variant_key], mode=share)
        CSt->>CV: read_variants_stock_for_update(db, variant_keys, mode=share)
        CV->>DB: read_variants_stock_for_update() — SELECT variant_quantity FOR SHARE
        opt in_cart cộng quantity vượt tồn
            CS-->>R: raise CartItemRejected(message, available, in_cart)
        end
        opt Khách hàng đã đăng nhập
            CS->>CaR: update_a_cart_item_quantity(db, cart_key, variant_key, total)
            CaR->>DB: update_a_cart_item_quantity() — INSERT cart_item ON CONFLICT DO UPDATE
            CS->>CS: _count_sellable_quantities(db, current, variants)
            CS->>CSt: get_stock(db, sellable)
            CSt->>CV: read_variants_stock(db, variant_keys)
            CV->>DB: read_variants_stock() — SELECT variant_quantity
        end
        Note over CS,DB: Commit khi thành công, rollback khi lỗi
    end
    alt CartItemRejected
        R->>R: _rejection(exc)
        R-->>B: 409 JSON CartItemRejection message, available, in_cart
    else Thành công
        CS-->>R: quantity, cart_count
        R-->>B: 200 JSON CartItemAdded
    end
```
