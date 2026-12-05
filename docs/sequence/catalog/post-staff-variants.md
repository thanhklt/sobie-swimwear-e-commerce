# C14 — POST /api/v1/catalog/staff/products/{product_key}/variants

Nhận `size_key` lặp. Với sản phẩm và size hợp lệ, trả 503 do chưa khởi tạo được tồn kho trong cùng transaction. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/variants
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
    Route->>Route: VariantBatchForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: create_variants(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa sản phẩm và truy vấn size được chọn
    Repo->>DB: SELECT FOR UPDATE trên sản phẩm và SELECT size
    Repo-->>Service: Sản phẩm và size hoặc lỗi 404
    Service->>Service: Dừng với 503 khi chưa tích hợp khởi tạo tồn kho
    Service->>Service: Rollback transaction
    Note over Service: Bỏ qua DEL khi rollback. Khi có nhánh ghi thành công, DEL catalog:products sau commit.
    Service-->>Route: CatalogError, không ghi dữ liệu
    Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
```
