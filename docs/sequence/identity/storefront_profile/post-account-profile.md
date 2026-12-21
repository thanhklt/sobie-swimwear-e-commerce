# POST /account/profile

UC-04 · Lưu hồ sơ của mình.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as identity.routers.storefront_profile
    participant HC as shopping.services.header_counts
    participant CS as shopping.services.carts
    participant CaR as shopping.repository.carts
    participant WR as shopping.repository.wishlists
    participant CL as catalog.services.lookups
    participant CSt as catalog.services.stock
    participant CV as catalog.repository.variants
    participant RU as identity.services._rules
    participant SA as identity.services.accounts
    participant AR as identity.repository.accounts
    participant SeR as identity.repository.sessions
    participant DB as PostgreSQL
    B->>R: save_customer_profile() — POST /account/profile
    Note over B,R: SessionMiddleware đã xác thực cookie storefront_session, require_roles(CUSTOMER) chặn 401/403
    R->>HC: get_header_counts(session_factory, actor.account_key)
    Note over R,HC: Dependency shopping.facade.load_header_counts, chỉ chạy khi Accept text/html và không phải HX-Request
    HC->>CS: get_cart_count(db, account_key)
    CS->>CaR: read_cart_item_quantities(db, account_key)
    CaR->>DB: read_cart_item_quantities() — SELECT cart JOIN cart_item
    opt Giỏ có dòng
        CS->>CL: get_cart_variants(db, quantities)
        CL->>CV: read_variants_for_cart(db, variant_keys)
        CV->>DB: read_variants_for_cart() — SELECT variant JOIN product, size
    end
    CS->>CS: _count_sellable_quantities(db, quantities, variants)
    opt Có biến thể còn bán
        CS->>CSt: get_stock(db, sellable)
        CSt->>CV: read_variants_stock(db, variant_keys)
        CV->>DB: read_variants_stock() — SELECT variant_quantity
    end
    HC->>WR: read_a_wishlist_item_count(db, account_key)
    WR->>DB: read_a_wishlist_item_count() — SELECT count(*) wishlist JOIN wishlist_item
    HC-->>R: cart_count, wishlist_count
    R->>SA: get_account_details(session_factory, actor.account_key, customers_only=True)
    Note over R,SA: Dependency identity.facade.load_account_summary, gắn request.state.account_summary
    SA->>AR: read_a_account_record(db, key)
    AR->>DB: read_a_account_record() — SELECT account JOIN role
    SA-->>R: account | None
    R->>R: body.submission()
    R->>R: checkout = checkout==1 và Accept application/json
    R->>SA: update_profile(session_factory, actor, fields, require_complete=checkout)
    SA->>RU: validate_profile(fields, Role.CUSTOMER, include_email=False, require_complete)
    opt Dữ liệu không hợp lệ
        RU-->>R: raise AccountFormError(field)
    end
    rect rgb(240, 245, 250)
        Note over SA,DB: transaction(db)
        SA->>SA: active_actor(db, actor, (Role.CUSTOMER,))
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
    alt AccountFormError và checkout
        R-->>B: 400 JSON ProfileError field, message
    else AccountFormError trên trang hồ sơ
        R->>R: _customer_profile_page(request, account, values=fields, editing=True, error)
        R-->>B: 400 identity/storefront/account/profile.html kèm lỗi (404 nếu account là None)
    else Lưu thành công và checkout
        R-->>B: 200 JSON CheckoutProfile
    else Lưu thành công
        R-->>B: 303 → /account/profile?saved=1
    end
```
