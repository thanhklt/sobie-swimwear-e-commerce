# DESIGN · Dashboard UC-37

**Thiết kế được duyệt ngày 28/11/2026.** Phạm vi là màn hình **Tổng quan bán hàng** dành cho Nhân viên trong cổng quản trị Sobie Swimwear. [Đặc tả UC-37](../../../specs/use-cases/reporting/UC-37-view-dashboard.md) · [Template dashboard](templates/reporting/dashboard.html)

Tổng quan và Thống kê dùng chung [template sidebar Nhân viên](../../shared/web/templates/_employee/sidebar.html) và [CSS sidebar](../../shared/static/css/_employee/sidebar.css).

Layout báo cáo nạp CSS [Tổng quan](../../static/css/reporting-dashboard.css) rồi [Thống kê](../../static/css/reporting-statistics.css). Cuối trang, layout nạp lần lượt các script [báo cáo](../../static/js/reporting-dashboard.js), [biểu đồ trạng thái](../../static/js/reporting-status-chart.js), [tooltip biểu đồ cột](../../static/js/reporting-bar-tooltip.js) và [xuất Excel](../../static/js/reporting-export.js).

## Phối màu

Ảnh tham chiếu dùng xanh biển rất đậm để giữ khung, lime sáng để hướng mắt tới hành động và nền trắng ấm để nội dung dễ đọc. Áp dụng cách phối đó vào dashboard, với **Xem báo cáo** là điểm nhấn lime nổi nhất trên màn hình.

```mermaid
flowchart LR
    navy["Biển đậm · #0B202B"] ~~~ lime["Lime · #D6F34B"] ~~~ canvas["Trắng ấm · #F4F2ED"] ~~~ teal["Xanh nước · #007683"]
    style navy fill:#0B202B,stroke:#0B202B,color:#FFFFFF
    style lime fill:#D6F34B,stroke:#A9C62E,color:#101B23
    style canvas fill:#F4F2ED,stroke:#D8DEDC,color:#101B23
    style teal fill:#007683,stroke:#007683,color:#FFFFFF
```

| Thành phần | Màu | Cách dùng |
|---|---|---|
| Thanh điều hướng | `#0B202B` | Nền xanh biển đậm, chữ trắng. Mục đang chọn có nền `#173643` và vạch lime. |
| Hành động chính | `#D6F34B` | Nút **Xem báo cáo**, chữ đậm `#101B23`. Khi rê chuột đổi sang `#C8E83A`. |
| Nền và bề mặt | `#F4F2ED`, `#FFFFFF` | Nền trang trắng ấm. Bộ lọc, thẻ và bảng đặt trên nền trắng với viền `#D8DEDC`. |
| Chữ | `#101B23`, `#52616A` | Chữ chính và số liệu dùng màu đậm. Chú thích và mã dùng màu xám xanh. |
| Dữ liệu bình thường | `#007683`, `#0E5165` | Tab hiện tại, số thứ hạng và màu nhấn trên biểu đồ. Các trạng thái có nhãn và số đếm riêng. |
| Lỗi và tồn bằng 0 | `#A12631` trên `#FFF0EF` | Thông báo ngày sai, nhãn tồn `0 chiếc` và số lợi nhuận âm kèm dấu trừ. |

Biểu đồ đơn hàng dùng `#617985` cho **Chưa xử lý**, `#0E5165` cho **Đã xác nhận**, `#5086A2` cho **Chờ lấy hàng**, `#3A63A1` cho **Đang giao**, `#007683` cho **Giao thành công**, `#BD741A` cho **Giao không thành công** và `#A12631` cho **Đã hủy**. Mỗi màu đi cùng tên trạng thái và số đơn trong chú giải.

Khi rê chuột, dùng bàn phím hoặc chạm vào một trạng thái, dòng đó sáng lên và mũi tên nét đứt cùng màu nối tới giữa lát tương ứng. Trạng thái có `0` đơn hiển thị dòng được tô sáng cùng chấm màu. Bấm hoặc chạm lần nữa để bỏ ghim trạng thái.

Tiêu đề dùng nét đậm, hơi hẹp để gợi phong cách tiêu đề trong ảnh. Chữ giao diện ưu tiên `Segoe UI` hoặc `system-ui`. Số tiền và số lượng dùng chữ số độ rộng đều để các cột thẳng hàng. Bo góc thẻ khoảng `8–10 px` và dùng viền mảnh để bảng vẫn rõ khi có nhiều dòng.

## Bố cục

| Vị trí | Nội dung |
|---|---|
| Sidebar | SOBIE, **Tổng quan**, **Thống kê** (ngay dưới Tổng quan) và ba nhóm Bán hàng, Kho & nhập hàng, Tài khoản. Các nhóm nghiệp vụ hiển thị theo mẫu và chờ route tương ứng. |
| Đầu trang | Tiêu đề và hai tab báo cáo (**Tổng quan**, **Sản phẩm bán chạy**). Bộ lọc gồm hai hàng: hàng trên đặt `Kỳ báo cáo` cạnh hai ô ngày và nút **Xem báo cáo**, hàng dưới đặt các lựa chọn nhanh. |
| Khung chỉ số | Doanh thu, Lợi nhuận gộp và Đơn tạo trong kỳ nằm cùng hàng trên máy tính. |
| Khung báo cáo | Lưới hai cột có đường phân cách. Hàng trên là biểu đồ đơn và Sản phẩm bán chạy (tối đa 3 dòng). Hàng dưới là bảng Tiền nhập theo nhà cung cấp trải hết chiều rộng. |

Trên điện thoại, sidebar chuyển lên đầu trang, các tab cuộn ngang, các khu vực báo cáo xếp một cột và thẻ chỉ số xếp dọc trên màn hình hẹp. Tên sản phẩm dài được xuống dòng và các cột số căn phải.

## Các tab báo cáo

| Tab | Nội dung hiển thị | Mốc lấy dữ liệu |
|---|---|---|
| **Tổng quan** | Ba thẻ chỉ số, biểu đồ vòng đơn theo trạng thái, tối đa 3 sản phẩm bán chạy và bảng Tiền nhập theo nhà cung cấp. **Xem Top 10** mở tab **Sản phẩm bán chạy**. | Dùng kỳ báo cáo đang chọn. |
| **Sản phẩm bán chạy** | Bảng Top 10 gồm Số thứ tự, sản phẩm kèm ảnh, mã sản phẩm và số lượng bán. | Tính theo ngày giao thành công trong kỳ và gộp các SKU theo sản phẩm. |

Tab chi tiết mở bảng ở toàn bộ chiều rộng nội dung. Hàng tab đánh dấu báo cáo đang xem bằng vạch xanh nước. Bộ lọc ngày có ở cả hai tab. Trên màn hình hẹp, bảng chi tiết có thể cuộn ngang.

Đường dẫn giữ kỳ báo cáo và mã tab đang mở, `#tong-quan` hoặc `#ban-chay`. Khi gửi bộ lọc, tải lại trang hay dùng nút Quay lại của trình duyệt, người xem quay về đúng tab. Khoảng ngày sai hiển thị thông báo dưới bộ lọc và giữ kết quả kỳ trước ngay trong tab đó. [GD] [Sơ đồ R01](../../../docs/sequence/reporting/portal_dashboard/get-dashboard.md)

## Dữ liệu hiển thị theo UC-37

| Khu vực | Hiển thị | Cách đọc số liệu |
|---|---|---|
| **Doanh thu** | Số tiền VND trên thẻ Doanh thu. | Cộng tiền hàng sau giảm của các đơn giao thành công trong kỳ, đã loại phí vận chuyển. |
| **Lợi nhuận gộp** | Số tiền VND trên thẻ Lợi nhuận gộp. | Doanh thu trừ tổng `số lượng × giá vốn đã lưu lúc đặt` của cùng nhóm đơn. |
| **Đơn theo trạng thái** | Tổng đơn trên thẻ. Biểu đồ vòng đi kèm nhãn và số đếm của cả 7 trạng thái, kể cả trạng thái có số lượng `0`. | Đếm theo ngày tạo đơn trong kỳ và nhóm theo trạng thái hiện tại. |
| **Sản phẩm bán chạy** | Tối đa 3 sản phẩm ở Tổng quan và 10 sản phẩm ở tab chi tiết, cùng xếp theo số lượng giảm dần. Mỗi dòng có ảnh đại diện Catalog, tên, mã sản phẩm và số chiếc. Ảnh trống hoặc lỗi tải hiển thị ô ảnh mặc định. | Cộng số lượng các biến thể theo sản phẩm từ các đơn giao thành công trong kỳ, gồm cả các đơn của sản phẩm hiện đã ngừng bán. |
| **Tiền nhập theo nhà cung cấp** | Bảng mã, tên nhà cung cấp và tổng tiền nhập VND. | Chỉ gồm phiếu đã xác nhận tại thời điểm xem, tính vào kỳ lập phiếu. |

## Bộ lọc và các trạng thái

- **Mở dashboard** — Hiển thị tháng hiện tại theo `Asia/Ho_Chi_Minh`.
- **Đổi kỳ** — Nhập **Từ ngày** và **Đến ngày** theo `dd/mm/yyyy`, rồi chọn **Xem báo cáo**. Có thể chọn ngày bằng biểu tượng lịch trên trình duyệt hỗ trợ. Khi báo lỗi, dòng **Kỳ đang hiển thị** cho biết kết quả thuộc kỳ nào.
- **Chọn nhanh** — **Hôm nay** và **Hôm qua** lấy một ngày theo giờ Việt Nam. **7 ngày trước** lấy 7 ngày kết thúc vào hôm qua. **Tháng trước** và **Quý trước** lấy trọn kỳ lịch trước đó. Mỗi lựa chọn tải báo cáo ngay và giữ tab đang mở. Trên màn hình hẹp, các lựa chọn nhanh xuống hàng riêng.
- **Khoảng ngày sai** — Khi thiếu mốc, sai định dạng hoặc ngày bắt đầu lớn hơn hay bằng ngày kết thúc, hiển thị lỗi ngay dưới bộ lọc và giữ kết quả kỳ hợp lệ trước đó nếu có. Endpoint trả HTTP `400`.
- **Kỳ trống** — Doanh thu, lợi nhuận và số đơn hiển thị `0`. Sản phẩm bán chạy và tiền nhập có thông báo trống ở từng khu vực.
- **Quyền truy cập** — Màn hình dành cho phiên Nhân viên. Luồng từ chối truy cập thực hiện theo UC-37 và màn hình xác thực hiện tại. [Sơ đồ R01](../../../docs/sequence/reporting/portal_dashboard/get-dashboard.md)

## Tab Thống kê (Sidebar dưới Tổng quan)

- **Đường dẫn:** `GET /portal/reporting/statistics` (phiên Nhân viên). [Sơ đồ R02](../../../docs/sequence/reporting/portal_statistics/get-statistics.md)
- **Điều hướng & Đầu trang:** Dùng chung sidebar trái với màn hình Tổng quan (`SOBIE`, `Tổng quan`, **Thống kê** nằm ngay dưới `Tổng quan`, cùng các nhóm quản trị), tiêu đề `THỐNG KÊ`, nút lime **In báo cáo** (`window.print()`) và nút viền **Xuất Excel**.
- **Hàng 1 (2 khối tổng hợp 3 năm):**
  1. **Thu, chi và lợi nhuận (3 năm gần nhất):** Bảng `Tổng thu`, `Tổng chi`, `Lợi nhuận ròng` cho 3 năm gần nhất với đơn vị `đ` trực tiếp trong từng ô giá (`[GD]` Tổng chi đang tính theo giá vốn hàng bán của đơn giao thành công).
  2. **So sánh theo năm:** Biểu đồ cột nhóm 3 năm gần nhất (triệu đồng) tự động scale trục Y theo giá trị tuyệt đối lớn nhất (5 khoảng chia đẹp) với 3 chuỗi màu (`#007683` Tổng thu, `#8E9FA8` Tổng chi, `#B5DF3B` Lợi nhuận ròng). Khi lỗ, cột lợi nhuận nằm dưới mốc 0.
- **Hàng 2 (`Doanh thu sản phẩm theo kỳ` + Thanh bộ lọc):**
  - Thanh bộ lọc mặc định gồm 4 ô: `Năm` (`current_year`), `Xem theo` (`Sản phẩm` mặc định / `Nhân viên phụ trách` / `Khách hàng`), `Hiển thị` (`Top 10` / `Top 20` / `Tất cả`), `Kỳ báo cáo` (`Theo quý` mặc định / `Theo tháng` / `Theo năm`). `[GD]` Nhân viên phụ trách được tính theo nhân viên thao tác gần nhất (`EMPLOYEE`) trên lịch sử trạng thái đơn `DELIVERED`, đơn chưa có thao tác nhân viên gom vào `Chưa phân công`.
  - Khi chọn **Theo quý (mặc định):** Bảng số liệu thuần 4 quý (`Quý 1` → `Quý 4`) hiển thị đủ số tiền kèm đơn vị `đ` ở mọi ô giá (không nền nhiệt, không cột `Đơn vị`) + cột `Tổng cộng`, nút `Xem thêm · Top 20` khi có nhiều hơn 10 dòng, và biểu đồ cột nhóm Top 5 theo từng quý tự động scale trục Y theo cột cao nhất (5 khoảng chia) kèm chú giải 4 cột.
  - Khi chọn **Theo tháng:** Hiện thêm `Số tháng` (`3`, `6`, `9`, `12 tháng`) và `Từ tháng` (tự động giới hạn trong `Tháng 1 .. Tháng (13 - Số tháng)` để không vượt quá Tháng 12); bảng hiển thị đầy đủ số tiền kèm đơn vị `đ` ở mọi ô giá, biểu đồ cột nhóm hiển thị đúng các tháng hợp lệ đã chọn.
  - Khi chọn **Theo năm:** Khóa `Năm` ở năm hiện tại, bảng hiển thị `Doanh thu YYYY` kèm đơn vị `đ` và `Tỷ trọng %`, biểu đồ tròn tối đa 344px hiển thị tổng năm chính xác ở tâm. Chú giải bên dưới liệt kê Top 5 và phần còn lại với doanh thu, tỷ trọng. Lát dưới 6% chỉ hiện tỷ trọng trong chú giải và tooltip để tránh chồng chữ. Khi xem theo năm, tính tổng năm và tỷ trọng trên toàn bộ dữ liệu trước khi giới hạn số dòng. Chỉ thêm dòng Tổng Top N khi còn đối tượng ngoài bảng.
- **Tooltip:** Rê chuột hoặc dùng Tab trên toàn bộ chiều cao cột hoặc lát biểu đồ tròn để xem số tiền chính xác (`1.900.000 ₫`), nhấn Escape để ẩn.
- **Xuất Excel:** Nút nhận đầy đủ bộ lọc đang hiển thị (`year`, `group_by`, `limit`, `period_type`, `month_count`, `start_month`) và được cập nhật qua OOB khi đổi bộ lọc. Tên file gợi ý phản ánh bộ lọc (ví dụ `thong-ke-2026-san-pham-theo-quy-top10.xlsx`), gồm một sheet có viền bảng rõ ràng với bảng thu–chi 3 năm và bảng theo kỳ đang lọc (giữ cột Mã `Mã SP`/`Mã NV`/`Mã KH`, bỏ cột `Đơn vị`, định dạng tiền `#,##0 "đ"`, cột `Tỷ trọng` text khi `Theo năm`, và giờ xuất theo giờ Việt Nam). [Sơ đồ R03](../../../docs/sequence/reporting/portal_statistics/get-statistics-export.md)
- **Xử lý lỗi bộ lọc:** Khi `year` không hợp lệ (`< 1900`, `> 9999` hoặc sai định dạng) hoặc `month_count`/`start_month` vi phạm ràng buộc, trả HTTP `400`, hiển thị thông báo lỗi và giữ kết quả hợp lệ trước đó.

Nhãn chữ, số lượng hoặc dấu trừ đi cùng màu trạng thái. Vòng focus bàn phím dùng lime trên nền tối và xanh nước trên nền sáng. Dữ liệu tiền hiển thị đầy đủ dạng `1.900.000 ₫` để tiện đối chiếu.

## Câu hỏi mở

- **[GD] Điều hướng trong UC-37** — Có duyệt cách mở từng báo cáo ở chế độ xem riêng và giữ tab qua đường dẫn như bản triển khai hiện tại không?
- **[GD] 7 ngày trước** — Bản triển khai lấy 7 ngày đã qua, đến hết hôm qua theo giờ Việt Nam. Cách hiểu này chờ xác nhận.
