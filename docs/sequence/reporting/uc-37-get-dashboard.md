# R01 · UC-37 — GET /api/v1/reporting/staff/dashboard

Route dùng phiên của portal quản trị và chỉ cho Nhân viên truy cập. Ngày nhận dạng `dd/mm/yyyy` hoặc `YYYY-MM-DD`. Khi lọc khoảng ngày, gửi `from_date` và `to_date` với `from_date` nhỏ hơn `to_date`. Nút **Hôm nay** và **Hôm qua** gửi riêng `report_date` để xem một ngày. Khi bỏ các tham số ngày, dashboard lấy tháng hiện tại. Kỳ bao gồm cả ngày cuối theo `Asia/Ho_Chi_Minh`.

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Session as SessionMiddleware
    participant Route as Reporting router
    participant Report as Reporting service
    participant Ordering as Ordering service → repository
    participant Inventory as inventory.facade → repository
    participant Catalog as catalog.facade → repository
    participant DB as PostgreSQL
    participant Static as Ảnh sản phẩm cục bộ

    Employee->>Session: GET /api/v1/reporting/staff/dashboard (from_date và to_date hoặc report_date)
    Session->>Route: Phiên của portal quản trị
    Route->>Route: Kiểm tra vai trò Nhân viên và khoảng ngày
    alt Phiên hoặc vai trò không hợp lệ
        Route-->>Employee: Xử lý từ chối qua handler dùng chung
    else Khoảng ngày sai và request HTMX lọc kỳ
        Route-->>Employee: HTTP 400, mảnh thông báo ở #dashboard-errors (HX-Retarget), giữ kết quả kỳ trước
    else Kỳ hợp lệ hoặc đổi trang qua HTMX (#main-content) hay trang đầy đủ
        Route->>Report: get_dashboard(kỳ báo cáo)
        Report->>Ordering: get_sales_stats(kỳ) lấy số liệu bán theo ngày giao và số đơn theo ngày tạo
        Ordering->>DB: Đọc dữ liệu đơn
        DB-->>Ordering: Kết quả tổng hợp
        Ordering-->>Report: Doanh thu, giá vốn, số lượng và trạng thái
        Report->>Catalog: get_low_stock(db, threshold=5)
        Catalog->>DB: Đọc các dòng catalog.variant có variant_quantity <= 5
        Catalog-->>Report: Số lượng theo biến thể tồn thấp
        Report->>Inventory: get_purchase_totals(kỳ) tính tiền nhập theo ngày lập
        Inventory->>DB: Đọc phiếu đã xác nhận trong kỳ
        Inventory-->>Report: Tiền nhập theo nhà cung cấp
        Report->>Catalog: get_variants(ids) tra tên, mã sản phẩm và SKU cho mọi trạng thái
        Catalog->>DB: Đọc sản phẩm và biến thể
        DB-->>Catalog: Thông tin biến thể
        Catalog-->>Report: Thông tin hiển thị
        Report->>Catalog: get_product_thumbnails(mã sản phẩm Top 10 và tồn thấp)
        Catalog->>DB: Đọc ảnh thứ tự 1 theo mã sản phẩm
        DB-->>Catalog: URL ảnh đại diện
        Catalog-->>Report: Ảnh đại diện theo mã sản phẩm
        Report-->>Route: Sáu chỉ số, gồm Top 10 theo số lượng; Tổng quan hiển thị ba dòng đầu
        alt Khoảng ngày hợp lệ hoặc dùng mặc định
            Route-->>Employee: HTTP 200, mảnh HTMX (#dashboard-results + OOB #period-filter), mảnh trang (#main-content + OOB sidebar), hoặc HTML đầy đủ, no-store
            Note over Route,Employee: Thanh tab #dashboard-nav chỉ giữ 2 tab Tổng quan (#tong-quan) và Sản phẩm bán chạy (#ban-chay); khung Tổng quan vẫn giữ 4 thẻ chỉ số và 4 panel tóm tắt (bỏ liên kết chuyển sang #ton-kho).
        else Khoảng ngày sai trên trang đầy đủ hoặc đổi trang HTMX
            Route-->>Employee: HTTP 400, trang kèm lỗi và kết quả kỳ trước nếu có, no-store
        end
    end
    opt HTML có ảnh sản phẩm cục bộ
        Employee->>Static: GET /static/images/products/{tên tệp}
        Static-->>Employee: Nội dung ảnh hoặc HTTP 404
    end
```
