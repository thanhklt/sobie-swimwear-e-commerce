# C09 — GET /api/v1/catalog/staff/products/{product_key}/edit

Sản phẩm đã có biến thể chỉ sửa được mô tả trong phạm vi demo. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: GET /api/v1/catalog/staff/products/{product_key}/edit
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò khi CATALOG_DEMO tắt
        Route-->>Client: HTML 403
    end
    break product_key sai định dạng
        Route-->>Client: HTML 400
    end
    Route->>Service: get_product_editor(product_key)
    Service->>Repo: Đọc sản phẩm, biến thể, gallery và phân loại
    Repo->>DB: SELECT theo product_key và tải các lựa chọn của form
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    alt Sản phẩm tồn tại
        Service-->>Route: Context của form
        Route-->>Client: HTML 200, staff/edit.html
    else Sản phẩm không tồn tại
        Service-->>Route: CatalogError 404
        Route-->>Client: HTML 404
    end
```
