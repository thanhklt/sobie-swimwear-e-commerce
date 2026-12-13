# Danh sách hóa đơn nhân viên

`GET /portal/ordering/invoices`

UC-27 alternative 1a + UI quản lý hóa đơn (main–sub form: bộ lọc trên, danh sách trái, chi tiết phải). Cache: `Cache-Control: no-store`.

Query: `q`, `payment` (Tất cả, COD, Chuyển khoản QR), `preset`, `date_from`/`date_to`, `amount_preset`, `amount_from`/`amount_to`, `sort`, `page`, `selected` (mã đơn hoặc mã hóa đơn).

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as ordering.routers.portal_invoices
    participant Service as ordering.services.invoices
    participant InvRepo as ordering.repository.invoices
    participant Repo as ordering.repository.orders
    participant DB as PostgreSQL

    Browser->>Router: staff_invoices() — GET /portal/ordering/invoices
    Note over Router: require_roles(Role.EMPLOYEE): thiếu phiên 401, sai vai trò 403
    Router->>Router: StaffInvoicesQuery.model_validate(query.model_dump(exclude_none=True))
    alt ValidationError hoặc ValueError
        Router->>Service: empty_staff_invoices_page(filters đã nhập)
        Service-->>Router: dict trang rỗng, không truy vấn DB
    else Bộ lọc hợp lệ
        Router->>Service: list_staff_invoices(session_factory, q, page, payment, preset, date_*, amount_*, sort, selected)
        Service->>Service: _staff_time_bounds(...) và _invoice_amount_bounds(...) từ services._staff_listing
        rect rgb(235, 245, 255)
            Note over Service,DB: session_factory() + transaction(db)
            opt Có selected và không có page
                Service->>InvRepo: read_a_staff_invoice_position(db, selected_code, bộ lọc, sort)
                InvRepo->>DB: read_a_staff_invoice_position() — SELECT row_number() OVER (ORDER BY sort) trên tập đã lọc
                DB-->>InvRepo: row
                InvRepo-->>Service: dict(order_code, position) | None
                opt Không thấy trong bộ lọc hiện tại
                    Service->>InvRepo: read_a_staff_invoice_position(db, selected_code, sort=sort_key)
                    InvRepo->>DB: read_a_staff_invoice_position() — SELECT row_number() không lọc
                    DB-->>InvRepo: row
                    InvRepo-->>Service: dict | None
                    Note over Service: Có thì bỏ bộ lọc, filters_cleared = True
                end
            end
            Service->>InvRepo: read_a_staff_invoice_count(db, bộ lọc)
            InvRepo->>DB: read_a_staff_invoice_count() — SELECT count(*) invoice JOIN order, payment
            DB-->>InvRepo: total
            InvRepo-->>Service: int
            Service->>InvRepo: read_staff_invoices(db, bộ lọc, sort, limit=20, offset)
            InvRepo->>DB: read_staff_invoices() — SELECT invoice JOIN order, payment ORDER BY sort LIMIT 20
            DB-->>InvRepo: rows
            InvRepo-->>Service: list[dict]
        end
        opt Có dòng được chọn
            Service->>Service: get_staff_invoice_by_order(session_factory, selected_code)
            rect rgb(235, 245, 255)
                Note over Service,DB: session_factory() + transaction(db) thứ hai
                Service->>InvRepo: read_a_invoice_by_order_code(db, code)
                InvRepo->>DB: read_a_invoice_by_order_code() — SELECT invoice JOIN order
                DB-->>InvRepo: row
                InvRepo-->>Service: dict | None
                opt Không có hóa đơn
                    Service->>Repo: read_a_order_status_by_code(db, code)
                    Repo->>DB: read_a_order_status_by_code() — SELECT order_status
                    DB-->>Repo: status | None
                    Repo-->>Service: str | None
                    Note over Service: LookupError, đặt selected_missing
                end
                Service->>Service: _normalize_invoice_snapshot(invoice_snapshot_json)
            end
        end
        Service->>Service: _pager_pages(page_no, page_count), _invoice_filter_query(filters, page)
        Service-->>Router: dict(invoices, total, page, selected_invoice, filters_cleared, ...)
    end
    alt HX-Request true
        Router-->>Browser: 200 ordering/portal/invoices/_results.html, no-store
    else Trang đầy đủ
        Router-->>Browser: 200 ordering/portal/invoices/list.html, no-store
    end
```
