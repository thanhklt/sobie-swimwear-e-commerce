# POST /portal/identity/accounts/new

UC-06 · Tạo tài khoản.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.portal_accounts
    participant RA as identity.routers._account
    participant SAd as identity.services.admin
    participant SA as identity.services.accounts
    participant RU as identity.services._rules
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant SC as shopping.services.customer_setup
    participant CaR as shopping.repository.carts
    participant WR as shopping.repository.wishlists
    participant DB as PostgreSQL
    B->>R: create_account() — POST /portal/identity/accounts/new
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(ADMIN) chặn 401/403
    R->>R: body.submission(include_role=True)
    R->>SAd: create_managed_account(session_factory, actor, fields, password)
    SAd->>SAd: _submitted_role(fields[role])
    SAd->>RU: validate_profile(fields, role, creating=True)
    SAd->>RU: password_validation_error(password, password)
    opt Vai trò, hồ sơ hoặc mật khẩu không hợp lệ
        SAd-->>R: raise AccountFormError(field)
    end
    rect rgb(240, 245, 250)
        Note over SAd,DB: transaction(db)
        SAd->>AR: read_a_role_for_update(db, Role.ADMIN)
        AR->>AR: read_a_role_key(db, role, lock=True)
        AR->>DB: read_a_role_key() — SELECT role_key FOR UPDATE
        SAd->>SA: active_actor(db, actor, (Role.ADMIN,))
        SA->>AR: read_a_account_record_for_update(db, actor.account_key)
        AR->>DB: read_a_account_record(lock=True) — SELECT account JOIN role FOR UPDATE
        SA->>SeR: read_a_session_exists(db, actor, now)
        SeR->>DB: read_a_session_exists() — SELECT session còn hạn
        opt Sai vai trò, tài khoản không ACTIVE hoặc phiên đã hết
            SA-->>R: raise SessionAccessError(403)
        end
        SAd->>SA: check_contacts(db, values)
        loop Mỗi trường email và phone_number có giá trị
            SA->>AR: read_a_account(db, email hoặc phone=value)
            AR->>DB: read_a_account() — SELECT account JOIN role theo email hoặc số điện thoại
        end
        opt Trùng với tài khoản khác
            SA-->>R: raise AccountFormError(field)
        end
        SAd->>AR: read_a_role_key(db, role)
        AR->>DB: read_a_role_key() — SELECT role_key
        SAd->>SAd: _allocate_account_code(db, role, values, now)
        SAd->>RU: account_code_prefix(role)
        SAd->>AR: read_a_account_next_suffix(db, prefix)
        AR->>DB: read_a_account_next_suffix() — SELECT identity.next_account_suffix(prefix)
        SAd->>AR: read_a_account_password_hash(db, password)
        AR->>DB: read_a_account_password_hash() — SELECT crypt(password, gen_salt bf 10)
        SAd->>AR: create_a_account(db, IdentityAccount)
        AR->>DB: create_a_account() — INSERT account (flush)
        opt Vai trò Khách hàng
            SAd->>SC: initialize_customer_shopping(db, account_key)
            SC->>CaR: create_a_cart(db, account_key)
            CaR->>DB: create_a_cart() — INSERT shopping.cart
            SC->>WR: create_a_wishlist(db, account_key)
            WR->>DB: create_a_wishlist() — INSERT shopping.wishlist
        end
        Note over SAd,DB: Commit khi thành công, rollback khi lỗi
    end
    opt IntegrityError trùng email hoặc số điện thoại
        SAd->>SA: map_account_integrity_error(exc)
    end
    alt AccountFormError
        R->>RA: _account_form(request, title, values=fields, roles, creating=True, error)
        RA-->>B: 400 form tạo tài khoản kèm lỗi (modal nếu HX-Request)
    else Tạo thành công qua HTMX
        R-->>B: 200 rỗng, HX-Redirect tới /portal/identity/accounts?group, notice=created
    else Tạo thành công
        R-->>B: 303 → /portal/identity/accounts?group=customers hoặc employees, notice=created
    end
```

Admin mới được tạo theo UC-06 và xuất hiện trong nhóm Nhân viên & Admin, phù hợp phạm vi quản lý tài khoản của UC-07/08.

Khi có ngày sinh, quy tắc hồ sơ từ chối ngày trước 01/01/1900 với lỗi ngày sinh hiện hành.
