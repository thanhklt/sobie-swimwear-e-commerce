# POST /portal/identity/account

UC-07 · Luồng 1c, E1, E2, E5 — Tự lưu hồ sơ Nhân viên/Admin.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_account
    participant Service as identity.services.accounts
    participant Repo as identity.repository.accounts + identity.repository.sessions
    participant DB as PostgreSQL
    Browser->>Route: POST /portal/identity/account với Origin và hồ sơ
    break Origin thiếu, null hoặc không được phép
        Route-->>Browser: 403 trước khi xác thực hoặc gia hạn phiên
    end
    Note over Route,DB: Xác thực portal và gia hạn phiên như GET /portal/identity/account; chỉ Nhân viên/Admin
    Route->>Service: update_own_portal_profile(actor, fields)
    Service->>Service: validate_profile(fields, actor.role, include_email=False)
    Note over Route,Service: Khóa từ phiên; bỏ qua account_key, role, email, mật khẩu, mã và trạng thái gửi lên
    alt Dữ liệu hợp lệ
        Service->>DB: BEGIN
        Service->>Repo: active_actor: khóa tài khoản và kiểm tra phiên còn hạn
        Repo->>DB: SELECT tài khoản FOR UPDATE và phiên
        Service->>Repo: check_contacts: tìm số điện thoại trùng
        Repo->>DB: SELECT theo số điện thoại
        alt Không trùng và lưu thành công
            Service->>Repo: update_a_account sau sqlmodel_update
            Repo->>DB: UPDATE thông tin hồ sơ
            Service->>DB: COMMIT
            Service-->>Route: Giá trị đã lưu
            Route-->>Browser: 303 /portal/identity/account?saved=1
            Browser->>Route: GET trang sau lưu
            Route-->>Browser: 200 và Đã lưu thông tin tài khoản.
        else Số điện thoại trùng hoặc lỗi lưu
            Service->>DB: ROLLBACK
            Service-->>Route: AccountFormError hoặc lỗi lưu
            Note over Route: E1: đọc lại hồ sơ qua service, trả 400 lỗi tại trường và giữ dữ liệu nhập; E5: trình xử lý lỗi trả 500
        end
    else Dữ liệu không hợp lệ
        Service-->>Route: AccountFormError
        Route->>Service: get_account_details(actor.account_key)
        Service->>Repo: read_a_account_record(db, key)
        Repo->>DB: SELECT hồ sơ để hiển thị thông tin chỉ đọc
        Route-->>Browser: 400, lỗi tại trường và giữ dữ liệu nhập
    end
    Note over Service,DB: Email, mã, vai trò, mật khẩu, trạng thái và phiên giữ nguyên
```
