# POST /portal/identity/accounts/{account_key}/lock

UC-08 · Khóa tài khoản.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_accounts
    participant RA as identity.routers._account
    participant SAd as identity.services.admin
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: lock_account() — POST /portal/identity/accounts/{account_key}/lock
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN, EMPLOYEE) chặn 401/403
    R->>R: _lock_action(request, body, options, account_key, actor, session_factory, locked=True)
    R->>R: tính đích: danh sách Admin, danh sách Khách hàng hoặc trang sửa/chi tiết
    opt confirm khác yes
        R-->>B: 303 → đích, không đổi dữ liệu
    end
    R->>SAd: set_account_lock(session_factory, actor, account_key, locked=True)
    rect rgb(240, 245, 250)
        Note over SAd,DB: transaction(db)
        SAd->>AR: read_a_role_for_update(db, Role.ADMIN)
        AR->>AR: read_a_role_key(db, role, lock=True)
        AR->>DB: read_a_role_key() — SELECT role_key FOR UPDATE
        SAd->>SA: active_actor(db, actor, (Role.ADMIN, Role.EMPLOYEE))
        SA->>AR: read_a_account_record_for_update(db, actor.account_key)
        AR->>DB: read_a_account_record(lock=True) — SELECT account JOIN role FOR UPDATE
        SA->>SeR: read_a_session_exists(db, actor, now)
        SeR->>DB: read_a_session_exists() — SELECT session còn hạn
        opt Sai vai trò, tài khoản không ACTIVE hoặc phiên đã hết
            SA-->>R: raise SessionAccessError(403)
        end
        SAd->>AR: read_a_account_record_for_update(db, key)
        AR->>DB: read_a_account_record(lock=True) — SELECT account JOIN role FOR UPDATE
        opt Không tìm thấy hoặc Nhân viên thao tác trên tài khoản không phải Khách hàng
            SAd-->>R: raise SessionAccessError(403)
        end
        opt Khóa Admin đang ACTIVE
            SAd->>SAd: _require_remaining_admin(db, admin_key, key)
            SAd->>AR: read_a_account_exists_other_active_admin(db, admin_key, key)
            AR->>DB: read_a_account_exists_other_active_admin() — SELECT Admin ACTIVE khác LIMIT 1
            opt Không còn Admin khác
                SAd-->>R: raise AccountFormError
            end
        end
        SAd->>SAd: account.account_status = LOCKED
        SAd->>AR: update_a_account(db, account)
        AR->>DB: update_a_account() — UPDATE account (flush)
        SAd->>SeR: delete_sessions_for_account(db, key)
        SeR->>DB: delete_sessions_for_account() — DELETE session của tài khoản
        Note over SAd,DB: Commit khi thành công, rollback khi lỗi
    end
    alt AccountFormError và source=accounts
        R->>R: _account_list(request, session_factory, query, page_supplied, error)
        Note over R,DB: Đọc lại danh sách như GET /portal/identity/accounts
        R-->>B: 400 identity/portal/accounts/list.html kèm lỗi
    else AccountFormError từ trang sửa
        R->>RA: _get_account(session_factory, account_key)
        RA->>SA: get_account_details(session_factory, key)
        SA->>AR: read_a_account_record(db, key)
        AR->>DB: read_a_account_record() — SELECT account JOIN role
        DB-->>AR: dòng account và role_code
        AR-->>SA: (IdentityAccount, Role) | None
        SA->>SA: public_account(account, role)
        SA-->>RA: dict | None
        opt Không có tài khoản
            RA-->>B: 404 HTTPException
        end
        R->>R: _edit_account_page(request, account, account, error)
        R-->>B: 400 identity/portal/accounts/_account_form.html kèm lỗi
    else Tự khóa chính mình
        R-->>B: 303 → /portal/identity/login?locked=1, xóa cookie portal_session
    else Thành công
        R-->>B: 303 → đích đã tính?lock=locked
    end
```
