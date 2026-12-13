# POST /portal/identity/accounts/{account_key}/edit

UC-04/07 · Lưu hồ sơ và vai trò trong một lần gửi.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_accounts
    participant Service as identity.services.admin
    participant Data as identity.repository.accounts + identity.repository.sessions
    Browser->>Route: POST /portal/identity/accounts/{account_key}/edit — Gửi Origin, hồ sơ và vai trò nội bộ nếu có
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Route->>Service: Khóa bảo vệ Admin và xác nhận quyền trong transaction
    Service->>Data: Kiểm tra hồ sơ, điều kiện chuyển vai trò và Admin hoạt động cuối cùng
    Note over Service: Ngày sinh không được sau ngày hiện tại theo Asia/Ho_Chi_Minh
    Service->>Data: Lưu hồ sơ trong transaction. Nếu vai trò đổi, cấp mã mới, lưu vai trò và xóa mọi phiên trong cùng transaction
    alt Lưu thành công
        Service-->>Route: Kết quả lưu
        Route-->>Browser: 303 về trang sửa hoặc danh sách–chi tiết khi source=accounts, giữ bộ lọc và tài khoản được chọn
        Note over Browser: Tự đổi vai trò chuyển về đăng nhập như trước
    else Lỗi nghiệp vụ
        Service-->>Route: Lỗi biểu mẫu
        Route-->>Browser: 400 kèm lỗi tại trường và nội dung đã nhập; source=accounts render lại khung danh sách–chi tiết
    else Lỗi khi lưu
        Service->>Data: Hoàn tác transaction
        Service-->>Route: Lỗi sau khi thoát transaction
        Route-->>Browser: 500 với trang HTML báo cập nhật không thành công
    end
```

Khi có ngày sinh, quy tắc hồ sơ từ chối ngày trước 01/01/1900 với lỗi ngày sinh hiện hành.
