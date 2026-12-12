# C19 — POST /portal/catalog/taxonomy/{kind}/{key}/edit

Bộ sưu tập dùng multipart với `name`, tệp `banner_image` tùy chọn và `banner_description`. Khi không chọn tệp mới, biểu mẫu giữ ảnh đã lưu. Danh mục nhận `name` và `size_type`. Nhân viên có thể sửa mục đang liên kết với sản phẩm đã nhập kho. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

Nếu đổi loại size, giao dịch kiểm tra size của mọi biến thể của danh mục trước khi cập nhật. Lỗi trả 409 và giữ dữ liệu cũ.

```mermaid
sequenceDiagram
    actor Client as Nhân viên
    participant Session as SessionMiddleware
    participant Route as catalog.routers.portal_taxonomy
    participant Service as catalog.services.taxonomy
    participant Repo as catalog.repository.taxonomy
    participant DB as PostgreSQL
    participant Redis
    participant Files as Thư mục ảnh bộ sưu tập
    Client->>Session: POST /portal/catalog/taxonomy/{kind}/{key}/edit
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
    Note over Route: Biểu mẫu sửa trong menu ⋯ gửi kèm các tham số của hai khung.
    Route->>Route: CollectionForm cho Bộ sưu tập multipart, CategoryEditForm cho Danh mục
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: rename_taxonomy(kind, key, body)
    Service->>Service: Kiểm tra giới hạn tên theo loại
    opt Có ảnh mới
        Service->>Service: Kiểm chữ ký ảnh và giới hạn 5 MB
        Service->>Files: Ghi ảnh tên UUID
    end
    Service->>Service: Mở transaction
    Service->>Repo: Khóa tên theo loại và khóa mục
    Repo->>DB: pg_advisory_xact_lock, SELECT FOR UPDATE trên mục phân loại
    Service->>Repo: Kiểm tra trùng tên rồi update_a_collection hoặc update_taxonomy nếu hợp lệ
    Repo->>DB: SELECT tên và UPDATE mục phân loại
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:taxa catalog:products
        opt Thay banner cũ
            Service->>Repo: Kiểm tra ảnh cũ còn tham chiếu
            Repo->>DB: SELECT collection theo URL ảnh
            Service->>Files: Dọn ảnh cũ trong thư mục nếu hết tham chiếu
        end
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect về hai khung với khóa đã sửa, tham số lọc, trang và saved=1
        Note over Client,Route: Trang danh sách chọn mục còn phù hợp nếu tên mới nằm ngoài kết quả lọc.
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
