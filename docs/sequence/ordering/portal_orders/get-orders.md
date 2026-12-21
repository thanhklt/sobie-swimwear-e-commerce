# Danh sách đơn hàng nhân viên (main–sub)

`GET /portal/ordering/orders`

UC-23 Main 1–12; 2a; AC-6, AC-9–AC-24. Cache: `Cache-Control: no-store`.

Một trang gồm danh sách đơn bên trái (10 đơn/trang) và chi tiết đơn đang chọn bên phải. Đơn đang chọn nằm trong query `selected`. Bấm dòng gọi lại endpoint này bằng HTMX (`HX-Request`) với `page` + `selected` và thay vùng `#staff-order-results` (cả danh sách lẫn chi tiết).

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_orders
    participant Service as ordering.services.staff_orders
    participant Repo as ordering.repository.orders
    participant InvRepo as ordering.repository.invoices
    participant CatLookups as catalog.services.lookups
    participant CatVariantsRepo as catalog.repository.variants
    participant IdAccounts as identity.services.accounts
    participant IdAccountsRepo as identity.repository.accounts
    participant DB as PostgreSQL

    Browser->>Router: employee_orders() — GET /portal/ordering/orders
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: _render_orders(session_factory, request, query.list_items(), flash=query, htmx)
    Router->>Router: StaffOrdersQuery.model_validate(query_items bỏ view, payment, notice, error, cancel_error)
    alt ValidationError hoặc ValueError (khoảng ngày, khoảng tiền, trạng thái sai)
        Router->>Service: empty_staff_orders_page(filters đã nhập)
        Service-->>Router: dict trang rỗng, không truy vấn DB
    else Bộ lọc hợp lệ
        Router->>Service: list_staff_orders(session_factory, status, preset, date_from, date_to, q, page, amount_*, payment_method, selected)
        Service->>Service: _staff_time_bounds(preset, ...) và _invoice_amount_bounds(...) từ services._staff_listing
        rect rgb(235, 245, 255)
            Note over Service,DB: session_factory() + transaction(db)
            opt Có selected và không có page
                Service->>Repo: read_a_staff_order_position(db, selected_code, bộ lọc)
                Repo->>DB: read_a_staff_order_position() — SELECT row_number() OVER (created DESC, code DESC)
                DB-->>Repo: position
                Repo-->>Service: int | None
                Note over Service: page_no = (position - 1) // 10 + 1
            end
            Service->>Repo: read_a_staff_order_count(db, bộ lọc)
            Repo->>DB: read_a_staff_order_count() — SELECT count(*) order JOIN payment WHERE _staff_filters
            DB-->>Repo: total
            Repo-->>Service: int
            Service->>Repo: read_staff_orders(db, bộ lọc, limit=10, offset)
            Repo->>DB: read_staff_orders() — SELECT order JOIN payment ORDER BY created DESC LIMIT 10
            DB-->>Repo: rows
            Repo-->>Service: list[dict]
        end
        Service->>Service: _pager_pages(page_no, page_count), _filter_query(filters, page)
        Service-->>Router: dict(orders, total, page, pager_items, filters, selected, ...)
    end
    opt page có selected khác rỗng
        Router->>Service: get_staff_order(session_factory, selected)
        rect rgb(235, 245, 255)
            Note over Service,DB: session_factory() + transaction(db)
            Service->>Repo: read_a_order_by_code(db, code)
            Repo->>DB: read_a_order_by_code() — SELECT order JOIN payment WHERE order_code
            DB-->>Repo: row
            Repo-->>Service: dict | None
            alt Không có đơn
                Service-->>Router: None
            else Có đơn
                Service->>Repo: read_order_details(db, order_key)
                Repo->>DB: read_order_details() — SELECT order_detail
                DB-->>Repo: rows
                Repo-->>Service: list[dict]
                Service->>Repo: read_order_status_histories(db, order_key)
                Repo->>DB: read_order_status_histories() — SELECT order_status_history
                DB-->>Repo: rows
                Repo-->>Service: list[dict]
                opt Có variant_keys
                    Service->>CatLookups: invoice_variant_details(db, variant_keys)
                    CatLookups->>CatVariantsRepo: read_variants_for_invoice(db, variant_keys)
                    CatVariantsRepo->>DB: read_variants_for_invoice() — SELECT variant JOIN product, size + ảnh gallery đầu
                    DB-->>CatVariantsRepo: rows
                    CatVariantsRepo-->>CatLookups: dict[variant_key, dict]
                    CatLookups-->>Service: variants
                end
                Service->>IdAccounts: account_email(db, order_account_key)
                IdAccounts->>IdAccountsRepo: read_a_account_for_update(db, account_key)
                IdAccountsRepo->>DB: read_a_account(for_update=True) — SELECT account JOIN role FOR UPDATE
                DB-->>IdAccountsRepo: row
                IdAccountsRepo-->>IdAccounts: Account | None
                IdAccounts-->>Service: email
                Service->>IdAccounts: account_display_names(db, [khách, người đổi trạng thái])
                IdAccounts->>IdAccountsRepo: read_accounts_display_names(db, keys)
                IdAccountsRepo->>DB: read_accounts_display_names() — SELECT account_name, account_email
                DB-->>IdAccountsRepo: rows
                IdAccountsRepo-->>IdAccounts: dict[key, tên]
                IdAccounts-->>Service: names
                Service->>InvRepo: read_a_invoice_by_order_code(db, code)
                InvRepo->>DB: read_a_invoice_by_order_code() — SELECT invoice JOIN order
                DB-->>InvRepo: row
                InvRepo-->>Service: dict | None
            end
        end
        Service->>Service: customer_orders.net_line_amounts(row), _staff_actions(status)
        Service-->>Router: dict chi tiết đơn | None
    end
    Router->>Router: _staff_detail_flash(flash) đọc notice, error, cancel_error
    alt HX-Request true
        Router-->>Browser: 200 ordering/portal/orders/_results.html, no-store
    else Trang đầy đủ
        Router-->>Browser: 200 ordering/portal/orders/list.html, no-store
    end
```
