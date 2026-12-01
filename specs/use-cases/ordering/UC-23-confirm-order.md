# UC-23: Xác nhận đơn hàng

## Metadata
- **ID:** UC-23
- **Module:** ordering
- **Liên quan tới BR:** BR-003
- **Status:** draft

## Actor
Nhân viên

## Trigger
Nhân viên mở trang quản lý đơn hàng trong khu vực quản trị.

## Preconditions
- Nhân viên đã đăng nhập.

## Main Flow
1. Hệ thống hiển thị danh sách đơn phía Backend (không tải toàn bộ đơn về Frontend để lọc), mặc định sắp xếp theo `created_at` giảm dần, có phân trang. Mỗi dòng gồm đúng **8 cột** (giữ nguyên thứ tự): mã đơn, khách, ngày đặt, tổng thanh toán, phương thức, trạng thái đơn, trạng thái thanh toán, thao tác.
   - **Bố cục bảng:** `table-layout: fixed` + phân bổ chiều rộng mục tiêu (%) — Mã 13 / Khách 20 / Ngày đặt 12 / Tổng 13 / Phương thức 9 / Trạng thái đơn 14 / Trạng thái thanh toán 13 / Thao tác 6 (có thể chỉnh nhẹ nếu badge/tên đủ chỗ). Scroll ngang trong container bảng khi hẹp; không ẩn cột; không áp dụng tỷ lệ này cho bảng danh sách hóa đơn.
   - **Khách hàng:** tên trên, SĐT dưới (màu phụ); tên tối đa 2 dòng + ellipsis nếu dài hơn; SĐT không xuống dòng.
   - **Ngày đặt:** dòng trên `DD/MM/YYYY`, dòng dưới `HH:mm` (`Asia/Ho_Chi_Minh`).
   - **Tổng thanh toán:** căn phải; định dạng Việt Nam kèm `đ` (ví dụ `1.992.000đ`); không tách số và đơn vị.
   - **Phương thức:** căn giữa; badge COD/QR. **Trạng thái đơn / thanh toán:** căn trái; badge theo nội dung, không cắt chữ. **Thao tác:** căn giữa; icon xem chi tiết.
   - Padding dọc hàng khoảng 12–16px; căn giữa theo chiều dọc; không giảm font toàn bảng để lấy chỗ.
2. Hệ thống cho phép Nhân viên kết hợp đồng thời các nhóm điều kiện theo AND:
   - lọc theo trạng thái đơn;
   - lọc theo phương thức thanh toán (`payment.payment_name`: `COD` | `QR`);
   - lọc theo trạng thái thanh toán (`order.order_payment_status`: `UNPAID` | `PAID`);
   - lọc theo thời gian dựa trên `created_at`, theo múi giờ `Asia/Ho_Chi_Minh`;
   - lọc theo tổng thanh toán đơn (`order_total_price`);
   - tìm kiếm qua một ô chung.
3. Ô tìm kiếm dùng placeholder `Tìm mã đơn, tên khách, SĐT...`. Hệ thống chuẩn hóa từ khóa rồi khớp:
   - loại bỏ khoảng trắng thừa ở đầu và cuối;
   - không phân biệt chữ hoa / chữ thường;
   - không phân biệt dấu tiếng Việt khi khớp tên khách (và cùng quy tắc chuẩn hóa trên từ khóa): ví dụ `Thùy` khớp `Thuỳ`, `Nguyen` khớp `Nguyễn`; mã đơn và SĐT vẫn khớp chuỗi đã chuẩn hóa tương ứng;
   - partial match;
   - chấp nhận mã đơn có hoặc không có ký tự `#` ở đầu (bỏ `#` trước khi khớp);
   - các trường mã đơn, tên khách hàng và số điện thoại kết hợp bằng OR;
   - UI debounce 300ms rồi gửi yêu cầu tìm `[GD]`.
4. Bộ lọc **Thanh toán** (một dropdown UI kết hợp; Backend vẫn hai điều kiện độc lập):
   - Label: Thanh toán; mặc định: **Tất cả thanh toán**.
   - Dùng `<select>` native + `<optgroup>` (tiêu đề nhóm không chọn được). Không bắt buộc style option active `#EAF3D0` / dấu check (native không hỗ trợ ổn định).
   - Ba nhóm, chín lựa chọn và mapping query (chỉ gửi param đang dùng; đổi lựa chọn thì bỏ param không còn áp dụng; không dùng mã ghép DB kiểu `QR_PAID`):

| Lựa chọn UI | `payment_method` | `payment_status` |
|---|---|---|
| Tất cả thanh toán | (không gửi) | (không gửi) |
| Tất cả đơn chưa thanh toán | (không gửi) | `UNPAID` |
| Tất cả đơn đã thanh toán | (không gửi) | `PAID` |
| Tất cả COD | `COD` | (không gửi) |
| COD – Chưa thanh toán | `COD` | `UNPAID` |
| COD – Đã thanh toán | `COD` | `PAID` |
| Tất cả QR | `QR` | (không gửi) |
| QR – Chưa thanh toán | `QR` | `UNPAID` |
| QR – Đã thanh toán | `QR` | `PAID` |

   - Query/API: `payment_method` ∈ {`COD`,`QR`}; `payment_status` ∈ {`UNPAID`,`PAID`}; map xuống `payment.payment_name` và `order.order_payment_status`. Không đổi Data Model / không tạo enum kết hợp mới.
   - Không áp dụng dropdown Thanh toán kết hợp này cho tab Danh sách hóa đơn (UC-27 giữ lọc phương thức riêng).
5. Bộ lọc thời gian gồm: Tất cả thời gian (mặc định), Hôm nay, 7 ngày gần đây, 30 ngày gần đây, 90 ngày gần đây, Tháng này, Tháng trước, và Tùy chỉnh với hai trường Từ ngày / Đến ngày. Khi lọc theo khoảng ngày, bao gồm toàn bộ ngày kết thúc (`created_at`, `Asia/Ho_Chi_Minh`).
6. Bộ lọc tổng thanh toán gồm: Tất cả giá trị (mặc định); Dưới 500.000đ; 500.000đ đến dưới 1.000.000đ; 1.000.000đ đến dưới 2.000.000đ; 2.000.000đ đến dưới 5.000.000đ; Từ 5.000.000đ trở lên; Tùy chỉnh với Giá trị từ / Giá trị đến. Lọc theo `order_total_price` (số nguyên VND trên đơn, không tính lại từ giá catalog hiện tại). Khoảng tùy chỉnh: không âm, min ≤ max, gồm cả hai biên; khoảng không hợp lệ không gửi yêu cầu lọc.
7. Bố cục bộ lọc danh sách đơn (UI portal Nhân viên):
   - **Hàng chính** (ổn định kích thước/vị trí), thứ tự: ô tìm kiếm, Trạng thái đơn hàng, **Thanh toán**, Thời gian, Giá trị đơn hàng, nút Đặt lại bộ lọc (gọn). Ô tìm rộng hơn dropdown; dropdown Thanh toán đủ rộng để hiện lựa chọn dài; wrap xuống hàng khi hẹp, không giảm font để ép một hàng.
   - **Vùng tùy chỉnh** nằm **dưới** hàng chính (không chèn vào hàng chính): chỉ hiện khi có ít nhất một dropdown đang là Tùy chỉnh. Nhóm khoảng thời gian (Từ ngày, Đến ngày) và nhóm khoảng giá trị (Giá trị từ, Giá trị đến) độc lập; desktop có thể xếp cạnh nhau, hẹp thì xếp dọc. Không chọn Tùy chỉnh thì ẩn hoàn toàn vùng này (không để khoảng trắng thừa).
8. Điều kiện hiện/ẩn và xóa state tùy chỉnh:
   - Chỉ hiện Từ ngày / Đến ngày khi Thời gian = Tùy chỉnh; chỉ hiện Giá trị từ / Giá trị đến khi Giá trị = Tùy chỉnh.
   - Khi rời Tùy chỉnh thời gian: ẩn nhóm ngày, xóa giá trị ngày, xóa thông báo lỗi ngày, không gửi `date_from` / `date_to` trên request tiếp theo.
   - Khi rời Tùy chỉnh giá trị: ẩn nhóm tiền, xóa giá trị tiền, xóa thông báo lỗi tiền, không gửi `amount_from` / `amount_to` trên request tiếp theo.
   - Khi `preset` / `amount_preset` khác `custom`, Backend bỏ qua các tham số tùy chỉnh còn sót (không lọc âm thầm theo giá trị cũ).
9. Quy tắc khoảng ngày tùy chỉnh (FE và BE):
   - Từ ngày ≤ Đến ngày; cho phép bằng nhau; không chọn ngày trong tương lai theo `Asia/Ho_Chi_Minh`.
   - UI hiển thị ngày **DD/MM/YYYY**; query/API vẫn `date_from` / `date_to` dạng **YYYY-MM-DD**.
   - Chỉ áp dụng lọc khi cả hai ngày đã nhập và hợp lệ; không gửi request với khoảng chưa đủ hoặc không hợp lệ.
   - Thông báo ngay dưới nhóm ngày: `"Vui lòng nhập ngày theo định dạng DD/MM/YYYY."` (sai định dạng); `"Từ ngày không được lớn hơn Đến ngày."`; `"Không được chọn ngày trong tương lai."`
10. Quy tắc khoảng giá trị tùy chỉnh (FE và BE):
   - Chỉ số nguyên VND không âm (cho phép 0); không thập phân / ký tự lạ; Giá trị từ ≤ Giá trị đến; gồm cả hai biên.
   - **Cách nhập:** người dùng gõ chữ số (có thể dán chuỗi có dấu chấm nghìn kiểu Việt, ví dụ `1.500.000`); hệ thống bỏ dấu phân cách khi parse; không nhập dấu phẩy thập phân hay ký hiệu `đ` trong ô. Khi blur / đủ số hợp lệ, ô hiển thị lại dạng phân cách nghìn Việt Nam; đơn vị `đ` cố định bên phải ô (không nằm trong giá trị gửi đi).
   - **Placeholder** (cùng cả hai ô Giá trị từ / Giá trị đến): `VD: 500.000` — gợi ý nhập số nguyên VND, có thể có hoặc không có dấu chấm nghìn.
   - UI: label Giá trị từ / Giá trị đến; sau khi nhập hợp lệ hiển thị ví dụ `500.000` + suffix `đ`; giá trị gửi Backend là số nguyên thuần (không dấu, không `đ`).
   - Debounce 300ms trên ô nhập tiền tùy chỉnh (và ô tìm); chỉ gửi khi cả hai ô tiền hợp lệ.
   - Thông báo ngay dưới nhóm tiền: `"Giá trị không được là số âm."`; `"Vui lòng nhập số tiền nguyên hợp lệ."`; `"Giá trị từ không được lớn hơn Giá trị đến."`
11. Đặt lại bộ lọc (chỉ tab danh sách đơn): xóa từ khóa; dropdown Trạng thái / **Thanh toán** / Thời gian / Giá trị về mặc định (Thanh toán = Tất cả thanh toán); xóa `payment_method` / `payment_status` và các query lọc khác; xóa ngày/tiền tùy chỉnh và lỗi; ẩn vùng tùy chỉnh; về trang 1; tải lại danh sách mặc định. Không reset bộ lọc tab hóa đơn.
12. Mỗi lần thay đổi tìm kiếm hoặc bộ lọc **hợp lệ**, hệ thống reset phân trang về trang 1.
13. Nhân viên mở một đơn "Chưa xử lý" và xem chi tiết.
14. Nhân viên bấm "Xác nhận".
15. Trong cùng một transaction, hệ thống khóa đơn, kiểm tra lại đơn vẫn "Chưa xử lý" và nếu là đơn QR thì phải "Đã thanh toán"; sau đó chuyển sang "Đã xác nhận" và lưu lịch sử trạng thái đơn. Tồn kho đã được trừ khi đặt hàng nên không trừ lại khi xác nhận.
16. Đơn chờ Nhân viên bàn giao cho vận chuyển (UC-40); đơn chưa xuất hiện trên Trang giả lập vận chuyển.

## Alternative Flows
- **2a. Không có kết quả:** hệ thống hiển thị danh sách rỗng và thông báo "Không tìm thấy đơn hàng phù hợp".
- **2b. Xóa từ khóa tìm kiếm:** hệ thống bỏ điều kiện tìm; giữ nguyên lọc trạng thái đơn, Thanh toán, thời gian và tổng thanh toán đang chọn; reset phân trang về trang 1.
- **14a. Nhân viên không nhận đơn:** Nhân viên dùng "Hủy đơn" (UC-22), nhập lý do. Không có thao tác "Từ chối" riêng.

## Exceptions
- **E1. Đơn không còn "Chưa xử lý":** khách vừa hủy, hệ thống vừa tự hủy hoặc Nhân viên khác vừa xử lý → từ chối thao tác, báo trạng thái hiện tại.
- **E2. Xác nhận đơn QR chưa thanh toán:** hệ thống không cho xác nhận, báo "Đơn chưa được thanh toán" `[GD]`.
- **E3. Lỗi lưu trạng thái hoặc lịch sử:** rollback toàn bộ thay đổi; đơn vẫn "Chưa xử lý", thông báo xác nhận không thành công.

## Postconditions
- Đơn ở trạng thái "Đã xác nhận", chờ bàn giao vận chuyển (UC-40).
- Lịch sử trạng thái đơn có thêm 1 dòng: "Chưa xử lý → Đã xác nhận", nguồn là Nhân viên, Nhân viên thực hiện, thời điểm.
- Thao tác tìm kiếm, lọc trạng thái đơn, lọc Thanh toán (`payment_method` / `payment_status`), lọc thời gian, lọc tổng thanh toán và phân trang không tự thay đổi trạng thái đơn hay trạng thái thanh toán.

## Acceptance Criteria

### AC-1: Xác nhận đơn COD
Given: đơn COD "Chưa xử lý"
When: Nhân viên bấm "Xác nhận"
Then: đơn chuyển sang "Đã xác nhận"
And: đơn chưa xuất hiện trên Trang giả lập vận chuyển
And: lịch sử trạng thái đơn ghi "Chưa xử lý → Đã xác nhận" kèm Nhân viên thực hiện

### AC-2: Không có nút "Từ chối"
Given: đơn "Chưa xử lý"
When: Nhân viên mở chi tiết đơn
Then: chỉ có nút "Xác nhận" và "Hủy đơn" (UC-22), không có nút "Từ chối"

### AC-3: Không xác nhận đơn QR chưa thanh toán
Given: đơn QR "Chưa xử lý", "Chưa thanh toán"
When: Nhân viên bấm "Xác nhận"
Then: hệ thống từ chối và báo "Đơn chưa được thanh toán"

### AC-4: Xác nhận đơn QR đã thanh toán
Given: đơn QR "Chưa xử lý", "Đã thanh toán" (đã đối soát qua UC-25)
When: Nhân viên bấm "Xác nhận"
Then: đơn chuyển sang "Đã xác nhận"

### AC-5: Đơn đã bị khách hủy
Given: Nhân viên đang mở đơn "Chưa xử lý", khách hủy đơn đó
When: Nhân viên bấm "Xác nhận"
Then: hệ thống từ chối, báo đơn đã ở trạng thái "Đã hủy"

### AC-6: Lọc danh sách theo trạng thái
Given: có 3 đơn "Chưa xử lý" và 2 đơn "Đã xác nhận"
When: Nhân viên lọc "Chưa xử lý"
Then: danh sách chỉ hiển thị 3 đơn "Chưa xử lý"

### AC-7: Không trừ tồn kho lần hai
Given: đơn "Chưa xử lý" đã trừ tồn kho khi đặt hàng
When: Nhân viên xác nhận đơn
Then: đơn chuyển sang "Đã xác nhận" và tồn kho không bị trừ thêm

### AC-8: Xác nhận thất bại phải rollback
Given: đơn "Chưa xử lý"
When: việc lưu trạng thái hoặc lịch sử thất bại
Then: đơn vẫn "Chưa xử lý" và không có lịch sử chuyển sang "Đã xác nhận"

### AC-9: Partial match mã đơn, không phân biệt hoa thường, hỗ trợ `#`
Given: có đơn mã `7K3M9Q2X`
When: Nhân viên nhập từ khóa `  #7k3m  `
Then: danh sách có đơn `7K3M9Q2X`

### AC-10: Tìm theo tên khách hoặc SĐT (OR)
Given: đơn A có tên khách "Nguyễn Văn A" và SĐT `0901234567`; đơn B có tên và SĐT khác
When: Nhân viên tìm `Nguyễn` hoặc `090123`
Then: danh sách có đơn khớp tên hoặc SĐT tương ứng

### AC-11: AND giữa tìm kiếm, trạng thái và thời gian
Given: có nhiều đơn khác trạng thái và ngày tạo
When: Nhân viên lọc "Chưa xử lý", chọn "7 ngày gần đây", rồi tìm một phần mã đơn
Then: danh sách chỉ hiển thị đơn thỏa đồng thời trạng thái, khoảng thời gian và từ khóa


### AC-12: Lọc thời gian theo Asia/Ho_Chi_Minh, gồm cả ngày kết thúc
Given: có đơn tạo trong ngày D theo `Asia/Ho_Chi_Minh`
When: Nhân viên chọn Tùy chỉnh với Từ ngày = Đến ngày = D
Then: đơn tạo trong ngày D nằm trong kết quả

### AC-13: Reset trang 1 khi đổi bộ lọc
Given: Nhân viên đang ở trang 2 của danh sách
When: Nhân viên đổi từ khóa, trạng thái đơn, Thanh toán, khoảng thời gian hoặc khoảng tổng thanh toán
Then: hệ thống hiển thị trang 1 với điều kiện mới

### AC-14: Không có kết quả
Given: không có đơn khớp điều kiện đang chọn
When: hệ thống trả kết quả danh sách
Then: danh sách rỗng và hiện "Không tìm thấy đơn hàng phù hợp"

### AC-15: Sắp xếp mặc định theo created_at giảm dần
Given: có nhiều đơn
When: Nhân viên mở danh sách đơn
Then: đơn có `created_at` mới hơn xuất hiện trước

### AC-16: Không phân biệt dấu tiếng Việt trên tên khách
Given: đơn có tên khách `Nguyễn Thái Thuỳ Dương`
When: Nhân viên tìm `Nguyễn Thái Thùy` hoặc `thuy` hoặc `Dương`
Then: danh sách có đơn đó
And: tìm `Nguyễn Thái` cũng có đơn đó

### AC-17: Lọc theo tổng thanh toán đơn
Given: có đơn tổng 480.000đ, 1.200.000đ và 2.500.000đ (`order_total_price`)
When: Nhân viên chọn khoảng "1.000.000đ đến dưới 2.000.000đ"
Then: danh sách chỉ còn đơn 1.200.000đ
And: lọc dùng `order_total_price`, không tính lại từ giá catalog hiện tại
And: khoảng tùy chỉnh không hợp lệ (âm, min > max) không được gửi yêu cầu lọc

### AC-18: Vùng tùy chỉnh ẩn mặc định và độc lập
Given: Nhân viên mở danh sách đơn với mọi dropdown không phải Tùy chỉnh
When: trang tải
Then: không hiện nhóm nhập ngày và nhóm nhập tiền; hàng bộ lọc chính không bị thu hẹp
When: chọn chỉ Tùy chỉnh thời gian
Then: chỉ hiện nhóm Từ ngày / Đến ngày
When: chọn chỉ Tùy chỉnh giá trị
Then: chỉ hiện nhóm Giá trị từ / Giá trị đến
When: chọn cả hai
Then: hiện đủ hai nhóm dưới hàng chính
When: rời Tùy chỉnh thời gian hoặc giá trị
Then: nhóm tương ứng ẩn, dữ liệu và lỗi tương ứng bị xóa, request không còn mang tham số tùy chỉnh đó

### AC-19: Validation khoảng ngày tùy chỉnh
Given: Thời gian = Tùy chỉnh
When: Từ ngày > Đến ngày
Then: hiện "Từ ngày không được lớn hơn Đến ngày." dưới nhóm ngày và không gửi request lọc
When: chọn ngày sau hôm nay theo `Asia/Ho_Chi_Minh`
Then: hiện "Không được chọn ngày trong tương lai." và không gửi request lọc
And: UI ngày theo DD/MM/YYYY; tham số gửi Backend vẫn YYYY-MM-DD

### AC-20: Validation và hiển thị khoảng giá trị tùy chỉnh
Given: Giá trị đơn hàng = Tùy chỉnh
When: nhập số âm
Then: hiện "Giá trị không được là số âm." và không gửi request
When: nhập thập phân hoặc không phải số nguyên hợp lệ
Then: hiện "Vui lòng nhập số tiền nguyên hợp lệ." và không gửi request
When: Giá trị từ > Giá trị đến
Then: hiện "Giá trị từ không được lớn hơn Giá trị đến." và không gửi request
And: placeholder cả hai ô là `VD: 500.000`; người dùng nhập chữ số (cho phép dán có dấu chấm nghìn); ô hiển thị dạng Việt Nam kèm suffix `đ`; Backend nhận số nguyên thuần
And: debounce 300ms trên ô tiền trước khi gửi khi cặp giá trị hợp lệ

### AC-21: Đặt lại bộ lọc danh sách đơn
Given: Nhân viên đã nhập từ khóa, chọn lọc (kể cả Thanh toán) và/hoặc khoảng tùy chỉnh trên tab danh sách đơn
When: bấm Đặt lại bộ lọc
Then: về mặc định (không từ khóa; Trạng thái / Thanh toán = Tất cả…; ẩn vùng tùy chỉnh; không còn `payment_method`/`payment_status`; trang 1) và tải lại danh sách mặc định
And: không đổi bộ lọc trên tab danh sách hóa đơn

### AC-22: Dropdown Thanh toán — lọc method và/hoặc status
Given: có đơn COD chưa thanh toán, COD đã thanh toán, QR chưa thanh toán, QR đã thanh toán
When: Nhân viên chọn lần lượt từng lựa chọn trong dropdown Thanh toán (9 lựa chọn)
Then: danh sách chỉ còn đơn khớp mapping `payment_method` / `payment_status` tương ứng
And: Backend lọc theo `payment.payment_name` và `order.order_payment_status` trước khi phân trang
And: không tạo/truyền mã ghép kiểu `QR_PAID` vào database

### AC-23: Thanh toán AND với lọc khác; không giữ param cũ
Given: có nhiều đơn khác trạng thái, PTTT và ngày tạo
When: Nhân viên chọn Trạng thái "Chưa xử lý", Thanh toán "QR – Đã thanh toán", Thời gian "7 ngày gần đây"
Then: chỉ hiện đơn thỏa đồng thời cả ba điều kiện
When: đổi Thanh toán từ "QR – Đã thanh toán" sang "Tất cả COD"
Then: request có `payment_method=COD` và **không** còn `payment_status`
And: tab Danh sách hóa đơn không có dropdown Thanh toán kết hợp này

### AC-24: Layout bảng danh sách đơn 8 cột
Given: Nhân viên mở danh sách đơn có dữ liệu
When: xem bảng
Then: đủ 8 cột đúng thứ tự; cột Khách ưu tiên rộng hơn; tên không xuống quá 2 dòng (ellipsis nếu dài hơn); mã đơn, SĐT, số tiền không bị ngắt bất hợp lý
And: ngày đặt tách ngày/giờ hai dòng; badge trạng thái hiển thị đủ; chiều cao dòng tối ưu (padding ~12–16px)
And: bảng có thể cuộn ngang trong container khi hẹp; không ảnh hưởng bảng danh sách hóa đơn

## Dependencies
- **Upstream UC:** UC-19 Đặt hàng thanh toán COD, UC-20 Đặt hàng thanh toán chuyển khoản QR, UC-25 Tự đối soát chuyển khoản qua webhook SePay
- **Downstream UC:** UC-40 Bàn giao đơn cho vận chuyển, UC-22 Hủy đơn hàng, UC-21 Theo dõi đơn hàng
- **External Systems:** —

## Notes
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung): danh sách portal không cache.
- Tìm kiếm, lọc trạng thái đơn, lọc Thanh toán, lọc thời gian, lọc tổng thanh toán và phân trang thực hiện phía Backend.
- Ô tìm kiếm và ô nhập tiền tùy chỉnh sau debounce 300ms gọi Backend bằng HTMX (partial): chỉ cập nhật vùng danh sách + phân trang; không reload toàn trang; giữ focus và vị trí con trỏ trong ô tìm (đã chốt 01/12/2026 theo đề xuất A; bổ sung debounce tiền 01/12/2026).
- Contract query danh sách đơn: `q`, `status`, `payment_method` (`COD`|`QR`, omit = không lọc), `payment_status` (`UNPAID`|`PAID`, omit = không lọc), `preset`, `date_from`/`date_to` (YYYY-MM-DD), `amount_preset`, `amount_from`/`amount_to` (int VND), `page`.

### Quyết định đã chốt
- Trạng thái đơn: Chưa xử lý → Đã xác nhận → Chờ lấy hàng → Đang giao → Giao thành công | Giao không thành công; Đã hủy (đã chốt 15/11/2026, cập nhật 20/11/2026).
- Bỏ thao tác "Từ chối" và trạng thái "Bị từ chối"; từ chối và hủy cùng một logic, Nhân viên dùng "Hủy đơn" (UC-22) (đã chốt 20/11/2026).
- Admin chỉ quản lý tài khoản và gán vai trò cho tài khoản; mọi thao tác vận hành cửa hàng do Nhân viên thực hiện (đã chốt 15/11/2026).
- Xác nhận đơn chỉ chuyển đơn sang "Đã xác nhận"; đơn chỉ lên Trang giả lập vận chuyển khi Nhân viên bấm "Bàn giao vận chuyển" (UC-40) (đã chốt 15/11/2026).
- Mỗi lần đơn đổi trạng thái, hệ thống lưu lịch sử: trạng thái cũ, trạng thái mới, nguồn thay đổi, người đổi (nếu có), thời điểm (theo ERD).
- Danh sách đơn Nhân viên có một ô tìm chung: mã đơn OR tên khách OR SĐT; partial match; không phân biệt hoa thường; trim; bỏ `#` ở đầu mã đơn (đã chốt 01/12/2026).
- Tìm kiếm không phân biệt dấu tiếng Việt (bỏ dấu trước khi khớp), để `Thùy` khớp `Thuỳ` và tương đương khi gõ thiếu/sai vị trí dấu trên tên khách; áp cùng chuẩn hóa cho từ khóa và các trường được tìm (đã chốt 01/12/2026).
- Lọc thời gian: Tất cả thời gian (mặc định), Hôm nay, 7 / 30 / 90 ngày gần đây, Tháng này, Tháng trước, Tùy chỉnh Từ ngày–Đến ngày; dựa trên `created_at`, múi giờ `Asia/Ho_Chi_Minh`, bao gồm toàn bộ ngày kết thúc (đã chốt 01/12/2026).
- Tìm kiếm, lọc trạng thái đơn, lọc Thanh toán (`payment_method` / `payment_status`), lọc thời gian và lọc tổng thanh toán (`order_total_price`) kết hợp AND giữa các nhóm; đổi bất kỳ điều kiện nào thì reset về trang 1; sắp xếp mặc định `created_at` DESC; xử lý phía Backend; empty state: "Không tìm thấy đơn hàng phù hợp" (đã chốt 01/12/2026; bổ sung lọc tổng 01/12/2026; bổ sung Thanh toán 01/12/2026).
- Tìm kiếm danh sách đơn Nhân viên dùng HTMX partial (không full-page reload) để giữ focus ô tìm sau debounce (đã chốt 01/12/2026).
- Bộ lọc tổng thanh toán đơn: Tất cả giá trị (mặc định); Dưới 500.000đ; 500.000đ–dưới 1.000.000đ; 1.000.000đ–dưới 2.000.000đ; 2.000.000đ–dưới 5.000.000đ; Từ 5.000.000đ; Tùy chỉnh Giá trị từ–đến; nguồn `order_total_price` (đã chốt 01/12/2026).
- UI bộ lọc danh sách đơn: hàng chính (Tìm → Trạng thái đơn → Thanh toán → Thời gian → Giá trị → Đặt lại) + vùng tùy chỉnh bên dưới; ẩn/xóa state khi rời Tùy chỉnh; ngày UI DD/MM/YYYY (API YYYY-MM-DD); cấm ngày tương lai; copy lỗi ngày/tiền thống nhất FE/BE; format tiền Việt + `đ` trên input; debounce 300ms ô tiền; Đặt lại chỉ tab đơn (đã chốt 01/12/2026).
- Dropdown Thanh toán: một select UI + optgroup; Backend hai param độc lập; không custom dropdown; không bắt buộc #EAF3D0/check; không áp dụng cho tab hóa đơn (đã chốt 01/12/2026).
- Layout bảng danh sách đơn: 8 cột fixed % mục tiêu; khách 20%; ngày/giờ 2 dòng; ellipsis tên; không áp dụng cho bảng hóa đơn (đã chốt 01/12/2026).

### Giả định [GD]
- UI debounce 300ms trước khi gọi Backend khi nhập ô tìm hoặc ô tiền tùy chỉnh.
- Không cho xác nhận đơn QR khi chưa thanh toán.
- Cách kỹ thuật bỏ dấu (extension `unaccent`, hàm SQL/Python…) do triển khai chọn, miễn AC-16 đạt.
- Cách kỹ thuật hiển thị DD/MM/YYYY (ví dụ dual-input text + `type=date` ẩn, không thư viện date picker mới) do triển khai chọn, miễn AC-19 đạt.
- Mã value nội bộ của `<select>` Thanh toán (trước khi map sang `payment_method`/`payment_status`) do triển khai chọn, miễn mapping AC-22 đúng.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt bộ trạng thái đơn, cộng lại tồn kho và hoàn lượt voucher khi từ chối, phạm vi quyền của Admin
- v3 (2026-11-15): xác nhận đơn không còn tự đưa lên trang giả lập (bàn giao qua UC-40); thêm lưu lịch sử trạng thái đơn (theo ERD); hoàn lượt khuyến mãi theo hóa đơn khi từ chối
- v4 (2026-11-15): bỏ lý do từ chối đơn (không nhập, không lưu) theo data model v1
- v5 (2026-11-20): đổi tên thành "Xác nhận đơn hàng", đổi file thành `UC-23-confirm-order.md`; bỏ thao tác "Từ chối" và trạng thái "Bị từ chối" — Nhân viên dùng "Hủy đơn" (UC-22)
- v6 (2026-11-22): làm rõ transaction xác nhận, không trừ tồn kho lần hai, xử lý đồng thời và rollback khi lưu thất bại; thêm AC-7, AC-8.
- v7 (2026-11-22): kiểm tra trạng thái thanh toán QR trong transaction xác nhận đơn.
- v8 (2026-12-01): bổ sung tìm kiếm (mã đơn / tên / SĐT), lọc thời gian, kết hợp AND với lọc trạng thái, phân trang Backend, AC-9 → AC-15.
- v9 (2026-12-01): ghi chú UX tìm kiếm — HTMX partial, giữ focus ô tìm sau debounce (đề xuất A).
- v10 (2026-12-01): tìm kiếm không phân biệt dấu tiếng Việt; thêm AC-16 (`Thùy` / `Thuỳ`).
- v11 (2026-12-01): thêm lọc tổng thanh toán theo `order_total_price` (preset + tùy chỉnh); AC-17; AND với tìm/trạng thái/thời gian.
- v12 (2026-12-01): UI bộ lọc 2 tầng; clear khi rời Tùy chỉnh; cấm ngày tương lai; DD/MM/YYYY UI; format tiền + debounce ô tiền; copy lỗi; AC-18 → AC-21.
- v12.1 (2026-12-01): làm rõ cách nhập tiền (chữ số / dán có chấm nghìn) và placeholder `VD: 500.000`.
- v13 (2026-12-01): dropdown Thanh toán (9 lựa chọn → `payment_method`/`payment_status`); layout bảng 8 cột; AC-22 → AC-24.
