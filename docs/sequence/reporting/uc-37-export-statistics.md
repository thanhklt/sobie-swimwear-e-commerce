# R03 · UC-37 — GET /api/v1/reporting/staff/statistics/export

Route chỉ dành cho Nhân viên có phiên portal quản trị (`portal_session`). Tham số `year` là năm đang hiển thị, mặc định theo `Asia/Ho_Chi_Minh` nếu không gửi. Route dùng lại luồng đọc dữ liệu của [R02](uc-37-get-statistics.md).

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Browser as Trình duyệt
    participant Session as SessionMiddleware
    participant Route as Reporting router
    participant Report as Reporting service
    participant XLSX as Excel exporter

    Employee->>Browser: Bấm Xuất Excel
    alt Có showSaveFilePicker
        Browser-->>Employee: Mở hộp thoại lưu file, gợi ý thong-ke-YYYY.xlsx
        opt Nhân viên chọn nơi lưu
            Employee->>Browser: Xác nhận tên và vị trí file
        end
    end
    opt Nhân viên chọn nơi lưu hoặc trình duyệt dùng link tải xuống
        Browser->>Session: GET /api/v1/reporting/staff/statistics/export?year=YYYY
        Session->>Route: Phiên của portal quản trị
        Route->>Route: Kiểm tra vai trò Nhân viên và tham số year
        alt Phiên hoặc vai trò không hợp lệ
            Route-->>Browser: Xử lý từ chối qua handler dùng chung
        else Năm không hợp lệ
            Route-->>Browser: HTTP 400, text một dòng, no-store
        else Năm hợp lệ hoặc dùng mặc định
            Route->>Report: get_quarterly_statistics(year, reference_year=current_year)
            Note over Report: Truy vấn qua service và repository như R02
            Report-->>Route: QuarterlyStatistics
            Route->>XLSX: build_statistics_xlsx(stats, exported_at UTC)
            XLSX->>XLSX: Ghi hai bảng vào một sheet và đổi giờ xuất sang Asia/Ho_Chi_Minh
            alt Dựng file thành công
                XLSX-->>Route: Bytes của workbook
                Route-->>Browser: HTTP 200, XLSX attachment thong-ke-YYYY.xlsx, no-store
            else Lỗi dựng file
                XLSX-->>Route: Lỗi
                Route-->>Browser: HTTP 500, text một dòng, no-store
            end
        end
        alt Có showSaveFilePicker và tải được file
            Browser-->>Employee: Ghi file vào vị trí đã chọn
        else Có showSaveFilePicker và xuất lỗi
            Browser-->>Employee: Không xuất được file Excel. Vui lòng thử lại.
        else Tải qua link
            Browser-->>Employee: Xử lý tải xuống theo cài đặt trình duyệt
        end
    end
```
