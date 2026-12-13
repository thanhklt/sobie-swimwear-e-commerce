# R03 · UC-37 — GET /portal/reporting/statistics/export

Route chỉ dành cho Nhân viên có phiên portal quản trị (`portal_session`). Route nhận đầy đủ tham số bộ lọc giống [R02](uc-37-get-statistics.md): `year` (mặc định năm hiện tại theo `Asia/Ho_Chi_Minh`, khóa năm hiện tại khi `period_type=year`), `group_by` (`product` / `staff` / `customer`), `limit` (`10` / `20` / `all`), `period_type` (`quarter` / `month` / `year`), cùng `month_count` và `start_month` khi chọn `month`.

```mermaid
sequenceDiagram
    actor Employee as Nhân viên
    participant Browser as Trình duyệt
    participant Session as SessionMiddleware
    participant Route as reporting.routers.portal_statistics
    participant Report as reporting.services.statistics
    participant XLSX as reporting.presenters.excel

    Employee->>Browser: Bấm Xuất Excel
    alt Có showSaveFilePicker
        Browser-->>Employee: Mở hộp thoại lưu file, gợi ý tên file theo bộ lọc đang xem
        opt Nhân viên chọn nơi lưu
            Employee->>Browser: Xác nhận tên và vị trí file
        end
    end
    opt Nhân viên chọn nơi lưu hoặc trình duyệt dùng link tải xuống
        Browser->>Session: GET /portal/reporting/statistics/export?year=...&group_by=...&limit=...&period_type=...
        Session->>Route: Phiên của portal quản trị
        Route->>Route: Kiểm tra vai trò Nhân viên và toàn bộ bộ lọc (StatisticsFilters.parse)
        alt Phiên hoặc vai trò không hợp lệ
            Route-->>Browser: Xử lý từ chối qua handler dùng chung
        else Bộ lọc không hợp lệ
            Route-->>Browser: HTTP 400, text một dòng, no-store
        else Bộ lọc hợp lệ hoặc dùng mặc định
            Route->>Report: get_statistics_data(year, period_type, group_by, limit, month_count, start_month)
            Note over Report: Truy vấn qua service và repository như R02. Khi xem theo năm, tính tổng năm và tỷ trọng trên toàn bộ dữ liệu trước khi giới hạn số dòng. Chỉ thêm dòng Tổng Top N khi còn đối tượng ngoài bảng.
            Report-->>Route: PeriodStatistics
            Route->>XLSX: build_statistics_xlsx(period_stats, exported_at UTC)
            XLSX->>XLSX: Ghi bảng thu–chi 3 năm và bảng kỳ tương ứng (viền bảng, định dạng #,##0 "đ", giữ cột Mã, Tỷ trọng text nếu theo năm)
            alt Dựng file thành công
                XLSX-->>Route: Bytes của workbook
                Route-->>Browser: HTTP 200, XLSX attachment theo tên bộ lọc, no-store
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
