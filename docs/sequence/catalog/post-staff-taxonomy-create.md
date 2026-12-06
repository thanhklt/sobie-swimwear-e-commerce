# C18 — POST /api/v1/catalog/staff/taxonomy/{kind}

Bộ sưu tập nhận `name`, ảnh `banner_image` bắt buộc và `banner_description` tùy chọn qua multipart. Các loại khác nhận `name`. Loại không hỗ trợ trả 404, tên trùng trả 409. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.staff_router
    participant Service as CatalogService
    participant Repo as CatalogRepository
    participant DB as PostgreSQL
    participant Redis
    participant Files as Thư mục ảnh bộ sưu tập
    Client->>Session: POST /api/v1/catalog/staff/taxonomy/{kind}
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
    Route->>Route: CollectionCreateForm cho Bộ sưu tập multipart, TaxonomyNameForm cho loại khác
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ tên đã nhập; thiếu ảnh báo Vui lòng chọn ảnh banner tại ô ảnh
    end
    Route->>Service: create_taxonomy(kind, body)
    opt Tạo bộ sưu tập
        Service->>Service: Kiểm chữ ký JPEG, PNG, WebP và giới hạn 5 MB
        Service->>Files: Ghi ảnh tên UUID
    end
    Service->>Service: Mở transaction
    Service->>Service: Kiểm tra giới hạn tên theo loại
    Service->>Repo: Khóa tên theo loại và tìm trùng tên
    Repo->>DB: pg_advisory_xact_lock và SELECT tên
    Service->>Repo: insert_collection với URL ảnh hoặc insert_taxonomy khi tên chưa tồn tại
    Repo->>DB: INSERT mục phân loại
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:taxa catalog:products
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới danh sách phân loại cùng loại?saved=1
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        opt Đã ghi ảnh mới
            Service->>Files: Xóa ảnh vừa ghi
        end
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
