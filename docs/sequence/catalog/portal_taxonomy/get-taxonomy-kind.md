# C17 — GET /portal/catalog/taxonomy/{kind}

Loại hợp lệ gồm `categories` và `collections`. Trang staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

Hai loại dùng bố cục hai khung. Khung trái nhận `q`, `availability` (`all`, `with_products`, `empty`) và `sort` (mặc định `count_desc`). Bộ sưu tập nhận thêm `home` (`all`, `shown`, `hidden`) và `collection_page`. Khung phải nhận `category_key` hoặc `collection_key`, `product_q`, `product_status` (`all`, `active`, `inactive`) và `page`.

```mermaid
sequenceDiagram
    actor Browser as Trình duyệt (Nhân viên)
    participant Router as catalog.routers.portal_taxonomy
    participant RouterCommon as catalog.routers._portal
    participant Service as catalog.services.taxonomy
    participant Common as catalog.services._common
    participant Repo as catalog.repository.taxonomy
    participant ProductsRepo as catalog.repository.products
    participant DB as PostgreSQL

    Browser->>Router: staff_taxonomy() — GET /portal/catalog/taxonomy/{kind}
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 303 → portal_login, sai vai trò 403, kind sai 404 (register_validation_page), query sai 400
    Router->>RouterCommon: _page(request, "portal/taxonomy/page", load)
    RouterCommon->>Router: await load = _taxonomy_page(request, session_factory, kind, query)
    Router->>Service: get_taxonomy_page(session_factory, kind, query, required_key=None)
    Service->>Common: _read_session(session_factory)
    Common-->>Service: db (lỗi SQLAlchemy/OSError → CatalogError 503)
    alt kind = collections
        Service->>Repo: read_collections_for_staff(db)
        Repo->>DB: read_collections_for_staff() — SELECT collection
        DB-->>Repo: rows
        Repo-->>Service: list[dict]
        Service->>Service: _collection_name_keys(db, q)
        opt q không rỗng
            Service->>Repo: read_taxonomies(db, "collections", q)
            Repo->>DB: read_taxonomies() — SELECT collection theo tên chuẩn hóa ILIKE
            Repo-->>Service: list[dict]
        end
        Service->>Service: _match_collection_names(home_collections, keys)
    else kind = categories
        Service->>Repo: read_taxonomies(db, "categories", q)
        Repo->>DB: read_taxonomies() — SELECT category kèm size_type
        Repo-->>Service: list[dict]
    end
    opt kind = collections hoặc có q
        Service->>Repo: read_taxonomies(db, "categories")
        Repo->>DB: read_taxonomies() — SELECT category
        Repo-->>Service: categories
    end
    opt kind = collections
        Service->>ProductsRepo: read_products(db, {"sort": "name_asc"}, staff=True)
        ProductsRepo->>DB: read_products() — SELECT product JOIN gender + giá + ảnh đầu
        ProductsRepo-->>Service: creation_products
        opt có sản phẩm
            Service->>Repo: read_products_taxonomies(db, "collections", product_keys)
            Repo->>DB: read_products_taxonomies() — SELECT product_collection JOIN collection
            Repo-->>Service: dict[product_key, list]
        end
    end
    Service->>Service: _sort_taxonomy_items(db, kind, items, sort)
    Service->>Repo: read_product_counts_by_taxonomy(db, kind)
    Repo->>DB: read_product_counts_by_taxonomy() — SELECT count GROUP BY taxonomy
    Repo-->>Service: dict[key, count]
    Service->>Service: _taxonomy_panels(db, kind, items, query)
    Note over Service: _filter_taxonomy_items lọc availability/home, _common._pagination chọn trang (bộ sưu tập 7 mục/trang)
    opt có mục được chọn
        Service->>Repo: read_products_by_taxonomy(db, kind, key, q=product_q, page, limit=10, status)
        Repo->>DB: read_products_by_taxonomy() — SELECT count + SELECT product kèm giá min/max
        Repo-->>Service: products, total
    end
    Service-->>Router: context dict
    Note over Router: gắn selected_item, taxonomy_url, taxonomy_query_string
    Router-->>RouterCommon: context
    alt Thành công
        RouterCommon->>RouterCommon: _render(request, "portal/taxonomy/page", context)
        RouterCommon-->>Browser: 200 catalog/portal/taxonomy/page.html (no-store, Vary HX-Request)
    else CatalogError
        RouterCommon-->>Browser: exc.status catalog/_common/error.html
    else SQLAlchemyError
        RouterCommon-->>Browser: 503 catalog/_common/error.html
    end
```
