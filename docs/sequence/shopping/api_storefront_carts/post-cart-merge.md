# POST /api/v1/storefront/shopping/cart/merge

UC-02 AC-7 và UC-18 2b, 2c, AC-6. Script storefront dùng chung chạy ngay trên trang đích sau đăng nhập mật khẩu hoặc Google.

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
    B->>R: cart_merge() — POST /api/v1/storefront/shopping/cart/merge
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>R: form.parsed()
    opt Dữ liệu giỏ không hợp lệ
        R-->>B: 400 JSON ErrorMessage
    end
    R->>CS: merge_guest_cart(session_factory, account_key, merge_key, items)
    CS->>CS: sha256 của payload đã sắp xếp
    rect rgb(240, 245, 250)
        Note over CS,DB: transaction(db)
        CS->>CaR: read_a_cart_for_update(db, account_key)
        CaR->>DB: read_a_cart_for_update() — INSERT cart ON CONFLICT DO NOTHING, SELECT cart_key FOR UPDATE
        CS->>CaR: read_a_cart_merge(db, cart_key, merge_key)
        CaR->>DB: read_a_cart_merge() — SELECT cart_merge
        alt Đã gộp với cùng merge_key
            alt payload_hash khác
                CS-->>R: raise CartMergeConflict
            else Cùng payload
                CS-->>R: previous.result
            end
        else Lần gộp mới
            CS->>CaR: read_cart_item_quantities(db, account_key)
            CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
            CS->>CL: get_cart_variants(db, quantities)
            CL->>CV: read_variants_for_cart(db, variant_keys)
            CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
            CS->>CSt: lock_stock(db, variants, mode=share)
            CSt->>CV: read_variants_stock_for_update(db, variant_keys, mode=share)
            CV->>DB: read_variants_stock_for_update() — SELECT variant_quantity FOR SHARE
            loop Mỗi dòng giỏ khách có biến thể tồn tại
                CS->>CaR: update_a_cart_item_quantity(db, cart_key, variant_key, total)
                CaR->>DB: update_a_cart_item_quantity() — INSERT cart_item ON CONFLICT DO UPDATE
            end
            CS->>CaR: create_a_cart_merge(db, cart_key, merge_key, payload_hash, merged)
            CaR->>DB: create_a_cart_merge() — INSERT cart_merge
        end
        Note over CS,DB: Commit khi thành công, rollback khi lỗi
    end
    alt CartMergeConflict
        R-->>B: 409 JSON ErrorMessage Khóa gộp đã được dùng
    else Thành công
        R-->>B: 200 JSON CartMergeResult items merged, limited, unavailable
    end
```
