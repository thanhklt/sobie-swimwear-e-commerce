# C12 — POST /api/v1/catalog/staff/products/{product_key}/delete

Nhận `confirm=yes`. Sản phẩm đã tìm thấy trả 503 do chưa kiểm tra được đơn, nhập kho, tồn và khuyến mãi. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/delete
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
    Route->>Route: ConfirmForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: delete_product(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: find_product_by_key với lock=True
    Repo->>DB: SELECT FOR UPDATE trên sản phẩm
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    Service->>Service: Dừng với 503 khi chưa xác minh được ràng buộc giao dịch
    Service->>Service: Rollback transaction
    Note over Service: Bỏ qua DEL khi rollback. Khi có nhánh ghi thành công, DEL catalog:products catalog:taxa sau commit.
    Service-->>Route: CatalogError, không ghi dữ liệu
    Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
```
