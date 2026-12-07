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
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò khi CATALOG_DEMO tắt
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
        Repo->>DB: SELECT danh mục phù hợp với tên
        Service->>Repo: list_taxonomy_product_counts(db, categories)
        Repo->>DB: COUNT liên kết theo danh mục trong product_category
        Service->>Service: Gắn tổng thành viên, lọc theo số lượng và sắp xếp
        Note over Service: Mặc định giảm dần theo số lượng, tên A–Z gấp dấu rồi khóa tăng dần. Dùng danh mục đầu tiên khi chưa chọn hoặc lựa chọn nằm ngoài kết quả.
    else Tab Bộ sưu tập
        Service->>Repo: list_staff_collections(db)
        Repo->>DB: SELECT toàn bộ bộ sưu tập, banner và vị trí trang chủ
        opt Có từ khóa
            Service->>Repo: list_taxonomy(db, collections, q)
            Repo->>DB: SELECT các khóa bộ sưu tập có tên phù hợp
        end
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
    Service->>Repo: Nạp danh sách danh mục đầy đủ và search_products cho popup tạo
    Repo->>DB: SELECT sản phẩm mọi trạng thái, ảnh và danh mục đang liên kết
    Service->>Repo: Bộ sưu tập đầy đủ và product_taxa(db, collections, product_keys)
    Repo->>DB: SELECT bộ sưu tập và các liên kết product_collection
    Note over Client: Hai tab dùng popup nhập tên và tick sản phẩm; Bộ sưu tập có thêm banner bắt buộc và mô tả. Tìm tên/mã và lọc danh mục/bộ sưu tập chỉ thay các dòng hiển thị, giữ checkbox kể cả dòng ẩn.
    Note over Client: Hai lựa chọn Chưa thuộc... kiểm tra danh sách liên kết rỗng của từng loại; chọn cả hai lấy giao các sản phẩm chưa được gắn. Gửi các product_key đang tick khi lưu.
    Service-->>Route: Dữ liệu của loại mục và popup tạo
    Route-->>Client: HTML 200, staff/taxonomy.html trong portal chung
    Note over Client: Bộ lọc hai khung độc lập. Đổi mục hoặc bộ lọc sản phẩm đưa khung phải về trang 1. Tiêu đề dùng số thành viên và chân bảng dùng tổng sau lọc.
    Note over Client: Khối Trang chủ ở trên cùng, giữ đủ các bộ theo thứ tự đã lưu. Có thể kéo thả hoặc dùng Lên/Xuống/Gỡ/Thêm trước khi lưu.
```
