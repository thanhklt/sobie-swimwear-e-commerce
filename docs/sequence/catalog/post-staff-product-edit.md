# C10 — POST /portal/catalog/products/{product_key}/edit

Cập nhật tên, mô tả và giới tính. Đổi tên hoặc giới tính của sản phẩm có phiếu nhập đã xác nhận trả 409. Sửa mô tả vẫn được. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

Form nhận một danh mục. Khi đổi danh mục, giao dịch kiểm tra tất cả size của sản phẩm và từ chối nếu có size ngoài loại của danh mục đích.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    Note over Client: Khi lỗi, giữ tab, bộ lọc, trang và dữ liệu form đã nhập
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_products
    participant Service as catalog.services.products
    participant Repo as catalog.repository.products
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST /portal/catalog/products/{product_key}/edit
    break Origin thiếu hoặc không hợp lệ
        Session-->>Client: HTTP 403
    end
    Session->>Route: Xác thực portal_session và chuyển yêu cầu
    break Thiếu phiên
        Route-->>Client: HTML 401 có liên kết đăng nhập portal
    end
    break Sai vai trò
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
    Service->>Repo: read_a_product_by_key với khóa sản phẩm
    Repo->>DB: SELECT FOR UPDATE trên sản phẩm
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    participant Inventory as Inventory service
    Service->>Inventory: Kiểm tra phiếu CONFIRMED khi đổi cấu trúc, sau khi khóa sản phẩm
    Service->>Repo: Kiểm tra trùng tên khi đổi cấu trúc hợp lệ
    Repo->>DB: SELECT biến thể và kiểm tra tên dưới khóa advisory
    Service->>Repo: update_a_product
    Repo->>DB: Lưu thay đổi
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa với tab=product, saved=1 và bộ lọc hiện tại
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Note over Route: Tên trùng trả 409 và hiện lỗi tại ô Tên sản phẩm.
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
