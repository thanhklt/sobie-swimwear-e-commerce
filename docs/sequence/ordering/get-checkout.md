# GET /checkout

Điểm vào và quay lại checkout trong UC-02 AC-7, chọn dữ liệu nhận hàng trong UC-19 và UC-20.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Config as app.config.settings
    participant ShoppingFacade as shopping.facade
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant Route as ordering.routers.storefront_checkout và middleware
    participant Service as ordering.services.checkout
    participant Shopping as shopping.facade → services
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
        Service->>Service: Ký báo giá theo từng dòng và ưu đãi cho tài khoản
        Service-->>Route: Giỏ tài khoản, báo giá, quote_token và hồ sơ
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
                Note over Browser,Identity: Lưu qua POST /account/profile?checkout=1
            end
        end
        opt Có giỏ trong localStorage
            Browser->>Browser: Script storefront dùng chung gộp giỏ (xem post-cart-merge.md)
            Browser->>Browser: Tải lại checkout cùng voucher đã chọn và hiện thông báo nếu có điều chỉnh
        end
    end
```

## POST /api/v1/storefront/ordering/discount-preview

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as ordering.routers.api_storefront_discount_preview
    participant Service as ordering.services.checkout
    participant DB as PostgreSQL
    Browser->>Route: Voucher và giỏ local nếu là khách vãng lai
    Route->>Service: Dựng báo giá theo dữ liệu giỏ và ưu đãi
    Service->>DB: Đọc giỏ, giá, tồn và điều kiện khuyến mãi
    Service->>Service: Lấy mức giảm từ promotion (UC-31), kèm discount_label (% giảm, số tiền giảm, ngưỡng đơn) và discount_notice
    Service->>Service: Ký quote_token khi khách đã đăng nhập và giỏ hợp lệ
    Route-->>Browser: JSON báo giá, discount_label, discount_notice và quote_token cho checkout
    Note over Browser: Có discount_notice và mức giảm > 0 thì hiện hai dòng: cảnh báo voucher và ưu đãi đang áp
```

## POST /checkout/cod

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as ordering.routers.storefront_checkout
    participant Service as ordering.services.checkout
    participant DB as PostgreSQL
    Browser->>Route: Thông tin nhận hàng, voucher và quote_token
    Route->>Service: Xác nhận đặt đơn COD
    Service->>DB: Khóa giỏ, các sản phẩm cha và các size, đọc lại trạng thái sản phẩm, giá và tồn
    break Sản phẩm đã ngừng bán, size chưa có giá hợp lệ hoặc không đủ tồn
        Service->>DB: Rollback transaction
        Route-->>Browser: 409 và thông báo dòng không mua được
    end
    Service->>Service: Kiểm tra ưu đãi và so sánh chữ ký báo giá với giỏ và giá hiện hành
    alt Thiếu mã báo giá hoặc báo giá thay đổi
        Service->>DB: Rollback transaction
        Route-->>Browser: 409 và báo giá mới, giữ thông tin nhận hàng
    else Báo giá giữ nguyên
        Service->>DB: Trừ tồn, ghi lượt ưu đãi, tạo đơn và lịch sử, xóa giỏ
        Service->>DB: Commit
        Route-->>Browser: 303 tới trang đặt hàng thành công
    end
```
