# C03 — GET /products

Trả HTML với `Cache-Control: private, no-cache`. `q` là tùy chọn. Sau khi cắt khoảng trắng ở hai đầu, hệ thống tự lấy 100 ký tự đầu nếu `q` còn dài hơn 100 ký tự. Khi thiếu `q` hoặc từ khóa rỗng sau khi cắt khoảng trắng, truy vấn lấy toàn bộ sản phẩm hợp lệ theo bộ lọc.

Danh mục và Bộ sưu tập nhận nhiều tên, kết hợp OR trong từng tiêu chí và AND giữa các tiêu chí. Danh mục so khớp `product_category_key` của mỗi sản phẩm. Các tham số URL không hỗ trợ như `group` và `exclude_accessories` bị bỏ qua. Xóa bộ lọc giữ từ khóa.

`best_sellers=week` giới hạn tập kết quả vào 10 sản phẩm hợp lệ đầu tiên theo hạng trong top 15. Các bộ lọc kết hợp theo AND trong tập đó. Khi thiếu `sort`, kết quả giữ hạng tuần trong mỗi nhóm tồn kho. Chip bán chạy có liên kết bỏ riêng bộ lọc này.

Sản phẩm còn hàng được xếp trước sản phẩm hết hàng theo mọi tiêu chí, trước khi phân trang. Giá trên thẻ, sắp xếp "Giá tăng/giảm dần", lọc khoảng giá và miền thanh giá đều dùng giá thấp nhất sau khuyến mãi theo sản phẩm (`ROUND_HALF_UP`), khóa phụ `product_id ASC` (dev chốt D-Q9 03/12/2026). Thẻ hiện giá gốc gạch ngang, nhãn `-x%` và nhãn "Hết hàng" như trang chủ.

Tiêu đề và breadcrumb cố định "Tìm kiếm nâng cao" và `Trang chủ / Tìm kiếm nâng cao`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Router as catalog.routers.storefront_products
    participant Browse as catalog.services.browse
    participant HomeSvc as catalog.services.home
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
    participant PromoDiscounts as promotion.services.discounts
    participant PromoRepo as promotion.repository.promotions
    participant CatLookups as catalog.services.lookups
    participant CatStock as catalog.services.stock
    participant ProdRepo as catalog.repository.products
    participant StoreRepo as catalog.repository.storefront
    participant TaxRepo as catalog.repository.taxonomy
    participant VarRepo as catalog.repository.variants
    participant Redis
    participant DB as PostgreSQL

    Browser->>Router: storefront_search() — GET /products
    Note over Router: CatalogStorefrontRoute.handle_page bọc handler
    alt SearchQuery sai (RequestValidationError)
        Router->>Router: _field_errors(exc) + _storefront_error(request, "Truy vấn không hợp lệ", 400)
        Router-->>Browser: 400 catalog/storefront/pages/page.html
    end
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
    Router->>Browse: search_products(session_factory, query)
    rect rgb(235, 245, 255)
        Note over Browse,DB: _common._read_session(session_factory): một session chỉ đọc, lỗi SQLAlchemy/OSError → CatalogError 503
        alt best_sellers=week
            Browse->>RepTop: get_top_sellers(db)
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
            RepTop-->>Browse: list[TopSeller] tối đa 15
            Browse->>StoreRepo: read_products_for_home(db, 10, product_ids)
            StoreRepo->>DB: read_products_for_home() — SELECT product ACTIVE có giá, theo hạng
            DB-->>StoreRepo: rows
            StoreRepo-->>Browse: eligible
            Browse->>Common: _taxonomies(db)
            loop categories, collections, genders, sizes
                Common->>TaxRepo: read_taxonomies(db, kind)
                TaxRepo->>DB: read_taxonomies() — SELECT bảng phân loại
                DB-->>TaxRepo: rows
                TaxRepo-->>Common: list[dict]
            end
            Common-->>Browse: taxa
        else Không lọc bán chạy
            Browse->>Common: _storefront_taxa(db)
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
            Common-->>Browse: cache.Taxa
        end
        loop Mỗi bộ lọc category, collection, gender, size có giá trị
            alt best_sellers=week
                Browse->>TaxRepo: read_taxonomies_by_names(db, kind, names)
                TaxRepo->>DB: read_taxonomies_by_names() — SELECT theo tên chuẩn hóa
                DB-->>TaxRepo: rows
                TaxRepo-->>Browse: matches
            else Không lọc bán chạy
                Browse->>Browse: _match_taxa(taxa[kind], names)
            end
        end
        alt best_sellers=week
            Browse->>HomeSvc: _home_cards(session_factory, db, eligible)
            HomeSvc->>Common: _product_availability(db, rows)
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
            Common-->>HomeSvc: availability
            HomeSvc->>CatLookups: quick_add_options(session_factory, product_ids, db=db)
            CatLookups->>Common: _storefront_products(db)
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
            Common-->>CatLookups: list[cache.Product]
            CatLookups-->>HomeSvc: dict[product_id, QuickAddOption]
            HomeSvc-->>Browse: dict[product_key, HomeProductCard]
            Browse->>ProdRepo: read_products(db, product_filters)
            ProdRepo->>DB: read_products() — SELECT product theo bộ lọc và product_ids
            DB-->>ProdRepo: rows
            ProdRepo-->>Browse: rows
            Note over Browse: Giữ hạng tuần hoặc sắp theo giá, còn hàng trước
        else Không lọc bán chạy
            Browse->>Common: _storefront_products(db)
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
            Common-->>Browse: list[cache.Product]
            Browse->>Browse: _filter_products(products, product_filters)
            Browse->>Common: _sort_products(matched, sort) + _listing_card(row)
        end
    end
    Browse->>Common: _card_price(item) lọc min_price, max_price
    Browse->>Common: _pagination(total, page, page_size=12)
    Browse-->>Router: dict(items, filters, taxa, total, pages, page, price_filter)
    alt CatalogError
        Router->>Router: _storefront_error(request, exc.message, exc.status)
        Router-->>Browser: 503 catalog/storefront/pages/page.html
    else Thành công
        Router-->>Browser: 200 catalog/storefront/products/list.html, Cache-Control private no-cache
    end
```

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
