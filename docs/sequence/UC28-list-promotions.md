# UC-28 / UC-29 / UC-30 — Danh sách và lọc chương trình khuyến mãi

```mermaid
sequenceDiagram
    actor NV as Nhân viên
    participant R as Route Promotion
    participant S as Promotion Service
    participant P as Promotion Repository
    participant CF as Catalog Facade
    participant DB as PostgreSQL
    NV->>R: GET /admin/promotions?kind=&date_from=&date_to=
    R->>R: Kiểm tra phiên Nhân viên và đọc PromotionListQuery
    R->>S: parse_filter_dates(kind, date_from, date_to)
    S-->>R: Khoảng lọc hợp lệ hoặc thông báo lỗi ngày
    R->>S: list_promotions(db, kind)
    S->>P: list_promotions(db, kind)
    P->>DB: Đọc promotion và bảng con qua SQLModel ORM
    DB-->>P: Danh sách chương trình
    P-->>S: Bản ghi khuyến mãi
    S->>CF: get_products_by_keys(db, product_keys) & get_product_variant_prices(db, product_keys)
    CF->>DB: Đọc mã, tên và giá bán theo size của sản phẩm
    DB-->>CF: Thông tin sản phẩm và danh sách giá theo size
    S-->>R: Danh sách PromotionView (trạng thái, thứ tự trang chủ, giá gốc và giá sau giảm)
    R->>S: filter_promotions_by_date(rows, filter_from, filter_to)
    S-->>R: Danh sách sau lọc giao khoảng thời gian
    R->>S: list_selectable_products(db)
    S->>CF: active_products_for_promotion(db)
    CF->>DB: Đọc sản phẩm đang bán và giá theo size để chọn khi tạo
    DB-->>CF: Mã, tên, khoảng giá và giá theo size
    R-->>NV: Trang danh sách khuyến mãi (Cache-Control: no-store)
```