# POST /portal/identity/customers/{account_key}/edit

UC-07 AC-17, AC-18, AC-19 · Nhân viên chỉ sửa hồ sơ Khách hàng (từ trang sửa riêng hoặc sub-form trên danh sách).

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_customers
    participant RE as identity.routers._employee
    participant RA as identity.routers._account
    participant SAd as identity.services.admin
    participant SA as identity.services.accounts
    participant RU as identity.services._rules
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: employee_customer_save() — POST /portal/identity/customers/{account_key}/edit
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE) chặn 401/403
    R->>RA: _get_account(session_factory, account_key, role=Role.CUSTOMER)
    RA->>SA: get_account_details(session_factory, key, role=Role.CUSTOMER)
    SA->>AR: read_a_account_record(db, key)
    AR->>DB: read_a_account_record() — SELECT account JOIN role
    DB-->>AR: dòng account và role_code
    AR-->>SA: (IdentityAccount, Role) | None
    SA->>SA: public_account(account, role)
    SA-->>RA: dict | None
    opt Không có hoặc không phải Khách hàng
        RA-->>B: 404 HTTPException
    end
    RA-->>R: account
    R->>R: EmployeeAccountListQuery.from_navigation(q, page_raw, status_raw, selected)
    R->>R: body.submission(include_role=True)
    R->>SAd: edit_managed_account(session_factory, actor, account_key, fields)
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
        opt Không tìm thấy tài khoản
            SAd-->>R: raise AccountFormError
        end
        opt Nhân viên sửa tài khoản không phải Khách hàng hoặc gửi email, role
            SAd-->>R: raise SessionAccessError(403)
        end
        SAd->>SAd: _submitted_role(fields[role]) nếu có role
        opt Đổi giữa Khách hàng và vai trò nội bộ
            SAd-->>R: raise AccountFormError(role)
        end
        opt Hạ vai trò của Admin đang ACTIVE
            SAd->>SAd: _require_remaining_admin(db, admin_key, key)
            SAd->>AR: read_a_account_exists_other_active_admin(db, admin_key, key)
            AR->>DB: read_a_account_exists_other_active_admin() — SELECT Admin ACTIVE khác LIMIT 1
        end
        SAd->>RU: profile_values(account)
        SAd->>RU: validate_profile(profile_values hợp fields, role)
        SAd->>SA: check_contacts(db, updates, key)
        loop Mỗi trường email và phone_number có giá trị
            SA->>AR: read_a_account(db, email hoặc phone=value)
            AR->>DB: read_a_account() — SELECT account JOIN role theo email hoặc số điện thoại
        end
        opt Trùng với tài khoản khác
            SA-->>R: raise AccountFormError(field)
        end
        SAd->>SAd: account.sqlmodel_update(updates)
        opt Vai trò thay đổi
            SAd->>SAd: _allocate_account_code(db, role, values, now)
            SAd->>RU: account_code_prefix(role)
            SAd->>AR: read_a_account_next_suffix(db, prefix)
            AR->>DB: read_a_account_next_suffix() — SELECT identity.next_account_suffix(prefix)
            SAd->>AR: read_a_role_key(db, role)
            AR->>DB: read_a_role_key() — SELECT role_key
            SAd->>SeR: delete_sessions_for_account(db, key)
            SeR->>DB: delete_sessions_for_account() — DELETE session của tài khoản
        end
        SAd->>AR: update_a_account(db, account)
        AR->>DB: update_a_account() — UPDATE account (flush)
        Note over SAd,DB: Commit khi thành công, rollback khi lỗi
    end
    opt IntegrityError trùng email hoặc số điện thoại
        SAd->>SA: map_account_integrity_error(exc)
    end
    alt AccountFormError và source=customers
        R->>RE: _account_list(request, session_factory, list_query, Role.CUSTOMER, edit_account_key, edit_values, edit_error)
        Note over RE,DB: Đọc lại danh sách như GET /portal/identity/customers
        RE-->>B: 400 identity/portal/directory/list.html kèm lỗi
    else AccountFormError từ trang sửa
        R->>RA: _account_form(request, title, account, values, error, email_readonly=True)
        RA-->>B: 400 identity/portal/accounts/_account_form.html kèm lỗi
    else Thành công và source=customers
        R-->>B: 303 → /portal/identity/customers?selected, saved=1, status, q, page
    else Thành công từ trang sửa
        R-->>B: 303 → /portal/identity/customers/{account_key}?saved=1
    end
```

Khi có ngày sinh, quy tắc hồ sơ từ chối ngày trước 01/01/1900 với lỗi ngày sinh hiện hành.
