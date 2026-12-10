# R02 · UC-37 — GET /api/v1/reporting/staff/statistics

Route dùng phiên của portal quản trị (`portal_session`) và chỉ cho Nhân viên truy cập. Tham số `year` nhận số năm dương lịch (`1900–9999`), mặc định là năm hiện tại theo `Asia/Ho_Chi_Minh`. Trang tổng hợp thu–chi 3 năm gần nhất, Top 10 sản phẩm theo doanh thu cả năm và Top 5 sản phẩm theo doanh thu trong từng quý. Doanh thu được ghi nhận theo thời điểm đơn chuyển sang `DELIVERED` trong `Asia/Ho_Chi_Minh`.

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Session as SessionMiddleware
    participant Route as Reporting router
    participant Report as Reporting service
    participant Ordering as Ordering service → repository
    participant Catalog as Catalog facade → service → repository
    participant DB as PostgreSQL

    Note over Employee: Mở Thống kê từ sidebar dùng chung của portal nhân viên
    Employee->>Session: GET /api/v1/reporting/staff/statistics?year=...
    Session->>Route: Phiên của portal quản trị
    Route->>Route: Kiểm tra vai trò Nhân viên và tham số year
    alt Phiên hoặc vai trò không hợp lệ
        Route-->>Employee: Xử lý từ chối qua handler dùng chung
    else Tham số year sai và request HTMX đổi năm
        Route-->>Employee: HTTP 400, mảnh thông báo ở #statistics-errors (HX-Retarget), giữ nguyên 4 khối hiện tại
    else Năm hợp lệ hoặc đổi trang qua HTMX (#main-content) hay trang đầy đủ
        Route->>Report: get_quarterly_statistics(year)
        loop 3 năm gần nhất
            Report->>Ordering: get_sales_stats(starts_at, ends_before)
            Ordering->>DB: Đọc doanh thu và giá vốn đơn DELIVERED
            DB-->>Ordering: SalesStats
            Ordering-->>Report: Tổng thu, tổng chi (giá vốn) và lợi nhuận ròng
        end
        loop Từng quý Q1 → Q4 của năm được chọn theo Asia/Ho_Chi_Minh
            Report->>Ordering: get_variant_revenues(starts_at, ends_before)
            Ordering->>DB: Cộng order_detail_net_amount theo biến thể của đơn DELIVERED
            DB-->>Ordering: Doanh thu ròng theo variant_key, sau cả hai cấp giảm
            Ordering-->>Report: Doanh thu biến thể quý
        end
        opt Có biến thể phát sinh doanh thu trong năm
            Report->>Catalog: get_variants(variant_keys)
            Catalog->>DB: Đọc tên và mã sản phẩm
            DB-->>Catalog: Thông tin biến thể
            Catalog-->>Report: Map biến thể → sản phẩm
            Report->>Report: Cộng dồn doanh thu Q1–Q4 theo sản phẩm
            Report->>Report: Lấy Top 5 theo doanh thu từng quý
            Report->>Report: Lấy Top 10 theo tổng doanh thu năm giảm dần
            Report->>Catalog: get_product_thumbnails(top10_codes)
            Catalog->>DB: Đọc ảnh thứ tự 1 theo mã sản phẩm
            DB-->>Catalog: URL ảnh đại diện
            Catalog-->>Report: Ảnh đại diện theo mã sản phẩm
        end
        Report-->>Route: QuarterlyStatistics(year, annual_summaries, top_products, quarter_top_products, quarter_totals)
        alt Request HTMX đổi năm qua #statistics-results
            Route-->>Employee: HTTP 200, mảnh #statistics-results và link #statistics-export OOB theo năm mới, no-store
        else Tham số year hợp lệ hoặc dùng mặc định
            Route-->>Employee: HTTP 200, mảnh trang (#main-content + OOB sidebar) hoặc HTML đầy đủ kèm nút Xuất Excel, no-store
        else Tham số year không hợp lệ trên trang đầy đủ hoặc đổi trang HTMX
            Route-->>Employee: HTTP 400, HTML trang kèm thông báo lỗi, no-store
        end
    end
```

Nút **Xuất Excel** dùng năm đang hiển thị và gọi endpoint [R03](uc-37-export-statistics.md). Phản hồi đổi năm thay `href`, `download` và `data-filename` của nút qua OOB. Khi điều hướng qua `#main-content`, nút đi cùng mảnh trang.
