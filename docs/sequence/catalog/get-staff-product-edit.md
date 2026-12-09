# C09 — GET /api/v1/catalog/staff/products/{product_key}/edit

Nếu sản phẩm đã có biến thể trên phiếu nhập xác nhận, form thông tin chỉ cho sửa mô tả. Nhân viên vẫn có thể đổi trạng thái bán và đặt giá bán theo size bằng các form tương ứng. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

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
    break Thiếu phiên
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò
        Route-->>Client: HTML 403
    end
    break product_key sai định dạng
        Route-->>Client: HTML 400
    end
    Route->>Service: get_product_editor(product_key)
    Service->>Repo: Đọc sản phẩm, biến thể kèm variant_quantity, gallery và liên kết danh mục/bộ sưu tập
    Repo->>DB: SELECT theo product_key, product_category và product_collection
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    participant Inventory as inventory.facade
    Service->>Inventory: Kiểm tra phiếu CONFIRMED theo các biến thể trong cùng session
    alt Sản phẩm tồn tại
        Service-->>Route: Context của form
        Route-->>Client: HTML 200, staff/edit.html trong portal chung, danh mục và bộ sưu tập có link chỉ đọc
    else Sản phẩm không tồn tại
        Service-->>Route: CatalogError 404
        Route-->>Client: HTML 404
    end
```
