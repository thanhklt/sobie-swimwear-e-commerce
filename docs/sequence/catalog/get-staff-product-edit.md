# C09 — GET /portal/catalog/products/{product_key}/edit

Nếu sản phẩm đã có biến thể trên phiếu nhập xác nhận, form thông tin chỉ cho sửa mô tả và danh mục tương thích. Nhân viên vẫn có thể đổi trạng thái bán và sửa giá của size đã có trong khung "Biến thể và giá theo size". Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.products
    participant DB as PostgreSQL
    Client->>Session: GET /portal/catalog/products/{product_key}/edit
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
    Route->>Service: list_staff_products với bộ lọc và trang hiện tại
    Service-->>Route: Danh sách phân trang
    Route->>Service: get_product_editor(product_key)
    Service->>Repo: Đọc sản phẩm, biến thể kèm giá và tồn kho, gallery, danh mục, loại size và liên kết bộ sưu tập
    Repo->>DB: SELECT theo product_key, product_category_key và product_collection
    DB-->>Repo: Kết quả
    Repo-->>Service: Dữ liệu catalog
    participant Inventory as inventory.facade
    Service->>Inventory: Kiểm tra phiếu CONFIRMED theo các biến thể trong cùng session
    alt Sản phẩm tồn tại
        Service->>Service: Ghép từng size của danh mục với trạng thái đã có biến thể và giá hiện tại
        Service-->>Route: Context của form
        Route-->>Client: HTML 200, catalog/portal/products/list.html mở tab đã chọn bên cạnh danh sách
        Note over Route,Client: Size đã có hiện giá hiện tại. Sau nhập kho chỉ khóa các size chưa có biến thể.
    else Sản phẩm không tồn tại
        Service-->>Route: CatalogError 404
        Route-->>Client: HTML 404
    end
```
