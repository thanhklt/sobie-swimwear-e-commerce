# UC-18 — POST /api/v1/storefront/shopping/cart/set-qty

UC-18 Quản lý giỏ hàng, sửa số lượng một dòng trong ngăn giỏ của Khách hàng (nút tăng / giảm). Chỉ vai trò Khách hàng. Body `CartQtyBody`: `variant_key` UUID, `quantity` 0..2147483647; `quantity = 0` xóa dòng. Khóa giỏ và (khi tăng) khóa chia sẻ tồn kho trong cùng một transaction. Cache: `Cache-Control: no-store`. Dòng ngừng bán không sửa số lượng được, chỉ xóa được.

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
    B->>R: cart_set_qty() — POST /api/v1/storefront/shopping/cart/set-qty
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>CS: set_cart_item_quantity(session_factory, account_key, variant_key, quantity)
    rect rgb(240, 245, 250)
        Note over CS,DB: transaction(db)
        CS->>CaR: read_a_cart_for_update(db, account_key)
        CaR->>DB: read_a_cart_for_update() — INSERT cart ON CONFLICT DO NOTHING, SELECT cart_key FOR UPDATE
        CS->>CaR: read_cart_item_quantities(db, account_key)
        CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        opt Dòng không có trong giỏ và quantity lớn hơn 0
            CS-->>R: raise CartItemRejected
        end
        opt Giỏ có dòng
            CS->>CL: get_cart_variants(db, current)
            CL->>CV: read_variants_for_cart(db, variant_keys)
            CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
        end
        opt quantity lớn hơn 0
            opt Biến thể không còn bán
                CS-->>R: raise CartItemRejected
            end
            opt Tăng số lượng
                CS->>CSt: lock_stock(db, [variant_key], mode=share)
                CSt->>CV: read_variants_stock_for_update(db, variant_keys, mode=share)
                CV->>DB: read_variants_stock_for_update() — SELECT variant_quantity FOR SHARE
                opt Vượt tồn
                    CS-->>R: raise CartItemRejected(message, available, in_cart)
                end
            end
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
    alt CartItemRejected
        R->>R: _rejection(exc)
        R-->>B: 409 JSON CartItemRejection
    else Thành công
        CS-->>R: cart_count, quantity
        R-->>B: 200 JSON CartItemUpdated
    end
```
