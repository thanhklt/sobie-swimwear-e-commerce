# C11 — POST /portal/catalog/products/{product_key}/status

Nhận `status=ACTIVE|INACTIVE`. Nhân viên có thể mở bán hoặc ngừng bán bất cứ lúc nào, kể cả sau khi xác nhận nhập kho hoặc khi chưa có biến thể, giá, ảnh hay tồn kho. Ngừng bán chặn mua tất cả size. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant Cache as catalog.cache
    participant ProductsRepo as catalog.repository.products
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: staff_product_status() — POST /portal/catalog/products/{product_key}/status
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, khóa sai 400
    Router->>Router: _submit_editor(submission, request, session_factory, product_key, query, ProductStatusForm, partial(change_product_status, ...), "status")
    Router->>Helper: _submit(submission, request, ProductStatusForm, save, destination, page="portal/products/list", load=_workspace(...))
    Helper->>Helper: submission.form_data(), từ chối tệp, ProductStatusForm.model_validate(values)
    Helper->>Service: change_product_status(session_factory, product_key, body)
    rect rgb(235, 245, 255)
        Note over Service,DB: _common._write_transaction(session_factory): session + transaction
        Service->>Service: _require_product(db, product_key, lock=True)
        Service->>ProductsRepo: read_a_product_by_key(db, product_key, lock=True)
        ProductsRepo->>DB: read_a_product_by_key() — SELECT product FOR UPDATE
        DB-->>ProductsRepo: Product | None
        ProductsRepo-->>Service: Product | None (None thì CatalogError 404)
        Service->>ProductsRepo: update_a_product(db, product)
        ProductsRepo->>DB: update_a_product() — UPDATE product_status, product_updated_at (flush)
        Note over Service,DB: Thoát khối: COMMIT, lỗi thì ROLLBACK (lỗi DB 503)
    end
    alt Thành công
        Service->>Cache: invalidate(PRODUCTS, TAXA)
        Cache->>Redis: invalidate() — DEL catalog:products catalog:taxa (lỗi chỉ ghi log)
        Service-->>Helper: None
        Helper->>Helper: _redirect(request, edit_url + "?tab=status&saved=1" kèm bộ lọc)
        Helper-->>Router: Response
        Router-->>Browser: 303 → /portal/catalog/products/{key}/edit (HTMX: 200 + HX-Redirect)
    else ValidationError hoặc CatalogError
        Helper->>Router: load() → _workspace(session_factory, query, product_key)
        Router->>Service: list_staff_products(session_factory, query)
        Router->>Service: get_product_editor(session_factory, product_key)
        Note over Service,DB: Đọc lại như GET /portal/catalog/products/{product_key}/edit
        Service-->>Router: context
        Router-->>Helper: context
        Helper->>Helper: _render(request, "portal/products/list", context, status)
        Helper-->>Router: TemplateResponse
        Router-->>Browser: 400, 404 hoặc 503 catalog/portal/products/list.html, form_section=status
    end
```
