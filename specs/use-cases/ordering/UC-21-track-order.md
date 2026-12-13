# UC-21: Theo dõi đơn hàng

## Metadata
- **ID:** UC-21
- **Module:** ordering
- **Liên quan tới BR:** BR-003
- **Status:** draft

## Actor
Khách hàng

## Trigger
Khách mở trang "Đơn hàng của tôi".

## Preconditions
- Khách đã đăng nhập.

## Main Flow
1. Hệ thống hiển thị danh sách đơn của khách, mới nhất trước, 10 đơn/trang: mã đơn, ngày đặt, tổng thanh toán, phương thức thanh toán, trạng thái đơn, trạng thái thanh toán. Các tab theo thứ tự “Tất cả”, “Chưa xử lý”, “Đã xác nhận”, “Chờ lấy hàng”, “Đang giao”, “Giao thành công”, “Giao không thành công”, “Đã hủy” hiển thị số đơn tương ứng; phân trang giữ tab đang chọn. Số trang thiếu hoặc không hợp lệ về trang 1; số trang vượt giới hạn về trang cuối.
2. Khách chọn một đơn.
3. Hệ thống hiển thị chi tiết: các dòng hàng (tên, size, số lượng, đơn giá), tạm tính, mức giảm, phí vận chuyển, tổng thanh toán, thông tin nhận hàng, trạng thái đơn hiện tại.

## Alternative Flows
- **3a. Giai đoạn 2 — đơn QR chưa thanh toán, còn hạn:** chỉ hiển thị mã QR và hạn thanh toán khi đơn ở "Chưa xử lý", "Chưa thanh toán" và còn hạn (UC-20); đơn đã hủy không hiển thị QR.
- **3b. Đơn "Chưa xử lý":** chi tiết hiển thị nút "Hủy đơn" (UC-22).
- **3c. Đơn "Giao thành công":** chi tiết hiển thị liên kết xem hóa đơn (UC-27).
- **3d. Đơn giao không thành công:** tiến trình đánh dấu các bước đã qua và hiển thị bước cuối “Giao không thành công” kèm thời điểm chuyển trạng thái nếu có.
- **1a. Chưa có đơn nào:** hiển thị "Bạn chưa có đơn hàng nào".

## Exceptions
- **E1. Xem đơn của người khác:** khách mở đơn không thuộc tài khoản mình → hệ thống từ chối, báo không tìm thấy đơn.

## Postconditions
- Không thay đổi dữ liệu.

## Acceptance Criteria

### AC-1: Danh sách đơn của khách
Given: khách A có 3 đơn, khách B có 2 đơn
When: khách A mở "Đơn hàng của tôi"
Then: chỉ thấy 3 đơn của mình, đơn mới nhất ở đầu

### AC-2: Chi tiết đơn
Given: đơn của khách có 2 dòng hàng, mức giảm 50.000đ, phí vận chuyển mặc định 12.000đ
When: khách mở chi tiết đơn
Then: thấy đủ 2 dòng hàng, tạm tính, mức giảm, phí vận chuyển, tổng thanh toán và trạng thái đơn

### AC-3: Trạng thái cập nhật khi giao hàng
Given: đơn đang "Đã xác nhận"
When: Nhân viên bàn giao đơn cho vận chuyển (UC-40), sau đó Trang giả lập vận chuyển bấm "Đã giao" (UC-36)
Then: khách mở lại chi tiết đơn lần lượt thấy trạng thái "Đang giao" rồi "Giao thành công"

### AC-4: Không xem được đơn của người khác
Given: đơn 4HZP8W1N thuộc khách B
When: khách A mở chi tiết 4HZP8W1N
Then: hệ thống báo không tìm thấy đơn

### AC-5: Nút hủy chỉ hiện khi "Chưa xử lý"
Given: đơn ở trạng thái "Đã xác nhận"
When: khách mở chi tiết đơn
Then: không có nút "Hủy đơn"

## Dependencies
- **Upstream UC:** UC-19 Đặt hàng thanh toán COD, UC-20 Đặt hàng thanh toán chuyển khoản QR (giai đoạn 2), UC-23 Xác nhận đơn hàng, UC-40 Bàn giao đơn cho vận chuyển, UC-36 Cập nhật trạng thái giao hàng
- **Downstream UC:** UC-22 Hủy đơn hàng, UC-27 Xem hóa đơn
- **External Systems:** Không có

## Notes
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung). Trạng thái đơn hiển thị phải phản ánh cập nhật mới nhất từ trang giả lập.
- Nhân viên xem và xử lý đơn qua UC-23; UC-21 chỉ dành cho Khách hàng xem các đơn thuộc tài khoản của mình.

### Quyết định đã chốt
- Trạng thái đơn: Chưa xử lý → Đã xác nhận → Chờ lấy hàng → Đang giao → Giao thành công | Giao không thành công; Đã hủy (đã chốt 15/11/2026, cập nhật 20/11/2026: thêm "Chờ lấy hàng", bỏ "Bị từ chối").

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt bộ trạng thái đơn
- v3 (2026-11-15): "Đang giao" do Nhân viên bàn giao (UC-40), trang giả lập chỉ cập nhật kết quả giao (UC-36); sửa AC-3
- v4 (2026-11-20): đồng bộ BR-GIAIDOAN1 — thêm trạng thái "Chờ lấy hàng", bỏ "Bị từ chối"; mã đơn ví dụ theo định dạng Crockford Base32
- v5 (2026-11-22): thống nhất phí vận chuyển mặc định 12.000đ khi hiển thị chi tiết đơn.
- v6 (2026-11-22): đồng bộ điều kiện hiển thị QR với UC-20, loại trừ đơn đã hủy.
- v7 (2026-11-30): bỏ thuộc tính màu, biến thể theo size.
- (2026-12-05): theo quyết định dev hiển thị 10 đơn mỗi trang, thông tin thanh toán và tab, bước giao thất bại.
- v8 (2026-12-09): đưa nhánh hiển thị lại VietQR và hạn thanh toán sang giai đoạn 2.
- v9 (2026-12-13): Dev quyết định thống nhất một nhãn cho mỗi trạng thái đơn và tách tab “Đang xử lý” thành “Đã xác nhận” và “Chờ lấy hàng”.
