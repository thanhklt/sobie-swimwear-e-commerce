# C17 — GET /api/v1/catalog/staff/taxonomy/{kind}

Loại hợp lệ gồm `categories` và `collections`. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

Hai loại dùng bố cục hai khung. Khung trái nhận `q`, `availability` (`all`, `with_products`, `empty`) và `sort` (mặc định `count_desc`). Bộ sưu tập nhận thêm `home` (`all`, `shown`, `hidden`) và `collection_page`. Khung phải nhận `category_key` hoặc `collection_key`, `product_q`, `product_status` (`all`, `active`, `inactive`) và `page`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Note over Client: Đổi ô Sắp xếp tự gửi form GET cùng từ khóa. Bỏ lọc khôi phục mặc định của loại mục.
    Client->>Session: GET /api/v1/catalog/staff/taxonomy/{kind} với tham số lọc
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò
        Route-->>Client: HTML 403
    end
    break kind không hỗ trợ
        Route-->>Client: HTML 404
    end
    Route->>Route: Kiểm tra query có kiểu và chuẩn hóa từ khóa
    break Bộ lọc không hợp lệ
        Route-->>Client: HTML 400 kèm lỗi theo trường
    end
    Route->>Service: get_taxonomy_page với tham số đã xác thực
    alt Tab Danh mục
        Service->>Repo: list_taxonomy(db, categories, q)
        Repo->>DB: SELECT danh mục và loại size phù hợp với tên
        opt Danh sách trái được lọc theo từ khóa
            Service->>Repo: list_taxonomy(db, categories) cho bộ lọc của ngăn chuyển
            Repo->>DB: SELECT mọi danh mục và loại size
        end
        Service->>Repo: list_taxonomy_product_counts(db, categories)
        Repo->>DB: COUNT theo product_category_key trên catalog.product
        Service->>Service: Gắn tổng thành viên, lọc theo số lượng và sắp xếp
        Note over Service: Mặc định giảm dần theo số lượng, tên A–Z gấp dấu rồi khóa tăng dần. Dùng danh mục đầu tiên khi chưa chọn hoặc lựa chọn nằm ngoài kết quả.
    else Tab Bộ sưu tập
        Service->>Repo: list_staff_collections(db)
        Repo->>DB: SELECT toàn bộ bộ sưu tập, banner và vị trí trang chủ
        opt Có từ khóa
            Service->>Repo: list_taxonomy(db, collections, q)
            Repo->>DB: SELECT các khóa bộ sưu tập có tên phù hợp
        end
        Service->>Repo: list_taxonomy(db, categories) cho các bộ lọc danh mục
        Repo->>DB: SELECT mọi danh mục và loại size
        Service->>Repo: search_products(db, sort=name_asc, staff=True) cho popup tạo
        Repo->>DB: SELECT sản phẩm mọi trạng thái, ảnh và danh mục đang liên kết
        opt Có sản phẩm
            Service->>Repo: product_taxa(db, collections, product_keys)
            Repo->>DB: SELECT các liên kết product_collection
        end
        Note over Service: Popup dùng danh sách đầy đủ của danh mục và bộ sưu tập để lọc sản phẩm.
        Service->>Repo: list_taxonomy_product_counts(db, collections)
        Repo->>DB: COUNT liên kết theo bộ sưu tập trong product_collection
        Service->>Service: Gắn tổng thành viên, sắp xếp, lọc số lượng và Trang chủ trước khi chia trang 7 bộ
        Note over Service: Sắp xếp mặc định theo số lượng giảm dần, tên A–Z gấp dấu rồi khóa. Mở trang trái có bộ đã chọn nếu còn khớp, hoặc chọn bộ đầu tiên của trang trái hiện tại.
    end
    opt Có mục được chọn
        Service->>Repo: search_taxonomy_products theo khóa mục, tên hoặc mã, trạng thái và trang
        Repo->>DB: COUNT kết quả sau lọc và SELECT tối đa 10 sản phẩm cùng giá
        DB-->>Repo: Kết quả trang và tổng sau lọc
        Repo-->>Service: Sản phẩm và thông tin phân trang
    end
    Note over Client: Popup Danh mục chỉ có tên và loại size. Ngăn chuyển dùng danh mục khác cùng loại size làm bộ lọc.
    Note over Client: Popup Bộ sưu tập có tên, banner, mô tả và danh sách sản phẩm. Tìm theo tên/mã, lọc theo danh mục, bộ sưu tập hoặc Chưa thuộc bộ sưu tập nào giữ checkbox, kể cả dòng ẩn.
    Service-->>Route: Dữ liệu của loại mục và popup tạo
    Route-->>Client: HTML 200, staff/taxonomy.html trong portal chung
    Note over Client: Bộ lọc hai khung độc lập. Đổi mục hoặc bộ lọc sản phẩm đưa khung phải về trang 1. Tiêu đề dùng số thành viên và chân bảng dùng tổng sau lọc.
    Note over Client: Khối Trang chủ ở trên cùng, giữ đủ các bộ theo thứ tự đã lưu. Có thể kéo thả hoặc dùng Lên/Xuống/Gỡ/Thêm trước khi lưu.
```
