# C13 — POST /api/v1/catalog/staff/products/{product_key}/gallery

Nhận danh sách `gallery_key` tùy chọn, `image_url`, `order_no`. Ảnh đã lưu phải thuộc sản phẩm. Thay cả bộ ảnh trong một transaction. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/gallery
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
    Route->>Route: GalleryForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: replace_gallery(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa sản phẩm và kiểm tra biến thể
    Repo->>DB: SELECT FOR UPDATE và SELECT biến thể
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    participant Inventory as Inventory service
    Service->>Inventory: Kiểm tra phiếu CONFIRMED sau khi khóa sản phẩm, trả 409 nếu có
    Service->>Repo: list_gallery
    Repo->>DB: SELECT các ảnh của sản phẩm
    Repo-->>Service: Ảnh và khóa hiện có
    Service->>Service: Kiểm tra quyền sở hữu ảnh, URL thay thế và ảnh cuối cùng
    Service->>Repo: replace_gallery với các khóa ảnh được giữ
    Repo->>DB: DELETE bộ cũ và INSERT bộ mới theo thứ tự
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa sản phẩm?saved=1
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
