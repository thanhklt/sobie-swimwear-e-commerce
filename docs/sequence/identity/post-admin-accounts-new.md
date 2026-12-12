# POST /portal/identity/accounts/new

UC-06 · Tạo tài khoản.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_accounts
    participant Service as identity.services.admin
    participant Data as identity.repository.accounts
    Browser->>Route: POST /portal/identity/accounts/new — Gửi Origin, vai trò, hồ sơ và mật khẩu
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Service: Xác nhận quyền Admin trong transaction
    Service->>Data: Kiểm tra dữ liệu, cấp mã, băm mật khẩu và ghi account
    Note over Service: Ngày sinh không được sau ngày hiện tại theo Asia/Ho_Chi_Minh
    Service->>Data: Nếu vai trò Khách hàng, gọi ShoppingService tạo cart và wishlist trong cùng transaction
    Service-->>Route: Kết quả xử lý nghiệp vụ
    alt HX-Request true
        Route-->>Browser: Thành công 200 HX-Redirect về danh sách theo nhóm, hoặc 400 fragment form có lỗi
        Browser->>Browser: HTMX chuyển về danh sách hoặc thay nội dung popup khi lỗi 400
        Note over Browser: Nếu tạo thành công khi đang sửa hồ sơ chưa lưu, chặn chuyển trang, báo thành công và chỉ tải lại danh sách theo bộ lọc hiện tại. Giữ nguyên bản nháp.
    else Biểu mẫu thông thường
        Route-->>Browser: Thành công 303 về danh sách theo nhóm, hoặc 400 trang form có lỗi
    end
    Note over Browser: Popup dùng hx-post, hx-target, hx-sync this:drop và hx-disabled-elt.<br/>htmx:beforeSwap chỉ cho phép thay fragment lỗi 400 trong popup.<br/>Giữ hồ sơ/vai trò đã nhập; không đưa mật khẩu vào HTML phản hồi.<br/>Đang gửi thì khóa Tạo/Đóng và Escape; lỗi mạng giữ form và báo chưa xác nhận kết quả.<br/>Hết phiên hoặc mất quyền dùng HX-Redirect/HX-Refresh của handler hiện có.<br/>Phản hồi tạo tài khoản có Vary HX-Request và Cache-Control no-store.
```

Admin mới được tạo theo UC-06 và xuất hiện trong nhóm Nhân viên & Admin, phù hợp phạm vi quản lý tài khoản của UC-07/08.

Khi có ngày sinh, quy tắc hồ sơ từ chối ngày trước 01/01/1900 với lỗi ngày sinh hiện hành.
