# GET /portal/account

UC-07 · Luồng 1c — Xem tài khoản của tôi trong portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as Router và middleware
    participant Identity as identity.facade
    participant Session as SessionService
    participant Service as AccountService
    participant Repo as Repository
    participant DB as PostgreSQL
    Browser->>Route: GET /api/v1/identity/portal/account
    Route->>Identity: Xác thực cookie portal
    Identity->>Session: authenticate_session(token, portal)
    Session->>Repo: renew_session(...)
    Repo->>DB: UPDATE phiên RETURNING khóa, vai trò, họ tên, email
    DB-->>Route: Phiên vào request.state.auth_session
    alt Không có phiên portal hợp lệ
        Route-->>Browser: 303 về portal_login (HTML) hoặc 401/403
    else Nhân viên hoặc Admin
        Route->>Service: get_account_details(actor.account_key)
        Service->>Repo: account_record(db, key)
        Repo->>DB: SELECT tài khoản và vai trò
        DB-->>Service: Hồ sơ tài khoản
        Service-->>Route: Thông tin tài khoản
        Route-->>Browser: 200 HTML, no-store; header chung, email chỉ xem và biểu mẫu
    end
```
