# GET /products/{product_id}

Trang chi tiết đọc tên, mô tả (`product_description`), ảnh và giá theo mã sản phẩm. Catalog đọc số lượng tồn từ `catalog.variant.variant_quantity`. Size chỉ được chọn sau khi người dùng bấm. Khi thêm vào giỏ, storefront gửi yêu cầu riêng để Shopping kiểm tra lại tồn kho.

Breadcrumb liên kết [tìm kiếm](get-products.md) với tên danh mục duy nhất của sản phẩm.

Catalog chọn tối đa bốn sản phẩm ACTIVE có ít nhất một biến thể có giá bán hợp lệ. Thứ tự ưu tiên là có chung ít nhất một bộ sưu tập với sản phẩm đang xem, cùng giới tính và cùng danh mục, rồi các sản phẩm cùng giới tính còn lại. Mỗi mức chỉ bổ sung số lượng còn thiếu và sắp theo `product_id`. Sản phẩm đang xem bị loại và mỗi sản phẩm chỉ xuất hiện một lần. Thẻ dùng ảnh đầu tiên và giá thấp nhất của biến thể có giá. Khi không có ứng viên, trang ẩn khối đề xuất. Nút “Xem thêm” chờ UC-11.

Trang đồ bơi chọn bảng size theo giới tính từ `app/modules/catalog/_hard_code_value.py`, cùng nguồn với [trang Bảng size](../storefront_pages/get-pages-size-guide.md). Toàn bộ đồ bơi nữ dùng bảng số đo ba vòng, chiều cao và cân nặng. Nguồn tham khảo là [bảng SOBIE Sea Side](https://sobie.vn/products/do-boi-nu-sobie-lien-than-vay-tay-ngan-kin-dao-sea-side). Với wetsuit hoặc đồ chuyên tập, trang nhắc đối chiếu hướng dẫn riêng của mẫu.

Đồ bơi nam có bảng số đo tham khảo Watersport Nam và hướng dẫn đo ngực, eo, chiều cao. Nguồn bảng là [SOBIE](https://sobie.vn/products/ao-boi-nam-black). Với wetsuit hoặc đồ chuyên tập, trang nhắc đối chiếu hướng dẫn riêng của mẫu.

Đồ bơi trẻ em dùng một bảng chiều cao và cân nặng. Các nhãn có tuổi như S (2Y) được tra riêng với S. Unisex dùng bảng Nữ.

Quy đổi nhãn XXL về 2XL khi tra bảng, vẫn hiển thị đúng nhãn biến thể. Size chưa có số đo công bố xuất hiện trong bảng với lời nhắc liên hệ tư vấn. Tình trạng hết hàng hoặc chưa có giá không làm mất hướng dẫn size.

Mẫu tên sản phẩm xác định phần biên tập và hướng dẫn size riêng. Chân vịt và giày có bảng riêng. Kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô và balo chống nước không có bảng size. Vòng đầu của nón nằm trong mô tả nếu có số đo. Sản phẩm không khớp mẫu dùng bảng theo giới tính.

Catalog chuẩn bị bảng size và nội dung bảo quản từ các quy tắc sẵn có để Jinja render đủ nội dung. JavaScript điều khiển tab đang mở. Khi tắt JavaScript, khách vẫn đọc được mô tả, bảng size nếu áp dụng và thông tin giao hàng.

Khi người dùng cuộn qua phần chọn mua, trang hiện khung mua hàng nổi nhỏ gọn, căn giữa và cách mép dưới màn hình, với ảnh, tên, giá, trạng thái, chọn size và nút thêm giỏ. Khung có chiều rộng tối đa 960px, tự điều chỉnh trên điện thoại. Thanh dùng chung lựa chọn size, số lượng và xử lý thêm giỏ với phần chính, đồng bộ giá và trạng thái sau phản hồi của Shopping. Cuộn lên phần chọn mua sẽ ẩn thanh. Thêm giỏ vẫn gọi endpoint UC-18 hiện có.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Router as catalog.routers.storefront_products
    participant ErrHandlers as app.error.handlers
    participant Detail as catalog.services.product_detail
    participant Common as catalog.services._common
    participant Cache as catalog.cache
    participant ShopHeader as shopping.services.header_counts
    participant ShopCarts as shopping.services.carts
    participant ShopCartsRepo as shopping.repository.carts
    participant ShopWishRepo as shopping.repository.wishlists
    participant IdAccounts as identity.services.accounts
    participant IdAccountsRepo as identity.repository.accounts
    participant ShopWish as shopping.services.wishlists
    participant PromoDiscounts as promotion.services.discounts
    participant PromoRepo as promotion.repository.promotions
    participant CatLookups as catalog.services.lookups
    participant CatStock as catalog.services.stock
    participant ProdRepo as catalog.repository.products
    participant VarRepo as catalog.repository.variants
    participant StoreRepo as catalog.repository.storefront
    participant TaxRepo as catalog.repository.taxonomy
    participant Redis
    participant DB as PostgreSQL

    Browser->>Router: storefront_product_detail() — GET /products/{product_id}
    alt ProductDetailParams sai
        Router->>ErrHandlers: request_validation_error(request, exc)
        ErrHandlers->>ErrHandlers: render_not_found_page(request, title, message)
        ErrHandlers-->>Browser: 404 storefront_not_found.html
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
    Router->>Detail: get_product_detail(session_factory, product_id)
    Note over Detail,DB: async with session_factory() as db, chỉ đọc, không transaction, lỗi DB không bắt → 500
    Detail->>ProdRepo: read_a_product(db, product_id)
    ProdRepo->>DB: read_a_product() — SELECT product ACTIVE JOIN gender, category
    DB-->>ProdRepo: row | None
    ProdRepo-->>Detail: product | None
    alt Không có sản phẩm ACTIVE
        Detail-->>Router: None
        Router->>ErrHandlers: render_not_found_page(request, title, message)
        ErrHandlers-->>Browser: 404 storefront_not_found.html hoặc not_found_fragment.html (HTMX)
    end
    Detail->>ProdRepo: read_galleries_for_product(db, product_key)
    ProdRepo->>DB: read_galleries_for_product() — SELECT gallery_url theo gallery_order_no
    DB-->>ProdRepo: rows
    ProdRepo-->>Detail: tuple ảnh
    Detail->>VarRepo: read_variants_for_product(db, product_key)
    VarRepo->>DB: read_variants_for_product() — SELECT variant JOIN size
    DB-->>VarRepo: rows
    VarRepo-->>Detail: rows
    Detail->>CatStock: get_stock(db, variant_keys)
    CatStock->>VarRepo: read_variants_stock(db, variant_keys)
    VarRepo->>DB: read_variants_stock() — SELECT variant_quantity
    DB-->>VarRepo: rows
    VarRepo-->>CatStock: dict
    CatStock-->>Detail: stock
    opt Có biến thể có giá bán
        Detail->>PromoDiscounts: product_promotions_for_products(db, [product_key])
        Note over Detail,PromoDiscounts: Qua facade, xét ngân sách cho một đơn vị từng size. Tag cần giá và tồn dương trên cùng size.
        Note over Detail: Chọn size thiếu ngân sách thì bỏ giá giảm, giá gạch ngang và tag.
        PromoDiscounts->>PromoRepo: read_promotions_for_products(db, product_keys)
        PromoRepo->>DB: read_promotions_for_products() — SELECT promotion JOIN product_promotion ENABLED
        DB-->>PromoRepo: rows
        PromoRepo-->>PromoDiscounts: dict
        PromoDiscounts-->>Detail: discounts
    end
    alt Tên khớp _ACCESSORY_PROFILES
        Detail->>Detail: _accessory_size_guide(kind, label, name, variants)
    else Đồ bơi
        Detail->>Detail: _apparel_size_guide(gender_name, variants)
    end
    Detail->>StoreRepo: read_products_related(db, product_key, gender_key, category_key)
    StoreRepo->>DB: read_products_related() — SELECT tối đa 4 SP ACTIVE cùng BST hoặc giới tính
    DB-->>StoreRepo: rows
    StoreRepo-->>Detail: related
    opt Có sản phẩm liên quan
        Detail->>Common: _storefront_products(db)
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
        Common-->>Detail: list[cache.Product]
        Detail->>Common: _listing_card(row)
    end
    Detail-->>Router: ProductDetail
    opt Khách hàng đăng nhập
        Router->>ShopWish: is_product_liked(session_factory, account_key, product.key)
        ShopWish->>ShopWishRepo: read_a_wishlist_key(db, account_key)
        ShopWishRepo->>DB: read_a_wishlist_key() — SELECT wishlist
        DB-->>ShopWishRepo: wishlist_key | None
        ShopWishRepo-->>ShopWish: wishlist_key
        opt Có wishlist
            ShopWish->>ShopWishRepo: read_a_wishlist_item_exists(db, wishlist_key, product_key)
            ShopWishRepo->>DB: read_a_wishlist_item_exists() — SELECT wishlist_item
            DB-->>ShopWishRepo: bool
            ShopWishRepo-->>ShopWish: bool
        end
        ShopWish-->>Router: liked
    end
    Note over Router: Dựng page_data (url_for cart_add, wishlist_like, storefront_login)
    Router-->>Browser: 200 catalog/storefront/products/detail.html, Cache-Control no-store
```

[Thêm vào giỏ hàng](../../shopping/api_storefront_carts/post-cart-items.md) · [Thả tim](../../shopping/api_storefront_wishlists/put-wishlist-items-product-id.md) · [Bỏ tim](../../shopping/api_storefront_wishlists/delete-wishlist-items-product-id.md)

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
