# C10 — POST /api/v1/catalog/staff/products/{product_key}/edit

Cập nhật thông tin và bộ sưu tập. Đổi cấu trúc sản phẩm có phiếu nhập đã xác nhận trả 409. Sửa mô tả vẫn được. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/edit
    break Origin thiếu hoặc không hợp lệ
        Session-->>Client: HTTP 403
    end
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên khi CATALOG_DEMO tắt
        Route-->>Client: HTML 401 có liên kết đăng nhập portal
    end
    break Sai vai trò khi CATALOG_DEMO tắt
        Route-->>Client: HTML 403
    end
    Route->>Route: Kiểm tra khóa trên path và đọc form
    Route->>Route: ProductUpdate.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: update_product(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: lock_references và find_product_by_key
    Repo->>DB: SELECT FOR KEY SHARE trên phân loại trước SELECT FOR UPDATE trên sản phẩm
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    participant Inventory as Inventory service
    Service->>Inventory: Kiểm tra phiếu CONFIRMED khi đổi cấu trúc, sau khi khóa sản phẩm
    Service->>Repo: Kiểm tra trùng tên khi đổi cấu trúc hợp lệ
    Repo->>DB: SELECT biến thể và kiểm tra tên dưới khóa advisory
    Service->>Repo: update_product và thay bộ sưu tập khi đổi cấu trúc hợp lệ
    Repo->>DB: Lưu thay đổi
    alt Thành công
        Service->>Service: Commit transaction
        alt Thay đổi nhóm điều hướng của sản phẩm ACTIVE
            Service->>Redis: DEL catalog:products catalog:taxa
        else Thay đổi khác
            Service->>Redis: DEL catalog:products
        end
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa sản phẩm?saved=1
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
