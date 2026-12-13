# C11 — POST /portal/catalog/products/{product_key}/status

Nhận `status=ACTIVE|INACTIVE`. Nhân viên có thể mở bán hoặc ngừng bán bất cứ lúc nào, kể cả sau khi xác nhận nhập kho hoặc khi chưa có biến thể, giá, ảnh hay tồn kho. Ngừng bán chặn mua tất cả size. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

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
    Client->>Session: POST /portal/catalog/products/{product_key}/status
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
    Route->>Route: ProductStatusForm.model_validate
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, giữ dữ liệu nhập và lỗi theo trường
    end
    Route->>Service: change_product_status(product_key, body)
    Service->>Service: Mở transaction
    Service->>Repo: Khóa sản phẩm
    Repo->>DB: SELECT sản phẩm FOR UPDATE
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    Service->>Repo: update_a_product
    Repo->>DB: UPDATE trạng thái và thời điểm sửa
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products catalog:taxa
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa với tab=status, saved=1 và bộ lọc hiện tại
    else Lỗi nghiệp vụ hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
