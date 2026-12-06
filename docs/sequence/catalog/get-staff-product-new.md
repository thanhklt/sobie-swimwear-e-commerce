# C07 — GET /api/v1/catalog/staff/products/new

Mở mẫu tạo sản phẩm. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: GET /api/v1/catalog/staff/products/new
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò khi CATALOG_DEMO tắt
        Route-->>Client: HTML 403
    end
    Route->>Service: get_new_product_page()
    Service->>Repo: list_taxonomy
    Repo->>DB: SELECT giới tính và size đã seed
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Một giới tính bắt buộc và ít nhất một size
    Route-->>Client: HTML 200, staff/edit.html trong portal chung
```
