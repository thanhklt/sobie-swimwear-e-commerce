# GET /

Trang chủ UC-09 ưu tiên còn hàng trước khi lấy tối đa 4 sản phẩm hợp lệ trong top 15 bán chạy và tối đa 8 sản phẩm mới. Nhân viên chọn tối đa 5 banner bộ sưu tập trong [tab Bộ sưu tập](../portal_taxonomy/post-taxonomy-collections-home-order.md). Trang chủ cũng hiển thị voucher được chọn. Bốn ô điều hướng cố định lấy từ `catalog/home_sample.py`.

Thẻ sản phẩm mở [trang chi tiết](../storefront_products/get-products-product-id.md). Ba ô Đồ bơi mở [trang tìm kiếm](../storefront_products/get-products.md) chỉ với `gender`. Ô Danh mục và khối Khám phá thêm mở tìm kiếm không lọc. Khối Bán chạy dùng `?best_sellers=week`. Banner mở tìm kiếm theo tên bộ sưu tập.

Khi mở menu Sản phẩm hoặc Bộ sưu tập, trình duyệt gọi [API điều hướng Catalog](../api_storefront_navigation/get-navigation.md).

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Router as catalog.routers.storefront_home
    participant Home as catalog.services.home
    participant Common as catalog.services._common
    participant Cache as catalog.cache
    participant ShopHeader as shopping.services.header_counts
    participant ShopCarts as shopping.services.carts
    participant ShopCartsRepo as shopping.repository.carts
    participant ShopWishRepo as shopping.repository.wishlists
    participant IdAccounts as identity.services.accounts
    participant IdAccountsRepo as identity.repository.accounts
    participant RepTop as reporting.services.top_sellers
    participant OrdStats as ordering.services.sales_stats
    participant OrdStatsRepo as ordering.repository.stats
    participant PromoHome as promotion.services.home_vouchers
    participant PromoDiscounts as promotion.services.discounts
    participant PromoRepo as promotion.repository.promotions
    participant CatLookups as catalog.services.lookups
    participant CatStock as catalog.services.stock
    participant StoreRepo as catalog.repository.storefront
    participant TaxRepo as catalog.repository.taxonomy
    participant VarRepo as catalog.repository.variants
    participant Redis
    participant DB as PostgreSQL

    Browser->>Router: root() — GET /
    Note over Router: SessionMiddleware đã gắn request.state.auth_session
    opt Khách hàng, Accept text/html, không HX-Request (dependency load_header_counts)
        Router->>ShopHeader: get_header_counts(session_factory, account_key)
        ShopHeader->>ShopCarts: get_cart_count(db, account_key)
        ShopCarts->>ShopCartsRepo: read_cart_item_quantities(db, account_key)
        ShopCartsRepo->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
        DB-->>ShopCartsRepo: rows
        ShopCartsRepo-->>ShopCarts: dict[variant_key, quantity]
        opt Giỏ có dòng
            ShopCarts->>CatLookups: get_cart_variants(db, variant_keys)
            CatLookups->>VarRepo: read_variants_for_cart(db, variant_keys)
            VarRepo->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
            DB-->>VarRepo: rows
            VarRepo-->>CatLookups: dict[variant_key, biến thể]
            CatLookups-->>ShopCarts: variants
        end
        ShopCarts->>ShopCarts: _count_sellable_quantities(db, quantities, variants)
        opt Có biến thể còn bán
            ShopCarts->>CatStock: get_stock(db, sellable)
            CatStock->>VarRepo: read_variants_stock(db, variant_keys)
            VarRepo->>DB: read_variants_stock() — SELECT variant_quantity
            DB-->>VarRepo: rows
            VarRepo-->>CatStock: dict[variant_key, int]
            CatStock-->>ShopCarts: stock
        end
        ShopCarts-->>ShopHeader: cart_count
        ShopHeader->>ShopWishRepo: read_a_wishlist_item_count(db, account_key)
        ShopWishRepo->>DB: read_a_wishlist_item_count() — SELECT count wishlist_item
        DB-->>ShopWishRepo: int
        ShopWishRepo-->>ShopHeader: wishlist_count
        ShopHeader-->>Router: request.state.header_counts
    end
    opt Khách hàng (dependency load_account_summary)
        Router->>IdAccounts: get_account_details(session_factory, account_key, customers_only=True)
        IdAccounts->>IdAccountsRepo: read_a_account_record(db, key)
        IdAccountsRepo->>DB: read_a_account_record() — SELECT account JOIN role
        DB-->>IdAccountsRepo: row | None
        IdAccountsRepo-->>IdAccounts: record
        IdAccounts-->>Router: account | None → request.state.account_summary
    end
    alt Accept không chứa text/html
        Router-->>Browser: 200 JSON WelcomeResponse, Vary Accept
    else Accept text/html
        Router->>Router: storefront_home(request, session_factory)
        Router->>Home: get_home_page(session_factory)
        rect rgb(235, 245, 255)
            Note over Home,DB: _common._read_session(session_factory): một session chỉ đọc, lỗi SQLAlchemy/OSError → CatalogError 503
            Home->>RepTop: get_top_sellers(db)
            RepTop->>Redis: get_top_sellers() — GET reporting:top_sellers:week
            Redis-->>RepTop: payload | None
            opt Cache miss hoặc dữ liệu Redis lỗi
                RepTop->>RepTop: compute_top_sellers(db, now)
                RepTop->>OrdStats: delivered_variant_sales(db, since)
                OrdStats->>OrdStatsRepo: read_delivered_variant_sales(db, since)
                OrdStatsRepo->>DB: read_delivered_variant_sales() — SELECT order_detail đã giao 168 giờ
                DB-->>OrdStatsRepo: rows
                OrdStatsRepo-->>OrdStats: rows
                OrdStats-->>RepTop: sales
                RepTop->>CatLookups: product_ids_for_variants(db, variant_keys)
                CatLookups->>VarRepo: read_variants_product_ids(db, variant_keys)
                VarRepo->>DB: read_variants_product_ids() — SELECT variant JOIN product
                DB-->>VarRepo: rows
                VarRepo-->>CatLookups: dict[variant_key, product_id]
                CatLookups-->>RepTop: product_ids
            end
            RepTop-->>Home: list[TopSeller] tối đa 15
            Home->>StoreRepo: read_products_for_home(db, 15, product_ids)
            StoreRepo->>DB: read_products_for_home() — SELECT product ACTIVE + LATERAL giá, ảnh, theo hạng
            DB-->>StoreRepo: rows
            StoreRepo-->>Home: best_rows
            Home->>Common: _storefront_products(db)
            Common->>Cache: read(PRODUCTS, PRODUCT_LIST)
            Cache->>Redis: read() — GET catalog:products
            Redis-->>Cache: payload | None
            Cache-->>Common: list[cache.Product] | None (lỗi Redis trả None)
            opt Cache miss
                Common->>StoreRepo: read_products_for_storefront(db)
                StoreRepo->>DB: read_products_for_storefront() — SELECT product ACTIVE + LATERAL variant, gender, ảnh đầu
                DB-->>StoreRepo: rows
                StoreRepo-->>Common: rows
                Common->>TaxRepo: read_products_taxonomies(db, "categories", keys)
                TaxRepo->>DB: read_products_taxonomies() — SELECT category theo product
                DB-->>TaxRepo: rows
                TaxRepo-->>Common: dict[product_key, list]
                Common->>TaxRepo: read_products_taxonomies(db, "collections", keys)
                TaxRepo->>DB: read_products_taxonomies() — SELECT product_collection JOIN collection
                DB-->>TaxRepo: rows
                TaxRepo-->>Common: dict[product_key, list]
                Common->>Common: _product_availability(db, rows)
                Common->>PromoDiscounts: product_promotions_for_products(db, rows_by_key)
                Note over Common,PromoDiscounts: Qua facade, xét ngân sách cho một đơn vị từng size. Tag cần giá và tồn dương trên cùng size.
                PromoDiscounts->>PromoRepo: read_promotions_for_products(db, product_keys)
                PromoRepo->>DB: read_promotions_for_products() — SELECT promotion JOIN product_promotion ENABLED
                DB-->>PromoRepo: rows
                PromoRepo-->>PromoDiscounts: dict[product_key, khuyến mãi]
                PromoDiscounts-->>Common: discounts
                Common->>CatStock: get_stock(db, variant_keys)
                CatStock->>VarRepo: read_variants_stock(db, variant_keys)
                VarRepo->>DB: read_variants_stock() — SELECT variant_quantity
                DB-->>VarRepo: rows
                VarRepo-->>CatStock: dict[variant_key, int]
                CatStock-->>Common: stock
                Common->>Cache: write(PRODUCTS, PRODUCT_LIST, products)
                Cache->>Redis: write() — SET catalog:products EX 3600
            end
            Common-->>Home: list[cache.Product]
            Home->>Home: _home_cards(session_factory, db, best_rows, products)
            Home->>Common: _product_availability(db, best_rows)
            Common->>PromoDiscounts: product_promotions_for_products(db, rows_by_key)
            Note over Common,PromoDiscounts: Qua facade, xét ngân sách cho một đơn vị từng size. Tag cần giá và tồn dương trên cùng size.
            PromoDiscounts->>PromoRepo: read_promotions_for_products(db, product_keys)
            PromoRepo->>DB: read_promotions_for_products() — SELECT promotion JOIN product_promotion ENABLED
            DB-->>PromoRepo: rows
            PromoRepo-->>PromoDiscounts: dict
            PromoDiscounts-->>Common: discounts
            Common->>CatStock: get_stock(db, variant_keys)
            CatStock->>VarRepo: read_variants_stock(db, variant_keys)
            VarRepo->>DB: read_variants_stock() — SELECT variant_quantity
            DB-->>VarRepo: rows
            VarRepo-->>CatStock: dict
            CatStock-->>Common: stock
            Common-->>Home: dict[product_key, (percent, còn hàng)]
            Home->>Common: _quick_add_by_id(products, product_ids) và _home_card(...)
            Home->>Common: _sort_products(products, "newest") lấy 8 SP mới
            Home->>Common: _storefront_taxa(db)
            Common->>Cache: read(TAXA, TAXONOMIES)
            Cache->>Redis: read() — GET catalog:taxa
            Redis-->>Cache: payload | None
            Cache-->>Common: cache.Taxa | None (lỗi Redis trả None)
            opt Cache miss
                Common->>TaxRepo: read_taxonomies(db, "categories")
                TaxRepo->>DB: read_taxonomies() — SELECT category
                DB-->>TaxRepo: rows
                Common->>TaxRepo: read_collections_for_staff(db)
                TaxRepo->>DB: read_collections_for_staff() — SELECT collection
                DB-->>TaxRepo: rows
                Common->>TaxRepo: read_taxonomies(db, "genders")
                TaxRepo->>DB: read_taxonomies() — SELECT gender
                DB-->>TaxRepo: rows
                Common->>TaxRepo: read_taxonomies(db, "sizes")
                TaxRepo->>DB: read_taxonomies() — SELECT size
                DB-->>TaxRepo: rows
                TaxRepo-->>Common: list[dict] mỗi loại
                Common->>StoreRepo: read_taxonomies_for_navigation(db)
                StoreRepo->>DB: read_taxonomies_for_navigation() — UNION ALL category + collection có SP ACTIVE
                DB-->>StoreRepo: rows
                StoreRepo-->>Common: rows
                Common->>Cache: write(TAXA, TAXONOMIES, taxa)
                Cache->>Redis: write() — SET catalog:taxa EX 3600
            end
            Common-->>Home: cache.Taxa
            Home->>Cache: read(HOME_VOUCHERS, VOUCHERS)
            Cache->>Redis: read() — GET catalog:home_vouchers
            Redis-->>Cache: payload | None
            Cache-->>Home: tuple[HomeCoupon] | None
            opt Cache miss
                Home->>PromoHome: home_vouchers(db, now)
                PromoHome->>PromoRepo: read_code_promotions_for_home(db, now)
                PromoRepo->>DB: read_code_promotions_for_home() — SELECT code_promotion JOIN promotion
                DB-->>PromoRepo: rows
                PromoRepo-->>PromoHome: rows
                PromoHome-->>Home: vouchers, boundary
                Home->>Cache: voucher_ttl(boundary - now)
                Home->>Cache: write(HOME_VOUCHERS, VOUCHERS, vouchers, ttl)
                Cache->>Redis: write() — SET catalog:home_vouchers EX ttl
            end
        end
        alt Thành công
            Home-->>Router: HomePage(best_sellers ≤ 4, new_arrivals ≤ 8, collections, coupons)
        else CatalogError
            Home-->>Router: CatalogError 503
            Router->>Router: HomePage(categories=HOME_CATEGORY_TILES), home_error = exc.message
        end
        Router-->>Browser: 200 catalog/storefront/home/page.html, Cache-Control private no-cache, Vary Accept
    end
```

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
