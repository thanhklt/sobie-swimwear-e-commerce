# C11 — POST /api/v1/catalog/staff/products/{product_key}/status

Nhận `status=ACTIVE|INACTIVE`. Mở bán thiếu biến thể, giá hoặc ảnh trả 409. Sản phẩm đã có biến thể trả 503 do chưa kiểm tra được lịch sử nhập. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    Client->>Session: POST /api/v1/catalog/staff/products/{product_key}/status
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
    Route->>Route: ProductStatusForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: change_product_status(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa sản phẩm, đọc biến thể
    Repo->>DB: SELECT FOR UPDATE và SELECT biến thể
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    Service->>Repo: update_product khi đủ điều kiện
    Repo->>DB: UPDATE trạng thái và thời điểm sửa
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products catalog:taxa
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa sản phẩm?saved=1
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
