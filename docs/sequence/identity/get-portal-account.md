# GET /portal/identity/account

UC-07 · Luồng 1c — Xem tài khoản của tôi trong portal.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt
    participant Route as identity.routers.portal_account
    participant Identity as identity.facade
    participant Session as identity.services.sessions
    participant Service as identity.services.accounts
    participant Repo as identity.repository.accounts + identity.repository.sessions
    participant DB as PostgreSQL
    Browser->>Route: GET /portal/identity/account
    Route->>Identity: Xác thực cookie portal
    Identity->>Session: authenticate_session(session_factory, token, portal)
    Session->>Repo: update_a_session_expiry(...)
    Repo->>DB: UPDATE phiên RETURNING khóa, vai trò, họ tên, email
    DB-->>Route: Phiên vào request.state.auth_session
    alt Không có phiên portal hợp lệ
        Route-->>Browser: 303 về portal_login (HTML) hoặc 401/403
    else Nhân viên hoặc Admin
        Route->>Service: get_account_details(actor.account_key)
        Service->>Repo: read_a_account_record(db, key)
        Repo->>DB: SELECT tài khoản và vai trò
        DB-->>Service: Hồ sơ tài khoản
        Service-->>Route: Thông tin tài khoản
        Route-->>Browser: 200 HTML, no-store; header chung, email chỉ xem và biểu mẫu (identity/portal/account/portal_account.html)
    end
```
