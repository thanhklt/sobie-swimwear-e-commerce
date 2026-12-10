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
| Tồn thấp và cảnh báo | `#784300` trên `#FFF0D3` | Nhãn số lượng tồn thấp luôn có số chiếc. |
| Lỗi và tồn bằng 0 | `#A12631` trên `#FFF0EF` | Thông báo ngày sai, nhãn tồn `0 chiếc` và số lợi nhuận âm kèm dấu trừ. |

Biểu đồ đơn hàng dùng `#617985` cho **Chưa xử lý**, `#0E5165` cho **Đã xác nhận**, `#5086A2` cho **Chờ lấy hàng**, `#3A63A1` cho **Đang giao**, `#007683` cho **Giao thành công**, `#BD741A` cho **Giao không thành công** và `#A12631` cho **Đã hủy**. Mỗi màu đi cùng tên trạng thái và số đơn trong chú giải.

Khi rê chuột, dùng bàn phím hoặc chạm vào một trạng thái, dòng đó sáng lên và mũi tên nét đứt cùng màu nối tới giữa lát tương ứng. Trạng thái có `0` đơn hiển thị dòng được tô sáng cùng chấm màu. Bấm hoặc chạm lần nữa để bỏ ghim trạng thái.

Tiêu đề dùng nét đậm, hơi hẹp để gợi phong cách tiêu đề trong ảnh. Chữ giao diện ưu tiên `Segoe UI` hoặc `system-ui`. Số tiền và số lượng dùng chữ số độ rộng đều để các cột thẳng hàng. Bo góc thẻ khoảng `8–10 px` và dùng viền mảnh để bảng vẫn rõ khi có nhiều dòng.

## Bố cục

| Vị trí | Nội dung |
|---|---|
| Sidebar | SOBIE, **Tổng quan**, **Thống kê** (ngay dưới Tổng quan) và ba nhóm Bán hàng, Kho & nhập hàng, Tài khoản. Các nhóm nghiệp vụ hiển thị theo mẫu và chờ route tương ứng. |
| Đầu trang | Tiêu đề và năm tab báo cáo (`Tổng quan`, `Đơn theo trạng thái`, `Sản phẩm bán chạy`, `Tồn kho thấp`, `Tiền nhập hàng`). Bộ lọc gồm hai hàng: hàng trên đặt `Kỳ báo cáo` cạnh hai ô ngày và nút **Xem báo cáo**, hàng dưới đặt các lựa chọn nhanh. |
| Khung chỉ số | Doanh thu, Lợi nhuận gộp, Đơn tạo trong kỳ và SKU tồn kho thấp nằm cùng hàng trên máy tính. |
| Khung báo cáo | Lưới hai cột có đường phân cách. Hàng trên là biểu đồ đơn và Sản phẩm bán chạy (3 dòng đầu trên Tổng quan), hàng dưới là tồn kho thấp và tiền nhập. |

Trên điện thoại, sidebar chuyển lên đầu trang, các tab cuộn ngang, chỉ số chia hai cột khi đủ chỗ, còn các khu vực báo cáo xếp một cột. Tên sản phẩm dài được xuống dòng và các cột số căn phải.

## Các tab báo cáo

| Tab | Nội dung hiển thị | Mốc lấy dữ liệu |
|---|---|---|
| **Tổng quan** | Bốn chỉ số, biểu đồ vòng đơn theo trạng thái và các khu vực tóm tắt. **Xem Top 10** trong khung **Sản phẩm bán chạy** và **Xem N SKU khác** trong khung **Tồn kho thấp** mở tab tương ứng. | Dùng kỳ báo cáo đang chọn. |
| **Đơn theo trạng thái** | Biểu đồ vòng đơn và chú giải 7 trạng thái ở toàn bộ chiều rộng nội dung. | Đếm theo ngày tạo đơn trong kỳ. |
| **Sản phẩm bán chạy** | Bảng Top 10 gồm Số thứ tự, sản phẩm kèm ảnh, mã sản phẩm và số lượng bán. | Tính theo ngày giao thành công trong kỳ và gộp các SKU theo sản phẩm. |
| **Tồn kho thấp** | Bảng sản phẩm kèm ảnh, SKU và số lượng tồn. Hiển thị cả SKU có tồn bằng ngưỡng. | Tồn hiện tại, kể cả khi kỳ báo cáo trống. |
| **Tiền nhập hàng** | Bảng tên, mã nhà cung cấp, tiền nhập và dòng tổng tiền nhập. | Tính theo ngày lập phiếu trong kỳ. Phiếu phải ở trạng thái đã xác nhận tại thời điểm xem. |

Tab chi tiết mở bảng ở toàn bộ chiều rộng nội dung. Hàng tab đánh dấu báo cáo đang xem bằng vạch xanh nước. Bộ lọc ngày nằm ở Tổng quan, Sản phẩm bán chạy và Tiền nhập hàng. Tab Tồn kho thấp mở thẳng bảng. Trên màn hình hẹp, bảng chi tiết có thể cuộn ngang.

Đường dẫn giữ kỳ báo cáo và mã tab `#ban-chay`, `#ton-kho` hoặc `#nhap-hang`. Khi gửi bộ lọc, tải lại trang hay dùng nút Quay lại của trình duyệt, người xem quay về đúng tab. Khoảng ngày sai hiển thị thông báo dưới bộ lọc và giữ kết quả kỳ trước ngay trong tab đó. [GD] [Sơ đồ R01](../../../docs/sequence/reporting/uc-37-get-dashboard.md)

## Dữ liệu hiển thị theo UC-37

| Khu vực | Hiển thị | Cách đọc số liệu |
|---|---|---|
| **Doanh thu** | Số tiền VND trên thẻ Doanh thu. | Cộng tiền hàng sau giảm của các đơn giao thành công trong kỳ, đã loại phí vận chuyển. |
| **Lợi nhuận gộp** | Số tiền VND trên thẻ Lợi nhuận gộp. | Doanh thu trừ tổng `số lượng × giá vốn đã lưu lúc đặt` của cùng nhóm đơn. |
| **Đơn theo trạng thái** | Tổng đơn trên thẻ. Biểu đồ vòng đi kèm nhãn và số đếm của cả 7 trạng thái, kể cả trạng thái có số lượng `0`. | Đếm theo ngày tạo đơn trong kỳ và nhóm theo trạng thái hiện tại. |
| **Sản phẩm bán chạy** | Tối đa 3 sản phẩm ở Tổng quan và 10 sản phẩm ở tab chi tiết, cùng xếp theo số lượng giảm dần. Mỗi dòng có ảnh đại diện Catalog, tên, mã sản phẩm và số chiếc. Ảnh trống hoặc lỗi tải hiển thị ô ảnh mặc định. | Cộng số lượng các biến thể theo sản phẩm từ các đơn giao thành công trong kỳ, gồm cả các đơn của sản phẩm hiện đã ngừng bán. |
| **Tồn kho thấp** | Số SKU tồn thấp trên thẻ. Màn hình Tổng quan hiển thị SKU đầu tiên. Tab Tồn kho thấp hiển thị toàn bộ SKU với ảnh đại diện Catalog, tên, mã và số lượng tồn. Dùng ô ảnh mặc định nếu thiếu ảnh hoặc ảnh lỗi tải. | Tính tại thời điểm xem, bao gồm SKU có tồn bằng ngưỡng. |
| **Tiền nhập theo nhà cung cấp** | Bảng mã, tên nhà cung cấp và tổng tiền nhập VND. | Chỉ gồm phiếu đã xác nhận tại thời điểm xem, tính vào kỳ lập phiếu. |

## Bộ lọc và các trạng thái

- **Mở dashboard** — Hiển thị tháng hiện tại theo `Asia/Ho_Chi_Minh`.
- **Đổi kỳ** — Nhập **Từ ngày** và **Đến ngày** theo `dd/mm/yyyy`, rồi chọn **Xem báo cáo**. Có thể chọn ngày bằng biểu tượng lịch trên trình duyệt hỗ trợ. Khi báo lỗi, dòng **Kỳ đang hiển thị** cho biết kết quả thuộc kỳ nào.
- **Chọn nhanh** — **Hôm nay** và **Hôm qua** lấy một ngày theo giờ Việt Nam. **7 ngày trước** lấy 7 ngày kết thúc vào hôm qua. **Tháng trước** và **Quý trước** lấy trọn kỳ lịch trước đó. Mỗi lựa chọn tải báo cáo ngay và giữ tab đang mở. Trên màn hình hẹp, các lựa chọn nhanh xuống hàng riêng.
- **Khoảng ngày sai** — Khi thiếu mốc, sai định dạng hoặc ngày bắt đầu lớn hơn hay bằng ngày kết thúc, hiển thị lỗi ngay dưới bộ lọc và giữ kết quả kỳ hợp lệ trước đó nếu có. Endpoint trả HTTP `400`.
- **Kỳ trống** — Doanh thu, lợi nhuận và số đơn hiển thị `0`. Sản phẩm bán chạy và tiền nhập có thông báo trống ở từng khu vực. Tồn kho thấp vẫn hiển thị theo dữ liệu tại thời điểm xem.
- **Quyền truy cập** — Màn hình dành cho phiên Nhân viên. Luồng từ chối truy cập thực hiện theo UC-37 và màn hình xác thực hiện tại. [Sơ đồ R01](../../../docs/sequence/reporting/uc-37-get-dashboard.md)

## Tab Thống kê (Sidebar dưới Tổng quan)

- **Đường dẫn:** `GET /api/v1/reporting/staff/statistics` (phiên Nhân viên). [Sơ đồ R02](../../../docs/sequence/reporting/uc-37-get-statistics.md)
- **Điều hướng & Đầu trang:** Dùng chung sidebar trái với màn hình Tổng quan (`SOBIE`, `Tổng quan`, **Thống kê** nằm ngay dưới `Tổng quan`, cùng các nhóm quản trị), tiêu đề `THỐNG KÊ`, nút lime **In báo cáo** (`window.print()`), nút viền **Xuất Excel** và hai tab chuyển đổi `Tổng quan` / `Thống kê`.
- **Lưới 4 khối (2×2):**
  1. **Thu, chi và lợi nhuận (3 năm gần nhất):** Bảng `Tổng thu`, `Tổng chi`, `Lợi nhuận ròng` cho 3 năm gần nhất theo số nguyên VNĐ kèm cột `Đơn vị` (`VNĐ`) (`[GD]` Tổng chi đang tính theo giá vốn hàng bán của đơn giao thành công).
  2. **So sánh theo năm:** Biểu đồ cột nhóm 3 năm gần nhất (triệu đồng) với 3 chuỗi màu (`#007683` Tổng thu, `#8E9FA8` Tổng chi, `#B5DF3B` Lợi nhuận ròng). Khi lỗ, cột lợi nhuận nằm dưới mốc 0.
  3. **Top 10 sản phẩm theo doanh thu:** Xếp hạng 1–10 theo tổng doanh thu năm giảm dần; bảng gồm `Hạng`, `Sản phẩm`, `Q1`, `Q2`, `Q3`, `Q4` (doanh thu từng quý theo số nguyên VNĐ, tô màu heatmap 5 mức từ thấp tới cao), `Tổng cộng` và cột `Đơn vị` (`VNĐ`), theo năm chọn từ ô `Năm` ở góc dưới trái. Dòng cuối `Tổng doanh thu trong kỳ` (nền `--teal-soft`, chữ đậm) cộng doanh thu từng quý và cả năm của 10 sản phẩm trong bảng (`quarter_totals`).
  4. **Top 5 sản phẩm theo quý:** Biểu đồ cột nhóm, mỗi quý tối đa 5 cột là 5 sản phẩm có doanh thu cao nhất **trong quý đó** (xếp riêng từng quý, cột cao nhất bên trái), trục y theo triệu đồng. Màu theo hạng, giống nhau ở mọi quý: `#3B608C`, `#007F7B`, `#7657AD`, `#A85F2D`, `#A23D69` (hạng 1→5). Chú giải chia 4 cột theo quý, liệt kê tên sản phẩm theo hạng; quý chưa có doanh thu ghi `Chưa có doanh thu` (issue #59).
- **Tooltip:** Rê chuột hoặc dùng Tab trên toàn bộ chiều cao cột để xem số tiền chính xác. Biểu đồ năm hiện năm và chỉ số, kể cả lợi nhuận âm hoặc bằng 0. Biểu đồ quý hiện quý, hạng và tên sản phẩm. Chạm để bật hoặc tắt, nhấn Escape để ẩn.
- **Xuất Excel:** Nút dùng năm đang hiển thị và được cập nhật qua OOB khi đổi năm. File `thong-ke-YYYY.xlsx` gồm một sheet có bảng thu–chi 3 năm, bảng Top 10 kèm mã sản phẩm, dòng tổng theo quý và giờ xuất theo giờ Việt Nam. Tiền được ghi dưới dạng số nguyên VND. Trình duyệt hỗ trợ mở hộp thoại lưu file, các trình duyệt khác dùng cài đặt tải xuống. Nút xuất và tooltip được ẩn khi in. [Sơ đồ R03](../../../docs/sequence/reporting/uc-37-export-statistics.md)
- **Xử lý lỗi năm:** Khi `year` không hợp lệ (`< 1900`, `> 9999` hoặc sai định dạng), trả HTTP `400`, hiển thị thông báo lỗi và giữ kết quả năm hợp lệ trước đó.

Nhãn chữ, số lượng hoặc dấu trừ đi cùng màu trạng thái. Vòng focus bàn phím dùng lime trên nền tối và xanh nước trên nền sáng. Dữ liệu tiền hiển thị đầy đủ dạng `1.900.000 ₫` để tiện đối chiếu.

## Câu hỏi mở

- **[GD] Điều hướng trong UC-37** — Có duyệt cách mở từng báo cáo ở chế độ xem riêng và giữ tab qua đường dẫn như bản triển khai hiện tại không?
- **[GD] 7 ngày trước** — Bản triển khai lấy 7 ngày đã qua, đến hết hôm qua theo giờ Việt Nam. Cách hiểu này chờ xác nhận.
