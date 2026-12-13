# C20 — POST /portal/catalog/taxonomy/{kind}/{key}/delete

Nhận `confirm=yes`. Danh mục phải có 0 sản phẩm. FK RESTRICT bảo vệ danh mục được sử dụng. Khóa ngoại CASCADE dọn liên kết khi xóa bộ sưu tập. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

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
    Note over Client: Hộp xác nhận nêu tên mục và điều kiện danh mục phải trống.
    Client->>Session: POST /portal/catalog/taxonomy/{kind}/{key}/delete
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
    Service->>Repo: delete_a_taxonomy
    Repo->>DB: Kiểm tra COUNT và DELETE danh mục trống, hoặc DELETE bộ sưu tập và CASCADE product_collection
    Note over Service,DB: Nếu chuyển vào danh mục commit trước thì chặn xóa 409. Xóa bộ sưu tập dọn liên kết vừa thêm bằng CASCADE. Nếu xóa commit trước thì báo không tìm thấy mục.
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
