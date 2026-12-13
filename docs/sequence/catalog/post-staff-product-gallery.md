# C13 — POST /portal/catalog/products/{product_key}/gallery

Nhận các cặp `gallery_key` và `order_no` cho ảnh đã lưu, các tệp `gallery_image` và vị trí `upload_order_no` tùy chọn cho từng tệp qua multipart/form-data. Nếu không gửi `upload_order_no`, ảnh mới nối sau ảnh đã lưu còn giữ lại. Nội dung ảnh nằm trên Cloudflare R2, PostgreSQL lưu URL công khai. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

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
    participant R2 as Cloudflare R2
    Client->>Session: POST /portal/catalog/products/{product_key}/gallery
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
    Route->>Route: Kiểm tra khóa trên path và đọc form multipart
    Route->>Route: GalleryForm.model_validate, kiểm tra số vị trí khớp số ảnh và thứ tự dương, không trùng
    break ValidationError
        Route->>Service: Nạp lại context của form khi có thể
        Route-->>Client: HTML 400, hiện lại thứ tự ảnh đã lưu được gửi và báo chọn lại tệp
    end
    Route->>Service: replace_gallery(product_key, body)
    Service->>Service: Kiểm tra các tệp JPEG, PNG hoặc WebP tối đa 5 MB
    Service->>Service: Mở transaction
    Service->>Repo: Khóa sản phẩm và kiểm tra biến thể
    Repo->>DB: SELECT FOR UPDATE và SELECT biến thể
    Repo-->>Service: Sản phẩm hoặc lỗi 404
    participant Inventory as Inventory service
    Service->>Inventory: Kiểm tra phiếu CONFIRMED sau khi khóa sản phẩm, trả 409 nếu có
    Service->>Repo: read_galleries
    Repo->>DB: SELECT các ảnh của sản phẩm
    Repo-->>Service: Ảnh và khóa hiện có
    Service->>Service: Kiểm tra khóa ảnh và quy tắc ảnh cuối cùng
    opt Có ảnh mới
        Service->>R2: PUT dưới product-image/{product_id}/{uuid_hex}.{đuôi}
    end
    alt Có upload_order_no
        Service->>Service: Xếp chung ảnh đã lưu và ảnh mới theo vị trí được gửi
    else Không gửi upload_order_no
        Service->>Service: Nối ảnh mới sau các ảnh đã lưu còn giữ lại
    end
    Service->>Service: Đánh lại thứ tự từ 1 đến N, ảnh đầu là ảnh đại diện
    Service->>Repo: update_galleries với các khóa ảnh được giữ
    Repo->>DB: DELETE bộ cũ và INSERT bộ mới theo thứ tự
    alt Thành công
        Service->>Service: Commit transaction
        Service->>Redis: DEL catalog:products
        Service->>Repo: Kiểm tra URL ảnh đã bỏ còn được tham chiếu không
        Service->>R2: Dọn object Gallery đã hết tham chiếu
        Service-->>Route: Hoàn tất
        Route-->>Client: 303 hoặc HTMX 200 + HX-Redirect tới trang sửa với tab=gallery, saved=1 và bộ lọc hiện tại
    else Lỗi nghiệp vụ, tải ảnh hoặc lưu dữ liệu
        Service->>Service: Rollback transaction, bỏ qua DEL
        Service->>Repo: Đọc lại tham chiếu sau lỗi lưu khi đã thử tải ảnh
        Service->>R2: Dọn object mới hết tham chiếu và đúng mã lượt tải
        Service-->>Route: CatalogError với status tương ứng
        Route-->>Client: HTML lỗi, giữ dữ liệu đã nhập khi form còn truy cập được
    end
    Note over Service,Redis: DEL lỗi ghi log cảnh báo và giữ kết quả đã commit.
```
