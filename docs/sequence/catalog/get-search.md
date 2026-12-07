# C03 — GET /api/v1/catalog/search

Trả HTML với `Cache-Control: private, no-cache`. `q` là tùy chọn. Sau khi cắt khoảng trắng ở hai đầu, hệ thống tự lấy 100 ký tự đầu nếu `q` còn dài hơn 100 ký tự. Khi thiếu `q` hoặc từ khóa rỗng sau khi cắt khoảng trắng, truy vấn lấy toàn bộ sản phẩm hợp lệ theo bộ lọc.

`exclude_accessories` mặc định là `false`. Giá trị `true` loại sản phẩm có liên kết tới "Phụ kiện", kể cả sản phẩm còn thuộc danh mục khác. Đổi bộ lọc, sắp xếp và chuyển trang giữ `q`, `exclude_accessories` và `best_sellers`. "Xóa bộ lọc" mở `/api/v1/catalog/search` không tham số.

Các checkbox Danh mục và Bộ sưu tập tự gửi form, mỗi giá trị theo tên ứng với một `category` hoặc `collection`. Hai tiêu chí cho phép lặp và áp dụng OR trong từng tiêu chí, AND giữa các tiêu chí. Sản phẩm chỉ được đếm một lần nếu thuộc bất kỳ danh mục đã chọn. Sản phẩm chưa có danh mục vẫn xuất hiện khi bộ lọc danh mục trống. `gender` và `size` gửi một tên. `group` hợp lệ giới hạn tên sản phẩm theo mẫu nhóm và danh mục Phụ kiện. Tên hoặc slug lạ bị bỏ qua. Sắp xếp và phân trang giữ bộ lọc đang chọn.

`best_sellers=week` giới hạn tập kết quả vào 10 sản phẩm hợp lệ đầu tiên theo hạng trong top 15. Các bộ lọc kết hợp theo AND trong tập đó. Khi thiếu `sort`, kết quả giữ hạng tuần trong mỗi nhóm tồn kho. Chip bán chạy có liên kết bỏ riêng bộ lọc này.

Sản phẩm còn hàng được xếp trước sản phẩm hết hàng theo mọi tiêu chí, trước khi phân trang. Giá trên thẻ, sắp xếp "Giá tăng/giảm dần", lọc khoảng giá và miền thanh giá đều dùng giá thấp nhất sau khuyến mãi theo sản phẩm (`ROUND_HALF_UP`), khóa phụ `product_id ASC` (dev chốt D-Q9 03/12/2026). Thẻ hiện giá gốc gạch ngang, nhãn `-x%` và nhãn "Hết hàng" như trang chủ.

Tiêu đề và breadcrumb cố định "Tìm kiếm nâng cao" và `Trang chủ / Tìm kiếm nâng cao`.

```mermaid
sequenceDiagram
    actor Client as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant Shopping as shopping.service
    participant ShoppingRepo as shopping.repository
    participant Route as catalog.router
    participant Service as CatalogService
    participant Reporting as reporting.facade
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    Client->>Route: GET /api/v1/catalog/search (category và collection có thể lặp)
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
        Service->>Repo: home_product_rows(db, 10, product_ids)
        Repo->>DB: Lọc sản phẩm và biến thể hợp lệ rồi cắt 10 theo hạng
        Service->>Repo: Đọc phân loại và tìm trong tối đa 10 sản phẩm
        Repo->>DB: Lọc và sắp xếp bằng SQL theo tiêu chí nhận được
        Service->>Repo: get_stock(db, variant_keys)
        Repo->>DB: SELECT variant_quantity FROM catalog.variant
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
            Service->>Repo: Đọc phân loại, banner và nhóm điều hướng
            Repo->>DB: SELECT theo từng tập
            Repo-->>Service: Phân loại vừa đọc
            Service->>Redis: SET catalog:taxa EX 3600
        end
        Service->>Service: Chuẩn hóa tên phân loại và bỏ qua tên lạ
        alt Có group hợp lệ nhưng thiếu danh mục Phụ kiện
            Service->>Service: Dùng tập rỗng
        else Có thể lọc danh sách
            Service->>Redis: GET catalog:products
            opt Thiếu key, thiếu variants, payload hỏng hoặc GET lỗi
                Service->>Repo: Dựng toàn bộ danh sách sản phẩm đang bán hợp lệ
                Repo->>DB: SELECT tập sản phẩm, biến thể hợp lệ theo thứ tự size, giá, ảnh, các danh mục và bộ sưu tập
                Repo-->>Service: Danh sách vừa đọc
                Service->>Repo: get_stock(db, variant_keys)
                Repo->>DB: SELECT variant_quantity FROM catalog.variant
                Service->>Service: Bổ sung khuyến mãi và tồn hiện tại
                Service->>Redis: SET catalog:products gồm categories và variants EX 3600
            end
            Service->>Service: Lọc và xếp bằng Python, còn hàng trước rồi tiêu chí đang chọn, khóa phụ product_id ASC
            Service->>Service: Lấy tùy chọn thêm nhanh từ variants của từng dòng
        end
    end
    Note over Service,Redis: GET/SET lỗi ghi log cảnh báo. Dùng dữ liệu vừa đọc từ DB sau cache miss.
    Service->>Service: Tính miền thanh giá trên tập đã lọc danh mục và tiêu chí khác
    Service->>Service: Lọc theo giá sau giảm trên thẻ, đếm và phân trang 12 sản phẩm
    Service-->>Route: Kết quả, bộ lọc, miền thanh giá và tham số phân trang
    Note over Route: Render quick_add.html trên thẻ còn hàng có tùy chọn
    Route-->>Client: HTML 200, search.html
    Note over Client,Route: page không hợp lệ về 1; xóa bộ lọc giữ q và exclude_accessories; chip phụ kiện bỏ riêng tiêu chí này
    opt Khách mở danh mục từ footer qua HTMX
        Client->>Client: Chèn nội dung danh sách cùng CSS và JS bộ lọc vào main-content
        Client->>Client: Cập nhật URL giữ query và cuộn đầu trang
    end
```

Thẻ sản phẩm dùng giá nhỏ nhất và lớn nhất của biến thể hợp lệ, cùng khoảng giá sau giảm nếu có khuyến mãi. Chỉ hiện “Từ” khi các giá đang hiển thị khác nhau.
