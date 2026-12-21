# C18 — POST /portal/catalog/taxonomy/{kind}

Popup Danh mục nhận `name` và `size_type`. Popup Bộ sưu tập nhận `name`, ảnh `banner_image` bắt buộc, `banner_description` và danh sách `product_key` tùy chọn qua multipart. Loại không hỗ trợ trả 404, tên trùng trả 409. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant RouterCommon as catalog.routers._portal
    participant Service as catalog.services.taxonomy
    participant Common as catalog.services._common
    participant Repo as catalog.repository.taxonomy
    participant Cache as catalog.cache
    participant DB as PostgreSQL
    participant Redis
    participant Disk as Ổ đĩa static/images/collections

    Browser->>Router: staff_taxonomy_create() — POST /portal/catalog/taxonomy/{kind}
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, kind sai 404
    Router->>RouterCommon: _submit(submission, request, CategoryCreateForm hoặc CollectionCreateForm, save, destination, load, section="create", redirect_303=True)
    RouterCommon->>RouterCommon: tách tệp banner_image, gom product_key lặp, model.model_validate(values)
    RouterCommon->>Router: save(body)
    Router->>Service: create_taxonomy(session_factory, kind, body)
    Note over Service: Bộ sưu tập thiếu banner_image → CatalogError 400
    Service->>Service: _taxonomy_write(session_factory, kind, body)
    Service->>Service: _validate_taxonomy_name(body.name)
    opt kind = collections
        Service->>Service: _store_banner(upload) — kiểm tra JPEG/PNG/WebP tối đa 5 MB
        Service->>Disk: _write_banner(path, data) — ghi tệp mới
    end
    Service->>Common: _write_transaction(session_factory)
    rect rgb(235, 245, 255)
        Note over Service,DB: _write_transaction: session_factory() + transaction(db)
        Service->>Repo: create_a_catalog_lock(db, "catalog.name.category hoặc collection")
        Repo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        Service->>Service: _require_unique_taxonomy_name(db, kind, name)
        Service->>Repo: read_a_taxonomy_by_name(db, kind, name)
        Repo->>DB: read_a_taxonomy_by_name() — SELECT theo tên chuẩn hóa
        Repo-->>Service: UUID | None
        Note over Service: Trùng tên → CatalogError 409
        alt kind = categories
            Service->>Repo: create_a_category(db, name, size_type)
            Repo->>DB: create_a_category() — INSERT category
            Repo-->>Service: category_key
        else kind = collections
            opt Có product_key
                Service->>Service: _require_taxonomy_products(db, body)
                Service->>Repo: read_a_product_count_by_keys(db, keys)
                Repo->>DB: read_a_product_count_by_keys() — SELECT count product
                Repo-->>Service: int
                Note over Service: Thiếu sản phẩm → CatalogError 404
            end
            Service->>Repo: create_a_collection(db, name, image_url, banner_description)
            Repo->>DB: create_a_collection() — INSERT collection
            Repo-->>Service: collection_key
            opt Có product_key
                Service->>Repo: create_product_collections(db, key, keys)
                Repo->>DB: create_product_collections() — INSERT product_collection ON CONFLICT DO NOTHING
                Note over Service: IntegrityError 23503 → CatalogError 404
            end
        end
    end
    alt Lỗi trong _taxonomy_write
        Service->>Disk: _unlink_banner(image_url) — xóa tệp vừa ghi
        Service-->>RouterCommon: CatalogError (rollback)
    end
    Service->>Cache: invalidate(TAXA, PRODUCTS)
    Cache->>Redis: invalidate() — DEL catalog:taxa catalog:products
    Service-->>Router: key
    alt kind = collections
        Router->>Service: get_created_collection_query(session_factory, key, query)
        Service->>Common: _read_session(session_factory)
        Service->>Repo: read_collections_for_staff(db)
        Repo->>DB: read_collections_for_staff() — SELECT collection
        Service->>Service: _sort_taxonomy_items(db, "collections", items, sort)
        Service->>Repo: read_product_counts_by_taxonomy(db, "collections")
        Repo->>DB: read_product_counts_by_taxonomy() — SELECT count GROUP BY
        Service->>Service: _collection_name_keys(db, q)
        opt q không rỗng
            Service->>Repo: read_taxonomies(db, "collections", q)
            Repo->>DB: read_taxonomies() — SELECT collection ILIKE
        end
        Service-->>Router: query có collection_key và collection_page chứa mục mới
    else kind = categories
        Router->>Router: query.model_copy(category_key=key, page=1)
    end
    Router-->>RouterCommon: current
    alt Thành công
        RouterCommon-->>Browser: 303 → taxonomy_url(kind, current, page=1, created=1)
    else ValidationError, CatalogError hoặc SQLAlchemyError
        RouterCommon->>Router: load() = _taxonomy_page(request, session_factory, kind, query)
        Router->>Service: get_taxonomy_page(session_factory, kind, query)
        Note over Service,DB: Đọc lại hai khung như sơ đồ GET /portal/catalog/taxonomy/{kind}
        RouterCommon->>RouterCommon: _render(request, "portal/taxonomy/page", context, status)
        RouterCommon-->>Browser: 400/404/409/503 trang hai khung, popup tạo giữ dữ liệu và lỗi
    end
```
