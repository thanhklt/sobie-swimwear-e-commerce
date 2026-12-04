# GET /api/v1/ordering/checkout

Điểm vào và quay lại checkout trong UC-02 AC-7, chọn dữ liệu nhận hàng trong UC-19 và UC-20.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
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
        Route->>Service: build_checkout_quote với voucher tùy chọn
        Service->>ShoppingFacade: get_checkout_items
        ShoppingFacade->>Shopping: get_checkout_items
        Shopping->>Repo: Đọc giỏ và số lượng từng biến thể
        Repo->>DB: SELECT shopping.cart và shopping.cart_item
        Shopping->>Shopping: Lấy thông tin sản phẩm, giá sau khuyến mãi và tồn hiện hành
        Service->>Service: Tính báo giá dựa trên các dòng còn bán và còn hàng
        Service->>Identity: Lấy dữ liệu hồ sơ và kiểm tra độ đầy đủ
        Service-->>Route: Giỏ tài khoản, báo giá và hồ sơ
        Route-->>Browser: 200 trang checkout với biểu mẫu nhận hàng trống và nhãn cho dòng ngừng bán, hết hàng
        opt Khách bấm Sử dụng thông tin hồ sơ
            alt Hồ sơ đầy đủ
                Browser->>Browser: Điền tên, số điện thoại và địa chỉ vào biểu mẫu
            else Hồ sơ thiếu hoặc sai dữ liệu
                Browser->>Browser: Mở biểu mẫu hồ sơ tại checkout
                Note over Browser,Identity: Lưu qua POST /api/v1/identity/account/profile?checkout=1
            end
        end
        opt Có giỏ trong localStorage
            Browser->>Browser: Gửi POST gộp giỏ qua Shopping
            Browser->>Browser: Sau HTTP 200, tải lại checkout với voucher đã chọn nếu có
        end
    end
```
