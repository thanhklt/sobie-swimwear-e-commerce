# POST /api/v1/storefront/shopping/cart/merge

UC-02 AC-7 và UC-18 2b, 2c, AC-6. Script storefront dùng chung chạy ngay trên trang đích sau đăng nhập mật khẩu hoặc Google.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as shopping.routers.api_storefront_carts và middleware
    participant Service as shopping.services.carts
    participant Catalog as catalog.facade
    participant Repo as shopping.repository.carts
    participant DB as PostgreSQL
    Browser->>Browser: Phát hiện phiên Khách hàng và giỏ local; dùng lại hoặc tạo merge_key
    Browser->>Route: Gửi Origin, merge_key, variant_key và quantity
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi gia hạn phiên
    end
    Route->>Route: Kiểm tra phiên Khách hàng và trường form
    Route->>Service: Gộp giỏ theo tài khoản
    Service->>Repo: Mở transaction và yêu cầu khóa giỏ, đọc khóa gộp
    Repo->>DB: Khóa hàng cart và tìm bản ghi cart_merge
    alt Khóa đã dùng với cùng giỏ
        Service-->>Route: Trả lại kết quả đã lưu
    else Khóa đã dùng với giỏ khác
        Service-->>Route: 409
    else Lượt gộp mới
        Service->>Catalog: Đọc giá size và trạng thái bán của sản phẩm cha
        Service->>Catalog: lock_stock(db, variant_keys, mode="share") trên catalog.variant theo variant_key ASC
        alt Biến thể không tồn tại
            Service->>Service: Trả unavailable, bỏ qua ghi dòng
        else Sản phẩm đang bán, size có giá hợp lệ và còn tồn
            Service->>Repo: Lưu số lượng tối đa bằng tồn, trả merged hoặc limited
        else Size còn tồn tại nhưng không mua được
            Service->>Repo: Lưu số lượng cộng dồn tối đa 2^31−1, trả unavailable
        end
        Service->>Repo: Lưu kết quả gộp cùng transaction
        Repo->>DB: Ghi cart_item và cart_merge
        Service-->>Route: Kết quả sau khi commit
    end
    Route-->>Browser: 200 JSON hoặc 409 khi khóa bị dùng lại với giỏ khác
    opt HTTP 200
        Browser->>Browser: Xóa bản giỏ local đã gửi nếu vẫn trùng dữ liệu
        alt Đang ở checkout
            Browser->>Browser: Tải lại báo giá checkout, giữ voucher và chuyển tiếp thông báo điều chỉnh nếu có
        else Trang storefront khác
            Browser->>Route: Đọc giỏ tài khoản để cập nhật biểu tượng hoặc ngăn giỏ đang mở
            Browser->>Browser: Hiện thông báo nếu có limited hoặc unavailable
        end
    end
```
