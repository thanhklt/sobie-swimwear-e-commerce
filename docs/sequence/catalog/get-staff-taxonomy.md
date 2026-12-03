# C17 — GET /api/v1/catalog/staff/taxonomy/{kind}

Loại hợp lệ gồm `categories`, `collections`, `genders`, `sizes`. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: GET /api/v1/catalog/staff/taxonomy/{kind}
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
    Route->>Service: get_taxonomy_page(kind)
    alt Tab Bộ sưu tập
        Service->>Repo: list_staff_collections(db)
        Repo->>DB: SELECT tên, ảnh và mô tả banner
    else Tab khác
        Service->>Repo: list_taxonomy(db, kind)
        Repo->>DB: SELECT mục phân loại theo tên
    end
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Danh sách của loại được chọn
    Route-->>Client: HTML 200, staff/taxonomy.html
    Note over Client: Tab Bộ sưu tập có ảnh xem trước và form multipart
```
