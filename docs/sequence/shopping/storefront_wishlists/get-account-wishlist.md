# GET /account/wishlist

UC-38 · Xem danh sách yêu thích theo tài khoản, 12 sản phẩm mỗi trang.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as shopping.routers.storefront_wishlists
    participant HC as shopping.services.header_counts
    participant IA as identity.services.accounts
    participant IAR as identity.repository.accounts
    participant WS as shopping.services.wishlists
    participant WR as shopping.repository.wishlists
    participant CL as catalog.services.lookups
    participant CPR as catalog.repository.products
    participant CC as catalog.services._common
    participant CCa as catalog.cache
    participant CSR as catalog.repository.storefront
    participant CTR as catalog.repository.taxonomy
    participant CSt as catalog.services.stock
    participant CV as catalog.repository.variants
    participant PD as promotion.services.discounts
    participant PR as promotion.repository.promotions
    participant DB as PostgreSQL
    participant Redis as Redis
    B->>R: customer_wishlist() — GET /account/wishlist
    opt Phiên Khách hàng và yêu cầu HTML không phải HTMX
        R->>HC: get_header_counts(session_factory, account_key)
        Note over R,HC: Dependency shopping.facade.load_header_counts, chi tiết như sơ đồ GET /account/profile
        R->>IA: get_account_details(session_factory, account_key, customers_only=True)
        Note over R,IA: Dependency identity.facade.load_account_summary
        IA->>IAR: read_a_account_record(db, key)
        IAR->>DB: read_a_account_record() — SELECT account JOIN role
    end
    alt Chưa đăng nhập
        R-->>B: 303 → /login?return_url=/account/wishlist
    else Không phải Khách hàng
        R-->>B: raise SessionAccessError(403)
    else Khách hàng
        R->>WS: get_wishlist_page(session_factory, account_key, query.page)
        WS->>WR: read_wishlist_item_product_keys(db, account_key, newest_first=True)
        WR->>DB: read_wishlist_item_product_keys() — SELECT ORDER BY wishlist_item_added_at DESC
        WS->>WS: tính trang, 12 sản phẩm mỗi trang
        WS->>WS: _wishlist_items(db, product_keys)
        opt Không có sản phẩm
            WS->>WS: trả []
        end
        WS->>CL: get_wishlist_products(db, product_keys)
        CL->>CPR: read_products_by_keys(db, product_keys)
        CPR->>DB: read_products_by_keys() — SELECT product kèm ảnh đầu
        CL->>CV: read_variants_for_wishlist(db, products)
        CV->>DB: read_variants_for_wishlist() — SELECT variant giá bán
        opt Có biến thể còn bán
            CL->>CSt: get_stock(db, variant_keys)
            CSt->>CV: read_variants_stock(db, variant_keys)
            CV->>DB: read_variants_stock() — SELECT variant_quantity
        end
        CL-->>WS: WishlistProduct theo product_key
        opt Có sản phẩm có giá
            WS->>PD: product_promotions_for_products(db, priced_keys)
            PD->>PR: read_promotions_for_products(db, product_keys)
            PR->>DB: read_promotions_for_products() — SELECT product_promotion đang hiệu lực
        end
        WS->>CL: quick_add_options(default_session, product_ids còn hàng, db=db)
        CL->>CC: _storefront_products(db)
        CC->>CCa: read(PRODUCTS, PRODUCT_LIST)
        CCa->>Redis: read() — GET catalog:products
        opt Cache trống hoặc lỗi
            CC->>CSR: read_products_for_storefront(db)
            CSR->>DB: read_products_for_storefront() — SELECT product đang bán kèm biến thể
            CC->>CTR: read_products_taxonomies(db, categories và collections, keys)
            CTR->>DB: read_products_taxonomies() — SELECT liên kết danh mục, bộ sưu tập
            CC->>CC: _product_availability(db, rows)
            CC->>PD: product_promotions_for_products(db, rows)
            PD->>PR: read_promotions_for_products(db, product_keys)
            PR->>DB: read_promotions_for_products() — SELECT product_promotion đang hiệu lực
            CC->>CSt: get_stock(db, variant_keys)
            CSt->>CV: read_variants_stock(db, variant_keys)
            CV->>DB: read_variants_stock() — SELECT variant_quantity
            CC->>CCa: write(PRODUCTS, PRODUCT_LIST, products)
            CCa->>Redis: write() — SET catalog:products EX TTL
        end
        CL->>CC: _quick_add_by_id(products, ids)
        WS-->>R: items, total, page, pages
        R-->>B: 200 shopping/storefront/wishlists/list.html, no-store
    end
```
