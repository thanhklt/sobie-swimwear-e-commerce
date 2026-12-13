# GET /

Trang chủ UC-09 ưu tiên còn hàng trước khi lấy tối đa 4 sản phẩm hợp lệ trong top 15 bán chạy và tối đa 8 sản phẩm mới. Nhân viên chọn tối đa 5 banner bộ sưu tập trong [tab Bộ sưu tập](post-staff-collection-home-order.md). Trang chủ cũng hiển thị voucher được chọn. Bốn ô điều hướng cố định lấy từ `catalog/home_sample.py`.

Thẻ sản phẩm mở [trang chi tiết](get-product-detail.md). Ba ô Đồ bơi mở [trang tìm kiếm](get-search.md) chỉ với `gender`. Ô Danh mục và khối Khám phá thêm mở tìm kiếm không lọc. Khối Bán chạy dùng `?best_sellers=week`. Banner mở tìm kiếm theo tên bộ sưu tập.

Khi mở menu Sản phẩm hoặc Bộ sưu tập, trình duyệt gọi [API điều hướng Catalog](get-navigation.md).

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant Shopping as shopping.facade → services
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant Main as catalog.routers.storefront_home.root
    participant Router as catalog.routers.storefront_home
    participant Service as catalog.services.home
    participant CatalogRepo as catalog.repository.storefront
    participant VariantsRepo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant Reporting as reporting.facade
    participant Promotion as promotion.facade
    participant DB as PostgreSQL
    participant Redis
    participant Render as Jinja
    participant Images as Nguồn ảnh
    Browser->>Main: GET /
    alt Accept chứa text/html
        Main->>ShoppingFacade: load_header_counts(request)
    Note over Main: Dependency identity.facade nạp tên Khách hàng để render header storefront
        opt Phiên Khách hàng, Accept có text/html và không phải HTMX
            ShoppingFacade->>Shopping: get_header_counts(account_key)
            Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
            ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
            Shopping-->>ShoppingFacade: cart_count và wishlist_count
        end
        Main->>Router: await storefront_home(request, catalog)
        Router->>Service: await get_home_page()
        Service->>Reporting: get_top_sellers(db)
        Note over Reporting: Đọc Redis hoặc tính qua DB nếu cache thiếu, hỏng hoặc lỗi
        Reporting-->>Service: Top 15 trong 168 giờ
        Service->>CatalogRepo: read_products_for_home(db, 15, product_ids)
        CatalogRepo->>DB: Lọc sản phẩm ACTIVE có biến thể giá dương, giữ thứ tự trong top 15
        CatalogRepo-->>Service: Tên, giá thấp nhất, ảnh thứ nhất và khóa biến thể hợp lệ
        Service->>Redis: GET catalog:products
        opt Thiếu key, thiếu variants, payload hỏng hoặc GET lỗi
            Service->>CatalogRepo: Dựng toàn bộ danh sách đang bán hợp lệ
            CatalogRepo->>DB: SELECT sản phẩm, biến thể hợp lệ theo thứ tự size, ảnh, danh mục của từng sản phẩm và các bộ sưu tập
            Service->>Promotion: Lấy giảm giá theo sản phẩm
            Service->>VariantsRepo: read_variants_stock(db, variant_keys)
            VariantsRepo->>DB: SELECT variant_quantity FROM catalog.variant
            Service->>Redis: SET catalog:products gồm categories và variants EX 3600
        end
        Service->>Promotion: product_promotions_for_products(db, keys bán chạy)
        Service->>VariantsRepo: read_variants_stock(db, variant_keys bán chạy)
        VariantsRepo->>DB: SELECT variant_quantity FROM catalog.variant
        Service->>Service: Xếp còn hàng trước, giữ hạng trong mỗi nhóm rồi lấy 4 thẻ Bán chạy
        Service->>Service: Xếp còn hàng trước rồi theo ngày tạo và mã, lấy 8 thẻ Hàng mới
        Service->>Service: Tra tùy chọn thêm nhanh theo product_id cho cả hai khối từ danh sách catalog:products
        Service->>Redis: GET catalog:taxa
        opt Thiếu key, payload hỏng hoặc GET lỗi
            Service->>TaxonomyRepo: Tải phân loại, banner và nhóm điều hướng từ PostgreSQL
            Service->>Redis: SET catalog:taxa EX 3600
        end
        Service->>Service: Chỉ lấy bộ có home_order_no, xếp theo vị trí từ 1 đến 5; ẩn khối nếu rỗng
        Service->>Redis: GET catalog:home_vouchers
        opt Thiếu key, payload hỏng hoặc GET lỗi
            Service->>Promotion: home_vouchers(db, now UTC)
            Promotion-->>Service: Voucher hợp lệ đã xếp thứ tự và mốc hiệu lực kế tiếp
            Service->>Redis: SET catalog:home_vouchers EX TTL (1–3600 giây)
        end
        Note over Service,Redis: Lỗi Redis ghi log cảnh báo. Sau cache miss, dùng dữ liệu vừa đọc từ DB.
        alt Đọc dữ liệu thành công
            Service-->>Router: HomePage
        else Lỗi kết nối hoặc truy vấn DB
            Service-->>Router: CatalogError
            Note over Router: Giữ khung trang và truyền home_error
        end
        Router->>Render: catalog/storefront/home/page.html + home + home_error + request
        Note over Render: Trang chủ và footer dùng chung chỉ giới thiệu QR khi QR_PAYMENT_ENABLED bật.
        Note over Render: Từ hai banner thì hiện khung trượt điều khiển thủ công
        Note over Render: Render catalog/_public/quick_add.html trên thẻ còn hàng có tùy chọn
        Render-->>Router: HTML (khu vực tài khoản dựa trên phiên middleware đã xác thực)
        Router-->>Main: HTML (private, no-cache; Vary: Accept)
        Main-->>Browser: 200 HTML
        Browser->>Images: GET ảnh danh mục, sản phẩm và banner
    else Accept khác
        Main-->>Browser: 200 JSON (Vary: Accept)
    end
```

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
