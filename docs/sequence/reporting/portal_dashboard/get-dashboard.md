# R01 · UC-37 — GET /portal/reporting/dashboard

Route dùng phiên của portal quản trị và chỉ cho Nhân viên truy cập. Ngày nhận dạng `dd/mm/yyyy` hoặc `YYYY-MM-DD`. Khi lọc khoảng ngày, gửi `from_date` và `to_date` với `from_date` nhỏ hơn `to_date`. Nút **Hôm nay** và **Hôm qua** gửi riêng `report_date` để xem một ngày. Khi bỏ các tham số ngày, dashboard lấy tháng hiện tại. Kỳ bao gồm cả ngày cuối theo `Asia/Ho_Chi_Minh`.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as reporting.routers.portal_dashboard
    participant S as reporting.services.dashboard
    participant OS as ordering.services.sales_stats
    participant OR as ordering.repository.stats
    participant IG as inventory.services.goods_receipts
    participant IR as inventory.repository.goods_receipts
    participant CL as catalog.services.lookups
    participant CV as catalog.repository.variants
    participant CPR as catalog.repository.products
    participant DB as PostgreSQL
    B->>R: dashboard() — GET /portal/reporting/dashboard
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE)
    R->>R: query.period(current_month)
    opt Ngày không hợp lệ
        alt HTMX không phải đổi trang
            R-->>B: 400 reporting/portal/_date_error.html, HX-Retarget dashboard-errors
        else Trang đầy đủ
            R->>R: query.previous_period(current_month)
        end
    end
    R->>S: get_dashboard(session_factory, period)
    S->>S: period.utc_bounds()
    S->>OS: get_sales_stats(db, starts_at, ends_before)
    OS->>OR: read_sales_stats(db, starts_at, ends_before)
    OR->>DB: read_sales_stats() — SELECT doanh thu, giá vốn, đơn theo trạng thái, số lượng theo biến thể
    S->>IG: get_purchase_totals(db, starts_at, ends_before)
    IG->>IR: read_goods_receipt_totals_by_supplier(db, starts_at, ends_before)
    IR->>DB: read_goods_receipt_totals_by_supplier() — SELECT tổng phiếu nhập đã xác nhận theo nhà cung cấp
    S->>CL: get_variants(db, variant_keys)
    CL->>CV: read_variants(db, variant_keys)
    CV->>DB: read_variants() — SELECT variant JOIN product
    S->>S: cộng theo sản phẩm, lấy top 10
    S->>CL: get_product_thumbnails(db, codes)
    CL->>CPR: read_products_thumbnails(db, codes)
    CPR->>DB: read_products_thumbnails() — SELECT ảnh gallery_order_no bằng 1
    S->>S: order_status_labels()
    Note over S: Đọc ordering.statuses.ORDER_STATUS_LABELS qua ordering.facade.order_status_labels()
    S-->>R: Dashboard
    R-->>B: 200 hoặc 400 dashboard/page.html, _dashboard.html hoặc _dashboard_page.html theo HTMX
```
