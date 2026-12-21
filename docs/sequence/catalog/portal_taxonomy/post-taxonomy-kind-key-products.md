# POST /portal/catalog/taxonomy/{kind}/{key}/products

UC-17 luồng 2d. Form gửi một hoặc nhiều giá trị `product_key`. Số sản phẩm trong thông báo là số sản phẩm vừa chuyển danh mục hoặc số liên kết bộ sưu tập vừa thêm.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant RouterCommon as catalog.routers._portal
    participant Service as catalog.services.taxonomy
    participant Common as catalog.services._common
    participant Repo as catalog.repository.taxonomy
    participant VariantsRepo as catalog.repository.variants
    participant Cache as catalog.cache
    participant DB as PostgreSQL
    participant Redis

    Browser->>Router: staff_taxonomy_products_add() — POST /portal/catalog/taxonomy/{kind}/{key}/products
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, kind sai 404, key sai 400
    Router->>Router: _submit_membership(submission, request, params, query, session_factory, remove=False)
    Router->>RouterCommon: _submit(submission, request, TaxonomyProductsForm, save, destination, load, section="membership", missing_destination)
    RouterCommon->>RouterCommon: TaxonomyProductsForm.model_validate(values)
    RouterCommon->>Service: add_taxonomy_products(session_factory, kind, key, body)
    Service->>Common: _write_transaction(session_factory)
    rect rgb(235, 245, 255)
        Note over Service,DB: _write_transaction: session_factory() + transaction(db)
        opt kind = categories
            Service->>Common: _lock_category_sizes(db)
            Common->>Repo: create_a_catalog_lock(db, "catalog.name.category")
            Repo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        end
        Service->>Common: _require_taxonomy_item(db, kind, key, key_share=kind == collections)
        Common->>Repo: read_a_taxonomy(db, kind, key, key_share)
        Repo->>DB: read_a_taxonomy() — SELECT category hoặc collection (FOR KEY SHARE với bộ sưu tập)
        Repo-->>Common: item | None
        Common-->>Service: item hoặc CatalogError 404
        Service->>Service: _require_taxonomy_products(db, body)
        Service->>Repo: read_a_product_count_by_keys(db, keys)
        Repo->>DB: read_a_product_count_by_keys() — SELECT count product
        Repo-->>Service: int
        Note over Service: Thiếu sản phẩm → CatalogError 404
        alt kind = categories
            Service->>Service: _move_category_products(db, key, item.category_size_type, keys)
            Service->>Repo: read_categories_size_types(db, keys)
            Repo->>DB: read_categories_size_types() — SELECT DISTINCT category_size_type
            Repo-->>Service: set[str]
            Note over Service: Khác loại size → CatalogError 409
            Service->>VariantsRepo: read_sizes_for_variants(db, product_keys=keys)
            VariantsRepo->>DB: read_sizes_for_variants() — SELECT DISTINCT size_name JOIN variant
            VariantsRepo-->>Service: set[str]
            Service->>Common: _check_size_type(size_type, names, field="product_key")
            Common-->>Service: OK hoặc CatalogError 409
            Service->>Repo: update_products_category(db, key, keys)
            Repo->>DB: update_products_category() — UPDATE product SET product_category_key RETURNING
            Repo-->>Service: added
        else kind = collections
            Service->>Repo: create_product_collections(db, key, keys)
            Repo->>DB: create_product_collections() — INSERT product_collection ON CONFLICT DO NOTHING RETURNING
            Repo-->>Service: added
            Note over Service: IntegrityError 23503 → CatalogError 404
        end
    end
    Service->>Cache: invalidate(TAXA, PRODUCTS)
    Cache->>Redis: invalidate() — DEL catalog:taxa catalog:products
    Service-->>RouterCommon: added
    alt Thành công
        RouterCommon->>RouterCommon: _redirect(request, taxonomy_url(kind, added=n))
        RouterCommon-->>Browser: 303 hoặc HTMX 200 + HX-Redirect
    else ValidationError, CatalogError hoặc SQLAlchemyError
        RouterCommon->>Router: load() = _taxonomy_page(request, session_factory, kind, current, required_key)
        Router->>Service: get_taxonomy_page(session_factory, kind, current, required_key)
        Note over Service,DB: Đọc lại hai khung như sơ đồ GET /portal/catalog/taxonomy/{kind}, danh mục gọi thêm _common._require_taxonomy_item
        alt Danh mục không còn (CatalogError 404)
            RouterCommon-->>Browser: 303 hoặc HX-Redirect → missing_destination (missing=1)
        else Tải lại được
            RouterCommon->>RouterCommon: _render(request, "portal/taxonomy/page", context, status)
            RouterCommon-->>Browser: 400/404/409/503 trang hai khung kèm lỗi
        end
    end
```
