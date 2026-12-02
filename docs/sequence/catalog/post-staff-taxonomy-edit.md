# C19 — POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/edit

Nhận `name`. Mục đang liên kết với sản phẩm có biến thể trả 503 khi chưa kiểm tra được lịch sử nhập. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    Client->>Session: POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/edit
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
    Route->>Route: TaxonomyNameForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: rename_taxonomy(kind, key, body)
    Service->>Service: Mở transaction
    Service->>Service: Kiểm tra giới hạn tên theo loại
    Service->>Repo: Khóa tên theo loại, khóa mục và đọc sản phẩm liên kết
    Repo->>DB: pg_advisory_xact_lock, SELECT FOR UPDATE trên mục phân loại
    Service->>Repo: Khóa từng sản phẩm liên kết theo thứ tự khóa và kiểm tra biến thể
    Repo->>DB: SELECT FOR UPDATE trên sản phẩm và SELECT biến thể
    Service->>Repo: Kiểm tra trùng tên rồi update_taxonomy nếu hợp lệ
    Repo->>DB: SELECT tên và UPDATE mục phân loại
    alt Thành công
        Service->>Service: Commit transaction
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới danh sách phân loại cùng loại?saved=1
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
```
