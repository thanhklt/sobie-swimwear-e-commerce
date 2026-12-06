# C06 — GET /api/v1/catalog/staff/products

Danh sách lọc theo từ khóa, danh mục và trạng thái, 20 sản phẩm mỗi trang. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: GET /api/v1/catalog/staff/products
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò khi CATALOG_DEMO tắt
        Route-->>Client: HTML 403
    end
    break Bộ lọc hoặc số trang sai
        Route-->>Client: HTML 400
    end
    Route->>Service: list_staff_products(StaffProductListQuery)
    Service->>Repo: search_products với staff=True
    Repo->>DB: SELECT sản phẩm theo từ khóa, trạng thái và EXISTS trên product_category
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Danh sách phân trang và bộ lọc
    Route-->>Client: HTML 200, staff/products.html trong portal chung
```
