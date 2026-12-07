# C17 — GET /api/v1/catalog/staff/taxonomy/{kind}

Loại hợp lệ gồm `categories` và `collections`. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Note over Client: Đổi ô Sắp xếp tự requestSubmit form GET cùng từ khóa hiện có. Bỏ lọc mở URL danh sách không có q/sort, trở về Tên A–Z.
    Client->>Session: GET /api/v1/catalog/staff/taxonomy/{kind}?q=...&sort=name_asc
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
    Route->>Route: TaxonomyListQuery kiểm tra q và sort (name_asc/name_desc/count_asc/count_desc)
    break sort không hợp lệ
        Route-->>Client: HTML 400, Sắp xếp không hợp lệ
    end
    Route->>Service: get_taxonomy_page(kind, q đã chuẩn hóa, sort)
    alt Tab Bộ sưu tập
        Service->>Repo: list_staff_collections(db)
        Repo->>DB: SELECT toàn bộ bộ sưu tập, banner và vị trí trang chủ
    end
    opt Tab Danh mục hoặc có từ khóa q
        Service->>Repo: list_taxonomy(db, kind, q)
        Repo->>DB: SELECT tên mục, lọc ILIKE nếu có q
    end
    opt Tab Danh mục
        Service->>Repo: Danh mục đầy đủ và search_products(db, sort=name_asc, staff=True)
        Repo->>DB: SELECT sản phẩm mọi trạng thái, ảnh và danh mục đang liên kết
        Service->>Repo: list_taxonomy(db, collections) và product_taxa(db, collections, product_keys)
        Repo->>DB: SELECT bộ sưu tập và các liên kết product_collection
        Note over Client: Nút Thêm danh mục mở dialog nhập tên và tick sản phẩm. Tìm tên/mã và lọc danh mục ngay trong popup, giữ các checkbox đã chọn.
        Note over Client: Bộ lọc Bộ sưu tập kết hợp tìm tên/mã và Danh mục, chỉ thay các dòng hiển thị. Nhân viên tự tick; đổi bộ lọc giữ lựa chọn kể cả dòng ẩn. Gửi các product_key đang tick khi lưu.
        Note over Client: Hai lựa chọn Chưa thuộc... kiểm tra danh sách liên kết rỗng của từng loại; chọn cả hai lấy giao các sản phẩm chưa được gắn. Tất cả vẫn gồm cả sản phẩm có và không có liên kết.
    end
    Service->>Repo: list_taxonomy_product_counts(db, kind)
    Repo->>DB: COUNT liên kết theo mục từ product_category hoặc product_collection
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service->>Service: Gắn số sản phẩm, sắp xếp bảng theo tên hoặc số lượng; bằng số lượng thì tên A–Z
    Service-->>Route: Danh sách của loại được chọn
    Route-->>Client: HTML 200, staff/taxonomy.html trong portal chung
    Note over Client: Form giữ q và sort. Bỏ lọc hiện khi có từ khóa hoặc sort khác name_asc. Khối trang chủ hiển thị đủ các bộ đã chọn và giữ thứ tự đã lưu, độc lập với lọc/sắp xếp bảng.
    Note over Client: Kéo thả hoặc dùng Lên/Xuống/Gỡ/Thêm, chỉnh toàn bộ danh sách trước khi lưu
```
