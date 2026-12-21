# POST /portal/identity/account

UC-07 · Luồng 1c, E1, E2, E5 — Tự lưu hồ sơ Nhân viên/Admin.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_account
    participant RA as identity.routers._account
    participant SA as identity.services.accounts
    participant RU as identity.services._rules
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: save_portal_account() — POST /portal/identity/account
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN, EMPLOYEE) chặn 401/403
    R->>R: body.submission()
    R->>SA: update_own_portal_profile(session_factory, actor, fields)
    SA->>RU: validate_profile(fields, actor.role, include_email=False)
    opt Dữ liệu không hợp lệ
        RU-->>R: raise AccountFormError(field)
    end
    rect rgb(240, 245, 250)
        Note over SA,DB: transaction(db)
        SA->>SA: active_actor(db, actor, (Role.EMPLOYEE, Role.ADMIN))
        SA->>AR: read_a_account_record_for_update(db, actor.account_key)
        AR->>DB: read_a_account_record(lock=True) — SELECT account JOIN role FOR UPDATE
        SA->>SeR: read_a_session_exists(db, actor, now)
        SeR->>DB: read_a_session_exists() — SELECT session còn hạn
        opt Sai vai trò, tài khoản không ACTIVE hoặc phiên đã hết
            SA-->>R: raise SessionAccessError(403)
        end
        SA->>SA: check_contacts(db, values, key)
        loop Mỗi trường phone_number có giá trị
            SA->>AR: read_a_account(db, email hoặc phone=value)
            AR->>DB: read_a_account() — SELECT account JOIN role theo email hoặc số điện thoại
        end
        opt Trùng với tài khoản khác
            SA-->>R: raise AccountFormError(field)
        end
        SA->>SA: account.sqlmodel_update(values)
        SA->>AR: update_a_account(db, account)
        AR->>DB: update_a_account() — UPDATE account (flush)
        SA->>RU: profile_values(account)
        Note over SA,DB: Commit khi thành công, rollback khi lỗi
    end
    opt IntegrityError trùng số điện thoại
        SA->>SA: map_account_integrity_error(exc)
    end
    alt AccountFormError
        R->>RA: _get_account(session_factory, actor.account_key)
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
        RA-->>R: account
        R->>R: _portal_account_page(request, account, values=fields, error)
        R-->>B: 400 identity/portal/account/page.html kèm lỗi
    else Lưu thành công
        SA-->>R: dict hồ sơ
        R-->>B: 303 → /portal/identity/account?saved=1
    end
```
