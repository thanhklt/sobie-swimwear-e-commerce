# C03 — GET /products

Trả HTML với `Cache-Control: private, no-cache`. `q` là tùy chọn. Sau khi cắt khoảng trắng ở hai đầu, hệ thống tự lấy 100 ký tự đầu nếu `q` còn dài hơn 100 ký tự. Khi thiếu `q` hoặc từ khóa rỗng sau khi cắt khoảng trắng, truy vấn lấy toàn bộ sản phẩm hợp lệ theo bộ lọc.

Danh mục và Bộ sưu tập nhận nhiều tên, kết hợp OR trong từng tiêu chí và AND giữa các tiêu chí. Danh mục so khớp `product_category_key` của mỗi sản phẩm. Các tham số URL không hỗ trợ như `group` và `exclude_accessories` bị bỏ qua. Xóa bộ lọc giữ từ khóa.

`best_sellers=week` giới hạn tập kết quả vào 10 sản phẩm hợp lệ đầu tiên theo hạng trong top 15. Các bộ lọc kết hợp theo AND trong tập đó. Khi thiếu `sort`, kết quả giữ hạng tuần trong mỗi nhóm tồn kho. Chip bán chạy có liên kết bỏ riêng bộ lọc này.

Sản phẩm còn hàng được xếp trước sản phẩm hết hàng theo mọi tiêu chí, trước khi phân trang. Giá trên thẻ, sắp xếp "Giá tăng/giảm dần", lọc khoảng giá và miền thanh giá đều dùng giá thấp nhất sau khuyến mãi theo sản phẩm (`ROUND_HALF_UP`), khóa phụ `product_id ASC` (dev chốt D-Q9 03/12/2026). Thẻ hiện giá gốc gạch ngang, nhãn `-x%` và nhãn "Hết hàng" như trang chủ.

Tiêu đề và breadcrumb cố định "Tìm kiếm nâng cao" và `Trang chủ / Tìm kiếm nâng cao`.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant Shopping as shopping.facade → services
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant Route as catalog.routers.storefront_products
    participant Service as catalog.services.browse
    participant Reporting as reporting.facade
    participant Repo as catalog.repository.storefront
    participant VariantsRepo as catalog.repository.variants
    participant TaxonomyRepo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    participant Redis
    Client->>Route: GET /products (category và collection có thể lặp)
    Route->>ShoppingFacade: load_header_counts(request)
    Note over Route: Dependency identity.facade nạp tên Khách hàng để render header storefront
    opt Phiên Khách hàng, Accept có text/html và không phải HTMX
        ShoppingFacade->>Shopping: get_header_counts(account_key)
        Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
        ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
        Shopping-->>ShoppingFacade: cart_count và wishlist_count
    end
    Note over Route: Cắt khoảng trắng hai đầu q rồi lấy tối đa 100 ký tự đầu
    break Tham số truy vấn không hợp lệ
        Route-->>Client: HTML 400 nếu bộ lọc khác không hợp lệ
    end
    Route->>Service: search_products(SearchQuery)
    alt Có best_sellers=week
        Service->>Reporting: get_top_sellers(db)
        Reporting-->>Service: Top 15 từ Redis hoặc tính qua DB
        Service->>Repo: read_products_for_home(db, 10, product_ids)
        Repo->>DB: Lọc sản phẩm và biến thể hợp lệ rồi cắt 10 theo hạng
        Service->>TaxonomyRepo: Đọc phân loại và tìm trong tối đa 10 sản phẩm
        TaxonomyRepo->>DB: Lọc và sắp xếp bằng SQL theo tiêu chí nhận được
        Service->>VariantsRepo: read_variants_stock(db, variant_keys)
        VariantsRepo->>DB: SELECT variant_quantity FROM catalog.variant
        Service->>Service: Dựng thẻ với giá sau giảm và tồn hiện tại
        opt Có sản phẩm bán chạy hợp lệ
        Service->>Redis: GET catalog:products (cùng luồng dựng lại bên dưới)
        Service->>Service: Tra tùy chọn thêm nhanh theo product_id
    end
    opt Thiếu sort
        Service->>Service: Xếp theo hạng tuần
    end
    opt sort là price_asc hoặc price_desc
        Service->>Service: Sắp lại theo giá sau giảm, khóa phụ product_id ASC
    end
    Service->>Service: Xếp ổn định còn hàng trước trong tập 10 đã chọn
else Tìm kiếm thông thường
    Service->>Redis: GET catalog:taxa
    opt Thiếu key, payload hỏng hoặc GET lỗi
        Service->>TaxonomyRepo: Đọc phân loại, banner và nhóm điều hướng
        TaxonomyRepo->>DB: SELECT theo từng tập
        TaxonomyRepo-->>Service: Phân loại vừa đọc
        Service->>Redis: SET catalog:taxa EX 3600
    end
    Service->>Service: Chuẩn hóa tên phân loại và bỏ qua tên lạ
        Service->>Redis: GET catalog:products
        opt Thiếu key, thiếu variants, payload hỏng hoặc GET lỗi
            Service->>Repo: Dựng toàn bộ danh sách sản phẩm đang bán hợp lệ
            Repo->>DB: SELECT tập sản phẩm, biến thể hợp lệ theo thứ tự size, giá, ảnh, danh mục và bộ sưu tập
            Repo-->>Service: Danh sách vừa đọc
            Service->>VariantsRepo: read_variants_stock(db, variant_keys)
            VariantsRepo->>DB: SELECT variant_quantity FROM catalog.variant
            Service->>Service: Bổ sung khuyến mãi và tồn hiện tại
            Service->>Redis: SET catalog:products gồm categories và variants EX 3600
        end
        Service->>Service: Lọc và xếp bằng Python, còn hàng trước rồi tiêu chí đang chọn, khóa phụ product_id ASC
        Service->>Service: Lấy tùy chọn thêm nhanh từ variants của từng dòng
    end
    Note over Service,Redis: GET/SET lỗi ghi log cảnh báo. Dùng dữ liệu vừa đọc từ DB sau cache miss.
    Service->>Service: Tính miền thanh giá trên tập đã lọc danh mục và tiêu chí khác
    Service->>Service: Lọc theo giá sau giảm trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc, miền thanh giá và tham số phân trang
    Note over Route: Render catalog/_public/quick_add.html trên thẻ còn hàng có tùy chọn
    Route-->>Client: HTML 200, catalog/storefront/products/search.html
    Note over Client,Route: page không hợp lệ về 1; xóa bộ lọc giữ q
    opt Khách mở danh mục từ footer qua HTMX
        Client->>Client: Chèn nội dung danh sách cùng CSS và JS bộ lọc vào main-content
        Client->>Client: Cập nhật URL giữ query và cuộn đầu trang
    end
```

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
