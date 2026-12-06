# GET /api/v1/ordering/checkout

Điểm vào và quay lại checkout trong UC-02 AC-7, chọn dữ liệu nhận hàng trong UC-19 và UC-20.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Config as app.config.settings
    participant ShoppingFacade as shopping.facade
    participant ShoppingRepo as shopping.repository
    participant Route as Ordering router và middleware
    participant Service as Ordering service
    participant Shopping as shopping.service
    participant Identity as Identity facade
    participant Repo as Shopping repository
    participant DB as PostgreSQL
    Browser->>Route: Mở checkout
    alt Chưa có phiên storefront
        Route-->>Browser: 303 tới trang đăng nhập storefront kèm return_url
        Note over Browser,Route: Đăng nhập thành công bằng mật khẩu hoặc Google đều quay lại checkout
    else Phiên Khách hàng hợp lệ
        Route->>ShoppingFacade: load_header_counts(request)
        opt Phiên Khách hàng, Accept có text/html và không phải HTMX
            ShoppingFacade->>Shopping: get_header_counts(account_key)
            Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
            ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
            Shopping-->>ShoppingFacade: cart_count và wishlist_count
        end
        Route->>Identity: load_account_summary để hiển thị tên trên header
        Route->>Service: build_checkout_quote với voucher tùy chọn
        Service->>ShoppingFacade: get_checkout_items
        ShoppingFacade->>Shopping: get_checkout_items
        Shopping->>Repo: Đọc giỏ và số lượng từng biến thể
        Repo->>DB: SELECT shopping.cart và shopping.cart_item
        Shopping->>Shopping: Lấy thông tin sản phẩm, giá sau khuyến mãi và tồn hiện hành
        Service->>ShoppingFacade: Tổng hợp báo giá trên dòng còn bán và còn hàng, tách giảm theo sản phẩm
        Service->>Service: Đánh dấu checkout bị chặn nếu có dòng ngừng bán, hết hàng hoặc vượt tồn
        Service->>Identity: Lấy dữ liệu hồ sơ và kiểm tra độ đầy đủ
        Service-->>Route: Giỏ tài khoản, báo giá và hồ sơ
        Route->>Config: Đọc QR_PAYMENT_ENABLED khi render checkout
        alt Cờ tắt
            Route-->>Browser: 200 checkout, QR hiển thị mờ và vô hiệu với dòng Sắp ra mắt, biểu mẫu chỉ gửi POST /checkout/cod
        else Cờ bật
            Route-->>Browser: 200 checkout, biểu mẫu gửi theo phương thức COD hoặc QR đã chọn
        end
        Note over Route,Browser: Biểu mẫu nhận hàng trống. Dòng lỗi có nhãn riêng, nút đặt hàng bị khóa và khách có thể mở ngăn giỏ để sửa.
        opt Khách bấm Sử dụng thông tin hồ sơ
            alt Hồ sơ đầy đủ
                Browser->>Browser: Điền tên, số điện thoại và địa chỉ vào biểu mẫu
            else Hồ sơ thiếu hoặc sai dữ liệu
                Browser->>Browser: Mở biểu mẫu hồ sơ tại checkout
                Note over Browser,Identity: Lưu qua POST /api/v1/identity/account/profile?checkout=1
            end
        end
        opt Có giỏ trong localStorage
            Browser->>Browser: Script storefront dùng chung gộp giỏ (xem post-cart-merge.md)
            Browser->>Browser: Tải lại checkout cùng voucher đã chọn và hiện thông báo nếu có điều chỉnh
        end
    end
```
