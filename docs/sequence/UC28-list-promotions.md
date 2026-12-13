# UC-28 / UC-29 / UC-30 — Danh sách, bộ lọc và sắp xếp chương trình khuyến mãi

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as promotion.routers.portal_promotions
    participant S as promotion.services.listing
    participant SH as promotion.services.home_vouchers
    participant P as promotion.repository.promotions
    participant CF as Catalog Facade
    participant DB as PostgreSQL
    NV->>R: GET /portal/promotion/promotions?kind=&q=&status=&home=&sort=&date_from=&date_to=
    R->>R: Kiểm tra phiên Nhân viên và đọc PromotionListQuery
    R->>S: parse_filter_dates(kind, date_from, date_to)
    S-->>R: Khoảng lọc hợp lệ hoặc thông báo lỗi ngày
    R->>S: normalise_list_filters(kind, q, status, home, sort)
    S-->>R: Bộ tiêu chí lọc và sắp xếp hợp lệ theo loại khuyến mãi
    Note over R,S: HTML lấy cả khuyến mãi sản phẩm để khóa lựa chọn đang giảm giá trước khi lọc theo tab
    R->>S: list_promotions(db, fetch_kind)
    S->>P: read_promotions(db, fetch_kind)
    P->>DB: Đọc promotion và bảng con qua SQLModel ORM
    DB-->>P: Danh sách chương trình
    P-->>S: Bản ghi khuyến mãi
    S->>CF: get_products_by_keys(db, product_keys) & get_product_variant_prices(db, product_keys)
    CF->>DB: Đọc mã, tên và giá bán theo size của sản phẩm
    DB-->>CF: Thông tin sản phẩm và danh sách giá theo size
    S-->>R: Danh sách PromotionView (trạng thái, thứ tự trang chủ, điều kiện hiển thị, giá)
    R->>S: list_selectable_products(db)
    S->>CF: active_products_for_promotion(db)
    CF->>DB: Đọc sản phẩm đang bán, ảnh đầu tiên theo thứ tự gallery, danh mục, bộ sưu tập và giá theo size
    DB-->>CF: Mã, tên, khoảng giá và giá theo size
    R->>S: filter_promotions_by_date(rows, filter_from, filter_to)
    R->>S: filter_and_sort_promotions(rows, q, status, home, sort, product_names)
    Note over S: Bộ lọc trang chủ chỉ xét voucher CODE và dùng điều kiện hiển thị UC-09.
    S-->>R: Danh sách sau lọc từ khóa, trạng thái, trang chủ và sắp xếp
    alt Request từ trình sắp xếp trang chủ (Accept: application/json)
        R->>SH: voucher_home_order_version(danh sách CODE trước khi lọc)
        SH-->>R: home_order_version theo mã và vị trí của mọi voucher đã ghim
        R-->>NV: JSON PromotionList: promotions và home_order_version (Cache-Control: no-store)
    else Request giao diện quản trị (HTML)
        R-->>NV: promotion/portal/promotions/list.html chuẩn Portal (Cache-Control: no-store)
    end
```
