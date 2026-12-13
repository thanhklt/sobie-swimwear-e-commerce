# C19 — POST /portal/catalog/taxonomy/{kind}/{key}/edit

Bộ sưu tập dùng multipart với `name`, tệp `banner_image` tùy chọn và `banner_description`. Khi không chọn tệp mới, biểu mẫu giữ ảnh đã lưu. Danh mục nhận `name` và `size_type`. Nhân viên có thể sửa mục đang liên kết với sản phẩm đã nhập kho. Form staff trả `Cache-Control: no-store` và `Vary: HX-Request`.

Nếu đổi loại size, giao dịch kiểm tra size của mọi biến thể của danh mục trước khi cập nhật. Lỗi trả 409 và giữ dữ liệu cũ.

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
    participant Disk as Ổ đĩa static/images/collections

    Browser->>Router: staff_taxonomy_edit() — POST /portal/catalog/taxonomy/{kind}/{key}/edit
    Note over Router: _employee → require_roles(Role.EMPLOYEE). _CatalogStaffRoute: thiếu phiên 401, sai vai trò 403, kind sai 404, key sai 400
    opt query.source = detail
        Router->>Service: get_taxonomy_detail(kind, key, query)
        Service-->>Router: TaxonomyListQuery
    end
    Router->>RouterCommon: _submit(submission, request, CategoryEditForm hoặc CollectionForm, save, destination, load, section="edit", item_key=key)
    RouterCommon->>RouterCommon: tách tệp banner_image (chỉ nhận một tệp), model.model_validate(values)
    RouterCommon->>Service: rename_taxonomy(session_factory, kind, key, body)
    Service->>Service: _taxonomy_write(session_factory, kind, body)
    Service->>Service: _validate_taxonomy_name(body.name)
    opt Bộ sưu tập có tệp banner mới
        Service->>Service: _store_banner(upload) — kiểm tra JPEG/PNG/WebP tối đa 5 MB
        Service->>Disk: _write_banner(path, data) — ghi tệp mới
    end
    Service->>Common: _write_transaction(session_factory)
    rect rgb(235, 245, 255)
        Note over Service,DB: _write_transaction: session_factory() + transaction(db)
        Service->>Repo: create_a_catalog_lock(db, "catalog.name.category hoặc collection")
        Repo->>DB: create_a_catalog_lock() — SELECT pg_advisory_xact_lock
        Service->>Common: _require_taxonomy_item(db, kind, key, lock=True)
        Common->>Repo: read_a_taxonomy(db, kind, key, lock=True)
        Repo->>DB: read_a_taxonomy() — SELECT ... FOR UPDATE
        Repo-->>Common: item | None
        Common-->>Service: item hoặc CatalogError 404
        Service->>Service: _require_unique_taxonomy_name(db, kind, name, exclude_key=key)
        Service->>Repo: read_a_taxonomy_by_name(db, kind, name, exclude_key=key)
        Repo->>DB: read_a_taxonomy_by_name() — SELECT theo tên chuẩn hóa
        Repo-->>Service: UUID | None
        Note over Service: Trùng tên → CatalogError 409
        alt kind = collections
            Service->>Repo: update_a_collection(db, item, name, image_url, description)
            Repo->>DB: update_a_collection() — UPDATE collection khi commit
        else kind = categories
            opt size_type thay đổi
                Service->>VariantsRepo: read_sizes_for_variants(db, category_key=key)
                VariantsRepo->>DB: read_sizes_for_variants() — SELECT DISTINCT size_name của biến thể trong danh mục
                VariantsRepo-->>Service: set[str]
                Service->>Common: _check_size_type(size_type, names, field="size_type")
                Common-->>Service: OK hoặc CatalogError 409
            end
            Service->>Repo: update_a_category(db, item, name, size_type)
            Repo->>DB: update_a_category() — UPDATE category khi commit
        end
    end
    alt Lỗi trong _taxonomy_write
        Service->>Disk: _unlink_banner(image_url) — xóa tệp vừa ghi
        Service-->>RouterCommon: CatalogError (rollback)
    end
    Service->>Cache: invalidate(TAXA, PRODUCTS)
    Cache->>Redis: invalidate() — DEL catalog:taxa catalog:products
    Service->>Service: _remove_unused_banner(session_factory, old_image)
    opt Banner cũ bị thay và nằm dưới /static/images/collections/
        Service->>Common: _read_session(session_factory)
        Service->>Repo: read_a_collection_banner_exists(db, old_image)
        Repo->>DB: read_a_collection_banner_exists() — SELECT collection theo banner URL
        Repo-->>Service: bool
        opt Không còn tham chiếu
            Service->>Disk: _unlink_banner(old_image) — unlink tệp
        end
    end
    Service-->>RouterCommon: None
    alt Thành công
        RouterCommon->>RouterCommon: _redirect(request, taxonomy_url(kind, current, saved=1))
        RouterCommon-->>Browser: 303 hoặc HTMX 200 + HX-Redirect
    else ValidationError, CatalogError hoặc SQLAlchemyError
        RouterCommon->>Router: load() = _taxonomy_page(request, session_factory, kind, current)
        Router->>Service: get_taxonomy_page(session_factory, kind, current)
        Note over Service,DB: Đọc lại hai khung như sơ đồ GET /portal/catalog/taxonomy/{kind}
        alt Mục còn trong danh sách
            RouterCommon->>RouterCommon: _render(request, "portal/taxonomy/page", context, status)
            RouterCommon-->>Browser: 400/404/409/503 trang hai khung, form sửa giữ dữ liệu và lỗi
        else Không tải lại được hoặc mục không còn
            RouterCommon-->>Browser: status catalog/_common/error.html
        end
    end
```
