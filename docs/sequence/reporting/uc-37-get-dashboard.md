# R01 · UC-37 — GET /portal/reporting/dashboard

Route dùng phiên của portal quản trị và chỉ cho Nhân viên truy cập. Ngày nhận dạng `dd/mm/yyyy` hoặc `YYYY-MM-DD`. Khi lọc khoảng ngày, gửi `from_date` và `to_date` với `from_date` nhỏ hơn `to_date`. Nút **Hôm nay** và **Hôm qua** gửi riêng `report_date` để xem một ngày. Khi bỏ các tham số ngày, dashboard lấy tháng hiện tại. Kỳ bao gồm cả ngày cuối theo `Asia/Ho_Chi_Minh`.

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Session as SessionMiddleware
    participant Route as reporting.routers.portal_dashboard
    participant Report as reporting.services.dashboard
    participant Ordering as ordering.facade → service → repository
    participant Inventory as inventory.facade → repository
    participant Catalog as catalog.facade → repository
    participant DB as PostgreSQL
    participant Static as Ảnh sản phẩm cục bộ

    Employee->>Session: GET /portal/reporting/dashboard (from_date và to_date hoặc report_date)
    Session->>Route: Phiên của portal quản trị
    Route->>Route: Kiểm tra vai trò Nhân viên và khoảng ngày
    alt Phiên hoặc vai trò không hợp lệ
        Route-->>Employee: Xử lý từ chối qua handler dùng chung
    else Khoảng ngày sai và request HTMX lọc kỳ
        Route-->>Employee: HTTP 400, mảnh reporting/portal/_date_error.html ở #dashboard-errors (HX-Retarget), giữ kết quả kỳ trước
    else Kỳ hợp lệ hoặc đổi trang qua HTMX (#main-content) hay trang đầy đủ
        Route->>Report: get_dashboard(kỳ báo cáo)
        Report->>Ordering: get_sales_stats(kỳ) lấy số liệu bán theo ngày giao và số đơn theo ngày tạo
        Ordering->>DB: Đọc dữ liệu đơn
        DB-->>Ordering: Kết quả tổng hợp
        Ordering-->>Report: Doanh thu, giá vốn, số lượng và trạng thái
        Report->>Inventory: get_purchase_totals(kỳ) tính tiền nhập theo ngày lập
        Inventory->>DB: Đọc phiếu đã xác nhận trong kỳ
        Inventory-->>Report: Tiền nhập theo nhà cung cấp
        Report->>Catalog: get_variants(ids) tra tên và mã sản phẩm của các biến thể đã bán
        Catalog->>DB: Đọc sản phẩm và biến thể
        DB-->>Catalog: Thông tin biến thể
        Catalog-->>Report: Thông tin hiển thị
        Report->>Catalog: get_product_thumbnails(mã sản phẩm Top 10)
        Catalog->>DB: Đọc ảnh thứ tự 1 theo mã sản phẩm
        DB-->>Catalog: URL ảnh đại diện
        Catalog-->>Report: Ảnh đại diện theo mã sản phẩm
        Report-->>Route: Doanh thu, lợi nhuận gộp, đơn theo trạng thái, Top 10 theo số lượng và tiền nhập
        alt Khoảng ngày hợp lệ hoặc dùng mặc định
            Route-->>Employee: HTTP 200, mảnh HTMX reporting/portal/dashboard/_dashboard.html (#dashboard-results + OOB #period-filter), mảnh trang reporting/portal/dashboard/_dashboard_page.html (#main-content + OOB sidebar), hoặc HTML đầy đủ reporting/portal/dashboard/dashboard.html, no-store
            Note over Route,Employee: Hai tab Tổng quan và Sản phẩm bán chạy. Tổng quan có ba thẻ và ba khung, bảng bán chạy hiển thị ba dòng đầu.
        else Khoảng ngày sai trên trang đầy đủ hoặc đổi trang HTMX
            Route-->>Employee: HTTP 400, trang kèm lỗi và kết quả kỳ trước nếu có, no-store
        end
    end
    opt HTML có ảnh sản phẩm cục bộ
        Employee->>Static: GET /static/images/products/{tên tệp}
        Static-->>Employee: Nội dung ảnh hoặc HTTP 404
    end
```
