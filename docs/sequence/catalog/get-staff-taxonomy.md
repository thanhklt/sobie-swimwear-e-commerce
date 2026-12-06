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
    Client->>Session: GET /api/v1/catalog/staff/taxonomy/{kind}?q=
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
    Route->>Service: get_taxonomy_page(kind, q đã chuẩn hóa)
    alt Tab Bộ sưu tập
        Service->>Repo: list_staff_collections(db)
        Repo->>DB: SELECT toàn bộ bộ sưu tập, banner và vị trí trang chủ
    end
    opt Tab Danh mục hoặc có từ khóa q
        Service->>Repo: list_taxonomy(db, kind, q)
        Repo->>DB: SELECT tên mục, lọc ILIKE nếu có q
    end
    Service->>Repo: list_taxonomy_product_counts(db, kind)
    Repo->>DB: COUNT liên kết theo mục từ product_category hoặc product_collection
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Danh sách của loại được chọn
    Route-->>Client: HTML 200, staff/taxonomy.html trong portal chung
    Note over Client: Khối trang chủ hiển thị các bộ đã chọn kể cả khi lọc q. Tab Bộ sưu tập có ảnh xem trước, form multipart và khối Hiển thị trên trang chủ (n/5)
    Note over Client: Kéo thả hoặc dùng Lên/Xuống/Gỡ/Thêm, chỉnh toàn bộ danh sách trước khi lưu
```
