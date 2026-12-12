# POST /account/profile

UC-04 · Lưu hồ sơ của mình.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant ShoppingFacade as shopping.facade
    participant Shopping as shopping.facade → services
    participant ShoppingRepo as shopping.repository.carts + wishlists
    participant DB as PostgreSQL
    participant Route as identity.routers.storefront_profile
    participant Identity as identity.facade
    participant Service as identity.services.accounts
    participant Data as identity.repository.accounts
    Browser->>Route: POST /account/profile — Gửi Origin và các trường hồ sơ được sửa
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>ShoppingFacade: load_header_counts(request)
    opt Phiên Khách hàng, Accept có text/html và không phải HTMX
        ShoppingFacade->>Shopping: get_header_counts(account_key)
        Shopping->>ShoppingRepo: Đọc số lượng dòng giỏ và đếm mục yêu thích
        ShoppingRepo->>DB: Truy vấn giỏ và danh sách yêu thích
        Shopping-->>ShoppingFacade: cart_count và wishlist_count
    end
    Route->>Identity: load_account_summary(request, session_factory)
    Identity->>Service: get_account_details(session_factory, account_key, customers_only=True)
    Service->>Data: Đọc hồ sơ theo khóa tài khoản
    Service-->>Identity: Hồ sơ tài khoản
    Identity-->>Route: Hồ sơ và request.state.account_summary
    Route->>Service: Cập nhật hồ sơ của chủ phiên Khách hàng
    Service->>Service: Bỏ qua email nếu được gửi và kiểm tra dữ liệu được sửa (ngày sinh dd/mm/yyyy từ 01/01/1900)
    Service->>Data: Khóa tài khoản, kiểm tra phiên và số điện thoại trùng
    Service->>Data: Lưu các trường được sửa trong transaction
    Service-->>Route: Kết quả xử lý nghiệp vụ
    alt Yêu cầu từ checkout (checkout=1, Accept application/json)
        Note over Route,Service: Kiểm tra đủ tên, ngày sinh, điện thoại và địa chỉ trước khi lưu
        Note over Service: Ngày sinh không được sau ngày hiện tại theo Asia/Ho_Chi_Minh
        alt Lưu thành công
            Route-->>Browser: 200 JSON các trường nhận hàng đã lưu
            Browser->>Browser: Đóng biểu mẫu hồ sơ và điền thông tin nhận hàng
        else Dữ liệu không hợp lệ
            Route-->>Browser: 400 JSON lỗi theo trường
            Browser->>Browser: Giữ biểu mẫu hồ sơ để khách chỉnh sửa
        end
    else Yêu cầu từ màn hình hồ sơ
        alt Lưu thành công
            Route-->>Browser: 303 về chế độ Xem với saved=1
        else Dữ liệu không hợp lệ
            Route-->>Browser: 400, chế độ Sửa với dữ liệu vừa nhập và lỗi theo trường
        end
    end
```
