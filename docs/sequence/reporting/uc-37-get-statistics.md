# R02 · UC-37 — GET /portal/reporting/statistics

Route dùng phiên của portal quản trị (`portal_session`) và chỉ cho Nhân viên truy cập. Tham số bộ lọc gồm: `year` (`1900–9999`, mặc định năm hiện tại theo `Asia/Ho_Chi_Minh`), `group_by` (`product` mặc định / `staff` / `customer`), `limit` (`10` mặc định / `20` / `all`), `period_type` (`quarter` mặc định / `month` / `year`), cùng `month_count` (`3`, `6`, `9`, `12`) và `start_month` (`1..13-month_count`) khi chọn `month`. Ở chế độ `year`, hệ thống cố định `year` theo năm hiện tại và hiển thị biểu đồ tròn cơ cấu doanh thu. Doanh thu được ghi nhận theo thời điểm đơn chuyển sang `DELIVERED` trong `Asia/Ho_Chi_Minh`.

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Session as SessionMiddleware
    participant Route as reporting.routers.portal_statistics
    participant Charts as reporting.presenters.charts
    participant Report as reporting.services.statistics
    participant Ordering as ordering.facade → service → repository
    participant Catalog as Catalog facade → service → repository
    participant Identity as identity.facade → service → repository
    participant DB as PostgreSQL

    Note over Employee: Mở Thống kê từ sidebar dùng chung của portal nhân viên
    Employee->>Session: GET /portal/reporting/statistics?year=...&group_by=...&limit=...&period_type=...&month_count=...&start_month=...
    Session->>Route: Phiên của portal quản trị
    Route->>Route: Kiểm tra vai trò Nhân viên và bộ lọc (ràng buộc start_month <= 13 - month_count; khóa year hiện tại khi period_type=year)
    alt Phiên hoặc vai trò không hợp lệ
        Route-->>Employee: Xử lý từ chối qua handler dùng chung
    else Bộ lọc không hợp lệ và request HTMX từ #statistics-filter-form
        Route-->>Employee: HTTP 400, mảnh reporting/portal/_date_error.html ở #statistics-errors (HX-Retarget), giữ nguyên kết quả hiện tại
    else Bộ lọc hợp lệ hoặc đổi trang qua HTMX (#main-content) hay trang đầy đủ
        Route->>Report: get_statistics_data(year, period_type, group_by, limit, month_count, start_month)
        loop 3 năm gần nhất
            Report->>Ordering: get_sales_stats(starts_at, ends_before)
            Ordering->>DB: Đọc doanh thu và giá vốn đơn DELIVERED
            DB-->>Ordering: SalesStats
            Ordering-->>Report: Tổng thu, tổng chi (giá vốn) và lợi nhuận ròng
        end
        alt group_by = product
            loop Từng mốc kỳ (4 quý / month_count tháng / năm hiện tại) theo Asia/Ho_Chi_Minh
                Report->>Ordering: get_variant_revenues(starts_at, ends_before)
                Ordering->>DB: Cộng order_detail_net_amount theo biến thể của đơn DELIVERED
                DB-->>Ordering: Doanh thu ròng theo variant_key, sau cả hai cấp giảm
                Ordering-->>Report: Doanh thu biến thể trong mốc kỳ
            end
            opt Có biến thể phát sinh doanh thu trong kỳ
                Report->>Catalog: get_variants(variant_keys)
                Catalog->>DB: Đọc mã và tên sản phẩm
                DB-->>Catalog: VariantSummary
                Catalog-->>Report: Map biến thể → sản phẩm
            end
        else group_by = staff hoặc customer
            loop Từng mốc kỳ theo Asia/Ho_Chi_Minh
                Report->>Ordering: get_staff_revenues / get_customer_revenues(starts_at, ends_before)
                Ordering->>DB: Cộng doanh thu đơn DELIVERED theo nhân viên thao tác gần nhất hoặc khách hàng
                DB-->>Ordering: Doanh thu theo account_key
                Ordering-->>Report: Map tài khoản → doanh thu
            end
            opt Có tài khoản phát sinh doanh thu trong kỳ
                Report->>Identity: account_display_names(account_keys)
                Identity->>DB: Đọc tên hiển thị / email tài khoản
                DB-->>Identity: Tên hiển thị
                Identity-->>Report: Map account_key → tên hiển thị
            end
        end
        Report->>Report: Cộng dồn doanh thu từng mốc kỳ theo nhóm Xem theo (product/staff/customer)
        Report->>Report: Lấy Top 5 mỗi quý/tháng (hoặc tỷ trọng năm cho biểu đồ tròn)
        Report->>Report: Theo năm, tính tổng và tỷ trọng trên toàn bộ dữ liệu, giữ đủ dữ liệu biểu đồ
        Report->>Report: Giới hạn dòng theo limit, tính tổng Top N nếu bảng năm bị rút gọn. Tháng và quý cộng các dòng hiển thị.
        Report-->>Route: PeriodStatistics + QuarterlyStatistics
        Route->>Charts: statistics_context(period_stats, current_year)
        Charts-->>Route: Dữ liệu biểu đồ và bảng
        alt Request HTMX đổi bộ lọc qua #statistics-results
            Route-->>Employee: HTTP 200, mảnh reporting/portal/statistics/_statistics.html #statistics-results và link #statistics-export OOB kèm query bộ lọc + tên file mới, no-store
        else Tham số hợp lệ hoặc dùng mặc định
            Route-->>Employee: HTTP 200, mảnh trang reporting/portal/statistics/_statistics_page.html (#main-content + OOB sidebar) hoặc HTML đầy đủ reporting/portal/statistics/statistics.html kèm nút Xuất Excel, no-store
        else Tham số không hợp lệ trên trang đầy đủ hoặc đổi trang HTMX
            Route-->>Employee: HTTP 400, HTML trang kèm thông báo lỗi, no-store
        end
    end
```

Nút **Xuất Excel** mang đầy đủ tham số bộ lọc đang hiển thị (`year`, `group_by`, `limit`, `period_type`, và `month_count`/`start_month` khi theo tháng) và gọi endpoint [R03](uc-37-export-statistics.md). Phản hồi đổi bộ lọc thay `href`, `download` và `data-filename` của nút qua OOB theo tên file tương ứng với bộ lọc. Khi điều hướng qua `#main-content`, nút đi cùng mảnh trang.
