# R02 · UC-37 — GET /portal/reporting/statistics

Route dùng phiên của portal quản trị (`portal_session`) và chỉ cho Nhân viên truy cập. Tham số bộ lọc gồm: `year` (`1900–9999`, mặc định năm hiện tại theo `Asia/Ho_Chi_Minh`), `group_by` (`product` mặc định / `staff` / `customer`), `limit` (`10` mặc định / `20` / `all`), `period_type` (`quarter` mặc định / `month` / `year`), cùng `month_count` (`3`, `6`, `9`, `12`) và `start_month` (`1..13-month_count`) khi chọn `month`. Ở chế độ `year`, hệ thống cố định `year` theo năm hiện tại và hiển thị biểu đồ tròn cơ cấu doanh thu. Doanh thu được ghi nhận theo thời điểm đơn chuyển sang `DELIVERED` trong `Asia/Ho_Chi_Minh`.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as reporting.routers.portal_statistics
    participant XL as reporting.presenters.excel
    participant CH as reporting.presenters.charts
    participant S as reporting.services.statistics
    participant OS as ordering.services.sales_stats
    participant OR as ordering.repository.stats
    participant CL as catalog.services.lookups
    participant CV as catalog.repository.variants
    participant CPR as catalog.repository.products
    participant IA as identity.services.accounts
    participant IAR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: statistics() — GET /portal/reporting/statistics
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE)
    R->>R: query.parse(current_year, current_month)
    opt Bộ lọc không hợp lệ
        alt HTMX không phải đổi trang
            R-->>B: 400 reporting/portal/_date_error.html, HX-Retarget statistics-errors
        else Trang đầy đủ
            R->>R: query.fallback(current_year, current_month)
        end
    end
    R->>S: get_statistics_data(session_factory, year, reference_year, period_type, group_by, limit_value, month_count, start_month)
    S->>S: _period_buckets(year, period_type, month_count, start_month)
    loop Ba năm gần nhất
        S->>OS: get_sales_stats(db, starts_at, ends_before)
        OS->>OR: read_sales_stats(db, starts_at, ends_before)
        OR->>DB: read_sales_stats() — SELECT doanh thu và giá vốn đơn giao thành công
    end
    S->>S: _collect_grouped_revenues(db, bucket_bounds, group_by)
    alt group_by product
        loop Mỗi kỳ
            S->>OS: get_variant_revenues(db, starts_at, ends_before)
            OS->>OR: read_variant_revenues(db, starts_at, ends_before)
            OR->>DB: read_variant_revenues() — SELECT doanh thu theo biến thể
        end
        opt Có dữ liệu
            S->>CL: get_variants(db, variant_keys)
            CL->>CV: read_variants(db, variant_keys)
            CV->>DB: read_variants() — SELECT variant JOIN product
        end
    else group_by staff hoặc customer
        loop Mỗi kỳ
            S->>OS: get_staff_revenues hoặc get_customer_revenues(db, starts_at, ends_before)
            OS->>OR: read_staff_revenues hoặc read_customer_revenues(db, starts_at, ends_before)
            OR->>DB: read_staff_revenues() hoặc read_customer_revenues() — SELECT doanh thu theo tài khoản
        end
        opt Có account_key
            S->>IA: account_display_names(db, account_keys)
            IA->>IAR: read_accounts_display_names(db, keys)
            IAR->>DB: read_accounts_display_names() — SELECT account_name, account_email
        end
    end
    opt period_type quarter và group_by product
        S->>CL: get_product_thumbnails(db, codes)
        CL->>CPR: read_products_thumbnails(db, codes)
        CPR->>DB: read_products_thumbnails() — SELECT ảnh gallery_order_no bằng 1
    end
    S->>S: xếp hạng, cắt theo limit, _share_percent(...)
    S-->>R: (PeriodStatistics, QuarterlyStatistics)
    R->>R: _statistics_export_url(request, period_stats)
    R->>XL: statistics_export_filename(period_stats)
    R->>CH: statistics_context(period_stats, current_year)
    R-->>B: 200 hoặc 400 statistics/page.html, _statistics.html hoặc _statistics_page.html theo HTMX
```

Nút **Xuất Excel** mang đầy đủ tham số bộ lọc đang hiển thị (`year`, `group_by`, `limit`, `period_type`, và `month_count`/`start_month` khi theo tháng) và gọi endpoint [R03](get-statistics-export.md). Phản hồi đổi bộ lọc thay `href`, `download` và `data-filename` của nút qua OOB theo tên file tương ứng với bộ lọc. Khi điều hướng qua `#main-content`, nút đi cùng mảnh trang.
