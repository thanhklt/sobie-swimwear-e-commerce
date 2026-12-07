# C20 — POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/delete

Nhận `confirm=yes`. Khóa ngoại CASCADE dọn liên kết khi xóa danh mục hoặc bộ sưu tập. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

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
    Note over Client: Hộp xác nhận nêu tên mục và cho biết các sản phẩm vẫn tồn tại.
    Client->>Session: POST /api/v1/catalog/staff/taxonomy/{kind}/{key}/delete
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
    Route->>Service: delete_taxonomy(kind, key, body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa theo loại và khóa mục
    Repo->>DB: pg_advisory_xact_lock, SELECT FOR UPDATE
    Repo-->>Service: Mục hiện có hoặc lỗi 404
    Service->>Repo: delete_taxonomy
    Repo->>DB: DELETE mục, CASCADE dọn liên kết trong product_category hoặc product_collection
    Note over Service,DB: Nếu yêu cầu thêm commit trước, CASCADE dọn cả liên kết mới. Nếu xóa commit trước, yêu cầu thêm gặp lỗi mục không tồn tại.
    Note over Repo,DB: Xóa bộ đang lên Trang chủ giải phóng vị trí. Các bộ còn lại giữ số vị trí đã lưu.
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:taxa catalog:products
        opt Xóa bộ sưu tập có banner do ứng dụng quản lý
            Service->>Repo: Kiểm tra ảnh còn tham chiếu qua _remove_unused_banner
            Repo->>DB: SELECT collection theo URL ảnh
            Service->>Files: Dọn ảnh trong thư mục nếu hết tham chiếu
        end
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect về hai khung với các bộ lọc, page=1 và deleted=1, bỏ khóa đã xóa
        Note over Client,Route: Danh sách chọn mục phù hợp đầu tiên hoặc hiển thị trạng thái rỗng
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
