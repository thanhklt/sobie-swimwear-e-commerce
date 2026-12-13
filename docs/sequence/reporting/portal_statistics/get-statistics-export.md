# R03 · UC-37 — GET /portal/reporting/statistics/export

Route chỉ dành cho Nhân viên có phiên portal quản trị (`portal_session`). Route nhận đầy đủ tham số bộ lọc giống [R02](get-statistics.md): `year` (mặc định năm hiện tại theo `Asia/Ho_Chi_Minh`, khóa năm hiện tại khi `period_type=year`), `group_by` (`product` / `staff` / `customer`), `limit` (`10` / `20` / `all`), `period_type` (`quarter` / `month` / `year`), cùng `month_count` và `start_month` khi chọn `month`.

```mermaid
sequenceDiagram
    actor B as Trình duyệt
    participant R as reporting.routers.portal_statistics
    participant XL as reporting.presenters.excel
    participant S as reporting.services.statistics
    participant OS as ordering.services.sales_stats
    participant OR as ordering.repository.stats
    participant CL as catalog.services.lookups
    participant CV as catalog.repository.variants
    participant CPR as catalog.repository.products
    participant IA as identity.services.accounts
    participant IAR as identity.repository.accounts
    participant DB as PostgreSQL
    B->>R: statistics_export() — GET /portal/reporting/statistics/export
    Note over B,R: SessionMiddleware đã xác thực cookie portal_session, require_roles(EMPLOYEE)
    R->>R: query.parse(current_year, current_month)
    opt Bộ lọc không hợp lệ
        R-->>B: 400 text thông báo lỗi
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
    R->>XL: build_statistics_xlsx(period_stats, now UTC)
    alt Lỗi tạo file
        R-->>B: 500 text Không xuất được file Excel
    else Thành công
        R->>XL: statistics_export_filename(period_stats)
        R-->>B: 200 xlsx, Content-Disposition attachment
    end
```
