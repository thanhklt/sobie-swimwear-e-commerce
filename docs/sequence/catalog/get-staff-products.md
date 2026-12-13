# C06 — GET /portal/catalog/products

Danh sách lọc theo từ khóa, danh mục và trạng thái, 20 sản phẩm mỗi trang. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.products
    participant DB as PostgreSQL
    Client->>Session: GET /portal/catalog/products
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới portal login
    end
    break Sai vai trò
        Route-->>Client: HTML 403
    end
    break Bộ lọc hoặc số trang sai
        Route-->>Client: HTML 400
    end
    Route->>Service: list_staff_products(StaffProductListQuery)
    Service->>Repo: read_products với staff=True
    Repo->>DB: SELECT sản phẩm theo từ khóa, trạng thái và product_category_key trên catalog.product
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    Service-->>Route: Danh sách phân trang và bộ lọc
    opt Có kết quả
        Route->>Service: get_product_editor cho sản phẩm đầu trang
        Service-->>Route: Chi tiết và quyền chỉnh sửa theo phiếu nhập
    end
    Route-->>Client: HTML 200, list.html chứa danh sách và chi tiết hoặc trạng thái rỗng
    Note over Route,Client: HTMX thay vùng #products và lưu URL vào lịch sử
```
