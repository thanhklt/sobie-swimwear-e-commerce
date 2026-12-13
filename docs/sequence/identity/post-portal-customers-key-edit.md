# POST /portal/identity/customers/{account_key}/edit

UC-07 AC-17, AC-18, AC-19 · Nhân viên chỉ sửa hồ sơ Khách hàng (từ trang sửa riêng hoặc sub-form trên danh sách).

```mermaid
sequenceDiagram
    actor Browser as Nhân viên
    participant Route as identity.routers.portal_customers
    participant Service as identity.services.admin
    participant Repo as identity.repository.accounts + identity.repository.sessions
    participant DB as PostgreSQL
    Browser->>Route: POST /portal/identity/customers/{account_key}/edit — Origin, họ tên, ngày sinh, địa chỉ, số điện thoại (và source=customers, status, q, page nếu gửi từ sub-form)
    Route->>Route: Kiểm tra Origin, phiên Nhân viên, AccountParams và Khách hàng tồn tại
    Route->>Service: edit_managed_account(actor, key, fields)
    Service->>DB: BEGIN
    Service->>Repo: Khóa actor và tài khoản đích; kiểm tra vai trò và phiên hiện tại
    Repo->>DB: SELECT FOR UPDATE
    Service->>Service: Đích phải là Khách hàng; từ chối các trường email và role
    Service->>Service: Kiểm tra định dạng hồ sơ
    Note over Service: Ngày sinh không được sau ngày hiện tại theo Asia/Ho_Chi_Minh
    Service->>Repo: Kiểm tra số điện thoại không trùng
    Repo->>DB: SELECT kiểm tra duy nhất
    alt Hợp lệ
        Service->>Repo: Lưu hồ sơ, giữ email, vai trò, mã, mật khẩu và phiên
        Repo->>DB: UPDATE và COMMIT
        Route-->>Browser: 303 về danh sách Khách hàng (?selected=...&saved=1) nếu source=customers, hoặc về hồ sơ Khách hàng (?saved=1)
        opt Sửa từ danh sách Khách hàng
            Browser->>Route: GET danh sách với q, status, page, selected và saved=1
            Note over Browser,Route: GET chọn đúng hồ sơ trong danh sách hoặc chuyển tới hồ sơ nếu khách đã rời trang kết quả
        end
    else Dữ liệu không hợp lệ hoặc trùng
        Service->>DB: ROLLBACK
        Route-->>Browser: 400 sub-form trên danh sách hoặc form sửa riêng giữ nội dung đã nhập và lỗi theo trường
        Note over Browser: Trên giao diện hai khung, tìm kiếm, lọc và phân trang gửi GET tới endpoint danh sách Khách hàng
    else Ngoài quyền hoặc phiên không hợp lệ
        Service->>DB: ROLLBACK
        Route-->>Browser: 403 không thay đổi dữ liệu
    end
```

Khi có ngày sinh, quy tắc hồ sơ từ chối ngày trước 01/01/1900 với lỗi ngày sinh hiện hành.
