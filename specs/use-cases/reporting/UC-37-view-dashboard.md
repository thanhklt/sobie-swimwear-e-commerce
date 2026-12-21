# UC-37: Xem dashboard

## Metadata
- **ID:** UC-37
- **Module:** reporting
- **Liên quan tới BR:** BR-007
- **Status:** draft

## Actor
Nhân viên

## Trigger
Nhân viên mở trang dashboard trong khu vực quản trị.

## Preconditions
- Nhân viên đã đăng nhập (UC-02).

## Main Flow
1. Nhân viên mở dashboard; kỳ báo cáo mặc định là tháng hiện tại.
2. Nhân viên có thể nhập khoảng thời gian (từ ngày – đến ngày) hoặc chọn nhanh **Hôm nay**, **Hôm qua**, **7 ngày trước** [GD], **Tháng trước** hay **Quý trước** theo lịch Việt Nam.
3. Hệ thống tính và hiển thị các chỉ số trong kỳ:
   1. **Doanh thu:** tổng tiền hàng sau giảm của các đơn có ngày chuyển sang "Giao thành công" nằm trong kỳ, không gồm phí vận chuyển.
   2. **Lợi nhuận gộp:** doanh thu − giá vốn hàng bán (tổng số lượng bán × giá vốn) của cùng các đơn đó.
   3. **Số đơn theo trạng thái:** số đơn tạo trong kỳ theo từng trạng thái (Chưa xử lý, Đã xác nhận, Chờ lấy hàng, Đang giao, Giao thành công, Giao không thành công, Đã hủy).
   4. **Sản phẩm bán chạy:** tối đa 3 sản phẩm ở Tổng quan và tối đa 10 sản phẩm ở tab chi tiết, cùng xếp theo số lượng bán giảm dần của cùng nhóm đơn dùng để tính doanh thu. Tính cả đơn đã bán của sản phẩm hiện ngừng bán. Mỗi dòng hiển thị ảnh đại diện Catalog (`gallery_order_no = 1`) hoặc ảnh mặc định khi thiếu ảnh hay ảnh lỗi tải.
   5. **Tiền nhập hàng theo nhà cung cấp:** tổng tiền các phiếu nhập có ngày tạo (`goods_receipt_created_date`) thuộc kỳ báo cáo theo múi giờ `Asia/Ho_Chi_Minh` và ở trạng thái "Đã xác nhận" tại thời điểm xem, nhóm theo nhà cung cấp. Xác nhận muộn có thể làm tăng số liệu kỳ cũ.
4. Ngày giao thành công dùng để xác định kỳ báo cáo và thời gian hiển thị đều theo múi giờ `Asia/Ho_Chi_Minh`.
5. Dashboard có hai tab **Tổng quan** và **Sản phẩm bán chạy**. Tổng quan hiển thị ba thẻ **Doanh thu**, **Lợi nhuận gộp**, **Đơn tạo trong kỳ** và ba khung **Đơn theo trạng thái**, **Sản phẩm bán chạy**, **Tiền nhập theo nhà cung cấp**. Tab **Sản phẩm bán chạy** hiển thị bảng chi tiết theo kỳ đang chọn.
6. Để tra cứu số lượng còn lại theo biến thể, Nhân viên mở màn **Tồn kho** ([UC-39](../inventory/UC-39-view-stock.md)) và chọn **Tồn kho thấp–cao**. Có thể bật **Chỉ xem tồn kho thấp** để lọc danh sách.

## Alternative Flows
- **3a. Kỳ không có dữ liệu:** Nếu kỳ được chọn không có đơn nào được tạo, không có đơn nào giao thành công và không có phiếu nhập đủ điều kiện, doanh thu, lợi nhuận gộp và số đơn theo từng trạng thái đều bằng 0. Danh sách sản phẩm bán chạy và tiền nhập theo nhà cung cấp để trống.

## Exceptions
- **E1. Khoảng thời gian không hợp lệ:** thiếu một mốc, sai định dạng hoặc ngày bắt đầu lớn hơn hay bằng ngày kết thúc → endpoint trả HTTP 400, hệ thống báo lỗi và giữ kết quả kỳ trước nếu đã có.
- **E2. Vai trò không được phép:** Khách hàng hoặc Admin truy cập dashboard → hệ thống từ chối.

## Postconditions
- Không thay đổi dữ liệu; chỉ hiển thị chỉ số.

## Acceptance Criteria

### AC-1: Doanh thu và lợi nhuận gộp
Given: trong kỳ có 1 đơn "Giao thành công" gồm 2 cái "Áo bơi A – Đỏ – M", tiền hàng sau giảm 400.000đ, giá vốn 120.000đ/cái; và 1 đơn "Đã hủy" 300.000đ
When: Nhân viên xem dashboard của kỳ đó
Then: doanh thu = 400.000đ
And: lợi nhuận gộp = 400.000 − 2 × 120.000 = 160.000đ

### AC-2: Số đơn theo trạng thái
Given: trong kỳ có 3 đơn "Chưa xử lý", 2 đơn "Giao thành công", 1 đơn "Đã hủy"
When: Nhân viên xem dashboard
Then: số đơn hiển thị đúng 3, 2, 1 cho từng trạng thái, các trạng thái khác là 0

### AC-3: Sản phẩm bán chạy

**Có 3 sản phẩm bán chạy**

Given: các đơn "Giao thành công" trong kỳ bán 6 đơn vị A, 8 đơn vị B và 2 đơn vị C. Sản phẩm B hiện ở trạng thái "Ngừng bán".
When: Nhân viên xem dashboard của kỳ đó
Then: danh sách hiển thị lần lượt B (8), A (6), C (2)

**Có hơn 10 sản phẩm bán chạy**

Given: các đơn "Giao thành công" trong kỳ bán 11 sản phẩm khác nhau từ A đến K, với số lượng lần lượt từ 1 đến 11 đơn vị
When: Nhân viên xem dashboard của kỳ đó
Then: Tổng quan hiển thị K (11), J (10), I (9). Tab chi tiết hiển thị 10 sản phẩm từ K (11) đến B (2), giữ nguyên kỳ báo cáo.

**Ảnh nhận diện sản phẩm**

Given: sản phẩm A trong Top 10 có ảnh thứ tự 1 và 2, sản phẩm B chưa có ảnh đại diện
When: Nhân viên xem danh sách sản phẩm bán chạy
Then: dòng A hiển thị ảnh thứ tự 1, dòng B hiển thị ảnh mặc định. Tên, mã, số lượng và thứ hạng vẫn hiển thị đủ.

### AC-4: Bố cục và phạm vi dashboard
Given: Nhân viên đã đăng nhập và có biến thể tồn thấp
When: Nhân viên mở Tổng quan bán hàng
Then: thanh điều hướng có đúng hai tab **Tổng quan** và **Sản phẩm bán chạy**
And: Tổng quan hiển thị đúng ba thẻ **Doanh thu**, **Lợi nhuận gộp**, **Đơn tạo trong kỳ** và ba khung **Đơn theo trạng thái**, **Sản phẩm bán chạy**, **Tiền nhập theo nhà cung cấp**

### AC-5: Tiền nhập hàng theo nhà cung cấp
Given: nhà cung cấp X có 3 phiếu được tạo trong kỳ; tại thời điểm xem có 2 phiếu "Đã xác nhận" tổng 5.000.000đ và 1 phiếu "Nháp" 1.000.000đ
When: Nhân viên xem dashboard
Then: tiền nhập của X = 5.000.000đ

### AC-6: Kỳ không có dữ liệu
Given: Kỳ được chọn không có đơn nào được tạo, không có đơn nào giao thành công và không có phiếu nhập đủ điều kiện.
When: Nhân viên xem dashboard của kỳ đó.
Then: Doanh thu, lợi nhuận gộp và số đơn theo từng trạng thái đều bằng 0. Danh sách sản phẩm bán chạy và tiền nhập theo nhà cung cấp để trống.

### AC-7: Khoảng thời gian không hợp lệ
Given: Nhân viên đang xem kết quả dashboard của một kỳ hợp lệ.
When: Nhân viên nhập khoảng ngày với ngày bắt đầu sau hoặc bằng ngày kết thúc.
Then: Hệ thống báo lỗi ngày bắt đầu phải nhỏ hơn ngày kết thúc.
And: Dashboard vẫn hiển thị kết quả của kỳ hợp lệ trước đó.

### AC-8: Vai trò không được phép
Given: người dùng đăng nhập với vai trò Khách hàng hoặc Admin
When: người dùng truy cập dashboard
Then: hệ thống từ chối truy cập

### AC-9: Ghi nhận theo ngày giao thành công
Given: đơn duy nhất đặt ngày 30/11 và chuyển sang "Giao thành công" ngày 01/12. Đơn có 2 đơn vị sản phẩm A, tiền hàng sau giảm là 400.000đ và giá vốn đã lưu là 120.000đ/đơn vị.
When: Nhân viên xem lần lượt báo cáo tháng 11 và tháng 12.
Then: tháng 11 có doanh thu và lợi nhuận gộp bằng 0, danh sách sản phẩm bán chạy trống.
And: tháng 12 có doanh thu 400.000đ, lợi nhuận gộp 160.000đ và danh sách sản phẩm bán chạy hiển thị A (2).

### AC-10: Xác nhận muộn làm tăng tiền nhập của kỳ tạo phiếu
Given: nhà cung cấp X chỉ có phiếu P tổng 1.000.000đ, tạo ngày 30/11/2026 theo múi giờ `Asia/Ho_Chi_Minh`; P còn "Nháp" nên tiền nhập tháng 11 của X đang là 0đ
When: Nhân viên xác nhận P ngày 01/12/2026 rồi xem lại dashboard tháng 11 và tháng 12
Then: tiền nhập tháng 11 của X = 1.000.000đ
And: tiền nhập tháng 12 của X = 0đ

### AC-11: Chọn nhanh kỳ báo cáo

**Given** Hôm nay là 01/01/2027 theo giờ Việt Nam.

**When** Nhân viên bấm từng lựa chọn nhanh.

**Then** Dashboard áp dụng ngay kỳ tương ứng và hiển thị đúng ngày bắt đầu, ngày kết thúc.

| Lựa chọn | Từ ngày | Đến ngày |
|---|---|---|
| Hôm nay | 01/01/2027 | 01/01/2027 |
| Hôm qua | 31/12/2026 | 31/12/2026 |
| 7 ngày trước [GD] | 25/12/2026 | 31/12/2026 |
| Tháng trước | 01/12/2026 | 31/12/2026 |
| Quý trước | 01/10/2026 | 31/12/2026 |

### AC-12: Thống kê doanh thu ròng theo sản phẩm

Given: trong năm đã chọn, sản phẩm A có doanh thu trước giảm cao hơn B nhưng doanh thu ròng thấp hơn B.
When: Nhân viên xem Thống kê.
Then: B xếp trên A. Bảng và biểu đồ quý cộng doanh thu ròng đã lưu của các đơn giao thành công, sau cả giảm giá sản phẩm và phần giảm cấp đơn đã phân bổ.

### AC-13: So sánh lợi nhuận âm, dương và bằng 0

Given: dữ liệu ba năm có một năm lỗ, một năm hòa vốn và một năm có lãi.
When: Nhân viên xem Thống kê.
Then: cột lợi nhuận tương ứng nằm dưới, tại và trên mốc 0. Bảng và tooltip cùng hiển thị số tiền thực tế.

### AC-14: Kiểm tra giới hạn năm thống kê

Given: Nhân viên đang xem một năm hợp lệ.
When: Nhân viên chọn năm 9999.
Then: báo cáo hiển thị kết quả hoặc trạng thái trống.
And: khi nhập năm ngoài phạm vi 1900–9999 hoặc sai định dạng, bộ lọc trả HTTP 400 và giữ báo cáo hợp lệ đang hiển thị.

### AC-15: Top 5 sản phẩm theo từng quý

Given: trong năm đã chọn, Q1 có 6 sản phẩm phát sinh doanh thu, Q2 có 2 sản phẩm, Q3 không có đơn giao thành công, và sản phẩm đứng đầu Q2 không thuộc Top 5 của Q1.
When: Nhân viên xem Thống kê.
Then: Q1 hiển thị 5 cột theo doanh thu Q1 giảm dần (sản phẩm thứ 6 không hiện); Q2 hiển thị 2 cột theo xếp hạng riêng của Q2; Q3 không có cột.

### AC-16: Xuất Excel bảng Thống kê

Given: năm 2026 có đơn giao thành công.
When: Nhân viên chọn bộ lọc trên trang Thống kê (`year`, `group_by`, `limit`, `period_type`, và `month_count`/`start_month` nếu theo tháng) rồi bấm **Xuất Excel**.
Then: trên trình duyệt hỗ trợ, hộp thoại lưu file mở với tên gợi ý phản ánh bộ lọc đang xem (ví dụ `thong-ke-2026-san-pham-theo-quy-top10.xlsx` hoặc `thong-ke-2026-nhan-vien-T4-T12-top20.xlsx`). Trình duyệt khác tải file theo cài đặt tải xuống.
And: file gồm một sheet có viền bảng rõ ràng gồm bảng thu–chi 3 năm và bảng doanh thu đúng theo bộ lọc đang xem (`Hạng`, cột mã `Mã SP`/`Mã NV`/`Mã KH`, cột tên đối tượng, các cột quý/tháng + `Tổng cộng` hoặc `Doanh thu YYYY` + `Tỷ trọng` dạng text khi chọn `Theo năm`, và dòng tổng cuối bảng). Các ô tiền là số nguyên VND dùng định dạng `#,##0 "đ"`, không có cột `Đơn vị` riêng.
And: Khách hàng và Admin bị từ chối như AC-8.

And: Excel theo năm giữ nguyên tỷ trọng và các dòng tổng như AC-18. Tiền là số nguyên, tỷ trọng là văn bản.

### AC-17: Tooltip số tiền chính xác

Given: biểu đồ so sánh theo năm và biểu đồ Top 5 sản phẩm theo quý có cột.
When: Nhân viên rê chuột, focus bằng bàn phím hoặc chạm vào một cột.
Then: tooltip hiện ngay chỉ số hoặc tên sản phẩm và số tiền đầy đủ dạng `1.900.000 ₫`, kể cả lợi nhuận âm.
And: chạm lại vào cột hoặc nhấn Escape để ẩn tooltip.

### AC-18: Tổng năm độc lập với số dòng hiển thị

Given: Nhân viên xem Theo năm theo sản phẩm, nhân viên phụ trách hoặc khách hàng.
When: Chuyển giữa Top 10, Top 20 và Tất cả.
Then: Tổng năm và biểu đồ Top 5 cùng phần còn lại luôn bao gồm toàn bộ dữ liệu. Tỷ trọng mỗi dòng bằng doanh thu dòng chia tổng năm, làm tròn một chữ số thập phân.
And: Nếu còn đối tượng ngoài bảng, thêm Tổng Top N trước tổng năm. Tính tỷ trọng Top N từ tổng tiền của các dòng hiển thị chia tổng năm.
And: Không có dữ liệu thì hiển thị trạng thái trống. Khi có dòng nhưng tổng năm bằng 0, hiện “—” cho tỷ trọng và không vẽ biểu đồ tròn.

## Dependencies
- **Upstream UC:** UC-19, UC-23, UC-26, UC-31, UC-32, UC-34, UC-35, UC-36; UC-20 (giai đoạn 2)
- **Downstream UC:** không có
- **External Systems:** không có

## Notes
- Lợi nhuận gộp = Doanh thu − Giá vốn hàng bán (SL bán × giá vốn); giá vốn theo bình quân gia quyền, tính riêng từng biến thể (BR-GIAIDOAN1, Constraints của BR-007).
- Cách lấy giá vốn tại thời điểm bán: Giá vốn dùng để tính lợi nhuận gộp là giá vốn bình quân gia quyền của từng biến thể, được ghi vào `order_detail_cost_price` khi khách đặt đơn. Giá vốn hàng bán trong kỳ bằng tổng `(số lượng × order_detail_cost_price)` của các dòng hàng thuộc các đơn giao thành công được tính trong kỳ.
- Tiền tính bằng số nguyên VND; thời gian lưu UTC, hiển thị `Asia/Ho_Chi_Minh` (AGENTS.md).
- Theo constraint cache (BR-GIAIDOAN1, Constraints chung — Cache): dashboard không cache — truy vấn trực tiếp Database và trả `Cache-Control: no-store` như mọi trang của portal quản trị (đã chốt 21/11/2026).
- [R01 · Sơ đồ sequence của `GET /portal/reporting/dashboard`](../../../docs/sequence/reporting/portal_dashboard/get-dashboard.md). Gửi `from_date` và `to_date` khi lọc theo khoảng hoặc `report_date` khi chọn báo cáo một ngày. Mở dashboard không kèm các tham số này để xem tháng hiện tại.
- [R03 · Sơ đồ sequence xuất Excel Thống kê](../../../docs/sequence/reporting/portal_statistics/get-statistics-export.md).
- Tổng quan lấy tối đa 3 sản phẩm bán chạy từ các đơn "Giao thành công" trong kỳ báo cáo.

**Quyết định đã chốt**
- Chỉ Nhân viên xem dashboard; Khách hàng và Admin không xem được (đã chốt 15/11/2026).
- Không làm chỉ số "Hiệu quả khuyến mãi"; chuyển sang Out of Scope (đã chốt 15/11/2026).
- Kỳ báo cáo mặc định là tháng hiện tại, chọn được khoảng thời gian. Từ ngày bắt đầu: dd/mm/yyyy đến ngày kết thúc: dd/mm/yyyy, ngày bắt đầu phải nhỏ hơn ngày kết thúc. Nếu vi phạm như ngày bắt đầu lớn hơn hoặc bằng ngày kết thúc, thông báo lỗi cho người dùng để nhập lại.
- Doanh thu, lợi nhuận gộp và danh sách sản phẩm bán chạy được ghi nhận vào kỳ chứa ngày đơn chuyển sang "Giao thành công" (đã chốt 22/11/2026).
- Doanh thu là tiền hàng sau giảm, không gồm phí vận chuyển. Tổng quan và tab chi tiết cùng xếp theo số lượng bán.
- Trang chủ nhân viên hiển thị 3 sản phẩm đầu của Top 10.
- Tổng quan bán hàng có hai tab. Tra cứu số lượng theo biến thể ở màn Tồn kho của UC-39 (đã chốt 11/12/2026).

- Tiền nhập hàng theo nhà cung cấp lọc theo ngày tạo phiếu, chỉ tính phiếu đã xác nhận tại thời điểm xem; số liệu kỳ cũ có thể tăng khi xác nhận muộn. Không bổ sung thời điểm xác nhận phiếu nhập (đã chốt 22/11/2026, UC-34).

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt chỉ Nhân viên xem dashboard
- v3 (2026-11-15): bỏ chỉ số "Hiệu quả khuyến mãi" (chuyển Out of Scope)
- v4 (2026-11-20): đồng bộ BR-GIAIDOAN1 — số đơn theo trạng thái: thêm "Chờ lấy hàng", bỏ "Bị từ chối"
- v5 (2026-11-21): chốt dashboard không cache phía server; phân biệt với khối bán chạy trang chủ
- v6 (2026-11-21): theo BR-GIAIDOAN1 v22 — trang dashboard trả `no-store` thay cho `private, no-cache` + `ETag`
- v7 (2026-11-22): chốt ngày giao thành công làm mốc ghi nhận doanh thu, lợi nhuận gộp và Top 10
- v8 (2026-11-22): đồng bộ kỳ tiền nhập hàng theo ngày tạo phiếu với UC-34, giữ các quy tắc dashboard đã có trên main; cập nhật AC-5 và thêm AC-10 cho xác nhận khác kỳ tạo
- v9 (2026-11-28): đặt giới hạn danh sách sản phẩm bán chạy trên dashboard là Top 3.
- v10 (2026-11-28): thêm lựa chọn nhanh Hôm nay và Hôm qua để xem báo cáo từng ngày theo giờ Việt Nam.
- v11 (2026-11-28): hiển thị ba tab chi tiết dạng bảng và bỏ bộ lọc ngày ở tab Tồn kho thấp.
- v12 (2026-12-02): chốt Top 3 Tổng quan, Top 10 tab chi tiết và các tiêu chí nghiệm thu Thống kê.
- v13 (2026-12-10): thêm biểu đồ Top 5 sản phẩm theo từng quý trên Thống kê (issue #59).
- v14 (2026-12-10): thêm xuất Excel hai bảng Thống kê và tooltip số tiền chính xác trên hai biểu đồ (AC-16, AC-17).
- v15 (2026-12-11): rút dashboard còn hai tab, bỏ thẻ và khung tồn kho thấp, tra cứu tồn qua UC-39.
- v16 (2026-12-11): cập nhật xuất Excel Thống kê theo bộ lọc hiện tại (`group_by`, `limit`, `period_type`, `month_count`, `start_month`), giữ cột Mã, định dạng `#,##0 "đ"` bỏ cột `Đơn vị`, tên file theo bộ lọc.
