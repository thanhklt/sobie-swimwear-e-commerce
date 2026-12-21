# C13 — POST /portal/catalog/products/{product_key}/gallery

Nhận các cặp `gallery_key` và `order_no` cho ảnh đã lưu, các tệp `gallery_image` và vị trí `upload_order_no` tùy chọn cho từng tệp qua multipart/form-data. Nếu không gửi `upload_order_no`, ảnh mới nối sau ảnh đã lưu còn giữ lại. Nội dung ảnh nằm trên Cloudflare R2, PostgreSQL lưu URL công khai. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_products
    participant Helper as catalog.routers._portal
    participant Service as catalog.services.products
    participant Storage as catalog.gallery_storage
    participant Cache as catalog.cache
    participant ProductsRepo as catalog.repository.products
    participant VariantsRepo as catalog.repository.variants
    participant InvService as inventory.services.goods_receipts
    participant InvRepo as inventory.repository.goods_receipts
    participant DB as PostgreSQL
    participant Redis
    participant R2 as Cloudflare R2

    Browser->>Router: staff_product_gallery() — POST /portal/catalog/products/{product_key}/gallery
    Note over Router: _employee() → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, khóa sai 400
    Router->>Router: _submit_editor(..., GalleryForm, partial(replace_gallery, ...), "gallery", repeated=gallery_key, order_no, upload_order_no)
    Router->>Helper: _submit(submission, request, GalleryForm, save, destination, page="portal/products/list", load=_workspace(...))
    Helper->>Helper: submission.form_data(), chỉ nhận tệp gallery_image, từ chối image_url, GalleryForm.model_validate(values)
    Helper->>Service: replace_gallery(session_factory, product_key, body)
    Service->>Storage: validate_images(body.gallery_image)
    Storage->>Storage: _inspect_image(upload) — tối đa 5 MB, JPEG/PNG/WebP
    Storage-->>Service: list[GalleryImage]
    rect rgb(235, 245, 255)
        Note over Service,DB: _gallery_transaction → _common._write_transaction(session_factory): session + transaction
        Service->>Service: _require_product(db, product_key, lock=True)
        Service->>ProductsRepo: read_a_product_by_key(db, product_key, lock=True)
        ProductsRepo->>DB: read_a_product_by_key() — SELECT product FOR UPDATE
        DB-->>ProductsRepo: Product | None
        ProductsRepo-->>Service: Product | None (None thì CatalogError 404)
        Service->>Service: _require_editable(db, product_key)
        Service->>VariantsRepo: read_variants_by_product_key(db, product_key)
        VariantsRepo->>DB: read_variants_by_product_key() — SELECT variant JOIN size
        DB-->>VariantsRepo: rows
        VariantsRepo-->>Service: list[dict]
        Service->>InvService: has_confirmed_receipt(db, variant_keys)
        InvService->>InvRepo: read_a_goods_receipt_detail_exists_for_confirmed_receipts(db, variant_keys)
        InvRepo->>DB: read_a_goods_receipt_detail_exists_for_confirmed_receipts() — SELECT detail JOIN receipt CONFIRMED LIMIT 1
        DB-->>InvRepo: row | None
        InvRepo-->>InvService: bool
        InvService-->>Service: bool (true thì CatalogError 409)
        Service->>ProductsRepo: read_galleries(db, product_key)
        ProductsRepo->>DB: read_galleries() — SELECT gallery
        DB-->>ProductsRepo: rows
        ProductsRepo-->>Service: list[Gallery]
        alt gallery_key không thuộc sản phẩm
            Service-->>Helper: CatalogError 400 "Ảnh không thuộc sản phẩm..."
        else Đang bán và xóa hết ảnh
            Service-->>Helper: CatalogError 409 "Không thể xóa ảnh cuối cùng khi đang bán"
        end
        opt Có tệp mới
            Service->>Storage: upload_images(product_id, uploads, attempted)
            Storage->>R2: _put_object(image, key, write_id) — PUT product-image/SP-xxxx/uuid.ext
            R2-->>Storage: OK hoặc lỗi (CatalogError 503)
            Storage-->>Service: list[url]
        end
        Note over Service: Ghép ảnh cũ theo order_no và ảnh mới theo upload_order_no, đánh lại thứ tự
        Service->>ProductsRepo: update_galleries(db, product_key, rows)
        ProductsRepo->>DB: update_galleries() — DELETE gallery rồi INSERT theo thứ tự mới
        Note over Service,DB: Thoát khối: COMMIT, lỗi thì ROLLBACK
    end
    alt Thành công
        Service->>Cache: invalidate(PRODUCTS)
        Cache->>Redis: invalidate() — DEL catalog:products (lỗi chỉ ghi log)
        Service->>Service: _remove_unused_gallery_images(session_factory, ảnh cũ bị bỏ)
        opt Có URL do kho quản lý bị bỏ
            Service->>ProductsRepo: read_galleries_referenced_urls(db, urls)
            ProductsRepo->>DB: read_galleries_referenced_urls() — SELECT gallery_url
            DB-->>ProductsRepo: rows
            ProductsRepo-->>Service: set[str]
            loop URL không còn được tham chiếu
                Service->>Storage: delete_owned_image(url, None)
                Storage->>R2: _delete_owned(url, write_id) — HEAD rồi DELETE nếu đúng owner
            end
        end
        Service-->>Helper: None
        Helper->>Helper: _redirect(request, edit_url + "?tab=gallery&saved=1" kèm bộ lọc)
        Helper-->>Router: Response
        Router-->>Browser: 303 → /portal/catalog/products/{key}/edit (HTMX: 200 + HX-Redirect)
    else Lỗi trong khối giao dịch
        Service->>Service: _remove_unused_gallery_images(session_factory, attempted)
        Note over Service,R2: Dọn ảnh vừa tải lên không còn tham chiếu, cùng luồng như trên với write_id
        Service-->>Helper: CatalogError
        Helper->>Router: load() → _workspace(session_factory, query, product_key)
        Router->>Service: list_staff_products(session_factory, query)
        Router->>Service: get_product_editor(session_factory, product_key)
        Note over Service,DB: Đọc lại như GET /portal/catalog/products/{product_key}/edit
        Service-->>Router: context
        Router-->>Helper: context
        Helper->>Helper: _render(request, "portal/products/list", context, status) giữ submitted_gallery
        Helper-->>Router: TemplateResponse
        Router-->>Browser: 400, 404, 409 hoặc 503 catalog/portal/products/list.html, form_section=gallery
    end
```
