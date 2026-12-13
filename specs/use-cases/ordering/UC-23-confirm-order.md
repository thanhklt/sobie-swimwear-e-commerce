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

Giai đoạn 1 nghiệm thu quy trình xác nhận và bộ lọc với đơn COD. Các yêu cầu riêng về QR được đánh dấu giai đoạn 2.
1. Màn hình "Quản lý đơn hàng" dạng **main–sub** trên cùng một trang: bộ lọc nằm trên cùng, phủ cả hai khung; bên trái (~40%) là danh sách đơn, bên phải (~60%) là chi tiết đơn đang chọn. Màn hình hẹp thì xếp dọc: danh sách trên, chi tiết dưới.
   - **Danh sách:** lấy phía Backend (không tải toàn bộ đơn về Frontend để lọc), mặc định sắp xếp theo `created_at` giảm dần, **10 đơn/trang**, có phân trang và dòng "Hiển thị X–Y / N đơn". Mỗi dòng gồm đúng **5 cột** theo thứ tự: **Mã đơn / Ngày đặt** (mã đơn màu teal, dưới là ngày `DD/MM/YYYY` theo `Asia/Ho_Chi_Minh`); **Khách hàng** (tên trên, SĐT dưới); **Tổng tiền** (căn phải, màu teal, định dạng Việt Nam kèm `đ`); **Trạng thái** (badge trạng thái đơn); **PTTT** (badge COD ở giai đoạn 1, thêm QR CODE ở giai đoạn 2, thống nhất với bộ lọc). Không có cột thao tác trên danh sách.
   - **Chọn đơn:** bấm mã đơn hoặc bấm vào dòng thì dòng được tô nổi bật (nền teal nhạt, vạch lime bên trái) và khung chi tiết bên phải cập nhật ngay, không mở popup; giữ nguyên bộ lọc, trang và vị trí cuộn danh sách. URL ghi đơn đang chọn bằng `selected=<mã đơn>`. Mặc định chọn đơn đầu tiên của trang hiện tại. Mở URL có `selected` (không kèm `page`) thì hệ thống mở đúng trang chứa đơn đó trong danh sách đã lọc. Đổi đơn thì khung chi tiết cuộn về đầu.
   - **Không có kết quả:** hiện "Không tìm thấy đơn hàng phù hợp" và khung chi tiết trống.
   - **Khung chi tiết**, thứ tự từ trên xuống:
     - (A) Đầu: "Chi tiết đơn hàng #MÃ", badge trạng thái đơn, ngày giờ đặt đầy đủ, mã hóa đơn (liên kết sang trang hóa đơn UC-27 với hóa đơn đó được chọn) hoặc "Chưa có"; các nút **Xác nhận** / **Hủy đơn** / **Bàn giao vận chuyển** theo đúng quyền và điều kiện hiện hành.
     - (B) Sản phẩm và tổng tiền: bảng Sản phẩm (ảnh nhỏ, tên, SKU, phân loại) | SL | Đơn giá | Giảm giá | Thành tiền, cột tiền căn phải, không giảm giá thì hiện "—"; dưới bảng là Tạm tính, Giảm giá đơn, Phí vận chuyển và Tổng thanh toán (màu teal). Dùng lại quy tắc tính tiền hiện có, không trừ giảm giá hai lần.
     - (C) Thanh toán: phương thức và badge trạng thái thanh toán riêng.
     - (D) Khách hàng & giao hàng: khách hàng, SĐT, email, người nhận, địa chỉ giao hàng; desktop chia 2 cột.
     - (E) Lịch sử trạng thái dạng timeline dọc, mới nhất ở trên: thời gian, người thực hiện, ghi chú/lý do hủy; bước thường màu teal, Đã hủy / Giao không thành công màu cảnh báo.
   - Sau khi Xác nhận / Hủy / Bàn giao, hệ thống quay lại đúng danh sách đang xem (bộ lọc, trang) và giữ đơn vừa thao tác ở khung chi tiết. Lý do hủy không hợp lệ thì mở lại hộp thoại hủy kèm lỗi, không đổi danh sách đang xem.
   - URL chi tiết cũ `/portal/ordering/orders/{mã}` chuyển hướng sang `/portal/ordering/orders?selected={mã}`; không còn trang chi tiết riêng hay popup chi tiết.
2. Hệ thống cho phép Nhân viên kết hợp đồng thời các nhóm điều kiện theo AND:
   - lọc theo trạng thái đơn;
   - lọc theo phương thức thanh toán (`payment.payment_name`: `COD` ở giai đoạn 1, thêm `QR` ở giai đoạn 2);
   - lọc theo thời gian dựa trên `created_at`, theo múi giờ `Asia/Ho_Chi_Minh`;
   - lọc theo tổng thanh toán đơn (`order_total_price`);
   - tìm kiếm qua một ô chung.
   - **Không** có bộ lọc theo trạng thái thanh toán (`order.order_payment_status`) trên thanh bộ lọc danh sách đơn. Trạng thái thanh toán vẫn hiển thị ở chi tiết đơn. Xác nhận đơn QR thuộc giai đoạn 2.
3. Ô tìm kiếm dùng placeholder `Tìm mã đơn, SĐT, tên khách...`. Hệ thống chuẩn hóa từ khóa rồi khớp:
   - loại bỏ khoảng trắng thừa ở đầu và cuối;
   - không phân biệt chữ hoa / chữ thường;
   - không phân biệt dấu tiếng Việt khi khớp tên khách (và cùng quy tắc chuẩn hóa trên từ khóa): ví dụ `Thùy` khớp `Thuỳ`, `Nguyen` khớp `Nguyễn`; mã đơn và SĐT vẫn khớp chuỗi đã chuẩn hóa tương ứng;
   - partial match;
   - chấp nhận mã đơn có hoặc không có ký tự `#` ở đầu (bỏ `#` trước khi khớp);
   - các trường mã đơn, tên khách hàng và số điện thoại kết hợp bằng OR;
   - UI debounce 300ms rồi gửi yêu cầu tìm `[GD]`.
4. Bộ lọc **Phương thức TT**:
   - Label mặc định trên UI: **PTTT**; mặc định: không lọc (không gửi `payment_method`).
   - Dùng `<select>` native. Giai đoạn 1 nghiệm thu PTTT (tất cả) và **COD**. Giai đoạn 2 bổ sung **QR CODE** (`payment_method=QR`).
   - Query/API: `payment_method` nhận `COD` ở giai đoạn 1 và thêm `QR` ở giai đoạn 2. Tham số này map xuống `payment.payment_name`. Không gửi `payment_status` từ trang danh sách đơn.
   - Không áp dụng bộ lọc phương thức này cho tab Danh sách hóa đơn (UC-27 giữ lọc phương thức riêng).
5. Bộ lọc thời gian gồm: Tất cả thời gian (mặc định), Hôm nay, 7 ngày gần đây, 30 ngày gần đây, 90 ngày gần đây, Tháng này, Tháng trước, và Tùy chỉnh với hai trường Từ ngày / Đến ngày. Khi lọc theo khoảng ngày, bao gồm toàn bộ ngày kết thúc (`created_at`, `Asia/Ho_Chi_Minh`).
6. Bộ lọc tổng thanh toán gồm: Tất cả giá trị (mặc định); Dưới 500.000đ; 500.000đ đến dưới 1.000.000đ; 1.000.000đ đến dưới 2.000.000đ; 2.000.000đ đến dưới 5.000.000đ; Từ 5.000.000đ trở lên; Tùy chỉnh với Giá trị từ / Giá trị đến. Lọc theo `order_total_price` (số nguyên VND trên đơn, không tính lại từ giá catalog hiện tại). Khoảng tùy chỉnh: không âm, min ≤ max, gồm cả hai biên; khoảng không hợp lệ không gửi yêu cầu lọc.
7. Bố cục bộ lọc danh sách đơn (UI portal Nhân viên):
   - **Hàng chính** (ổn định kích thước/vị trí), nằm trên cả hai khung danh sách và chi tiết, thứ tự trái → phải: **ô tìm kiếm**, **Ngày đặt** (lọc thời gian), **Trạng thái**, **PTTT**, **Tổng thanh toán** (lọc giá trị), nút **Đặt lại**. Tìm kiếm, đổi bộ lọc và Đặt lại đều về trang 1.
   - Ô tìm rộng hơn các dropdown để hiện đủ placeholder; các control cùng chiều cao; khoảng cách giữa các control đồng đều; một hàng khi đủ chiều rộng; wrap khi hẹp; không giảm font để ép một hàng; không để khoảng trống tại vị trí bộ lọc đã bỏ; không cắt/tràn khỏi container.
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
11. Đặt lại bộ lọc (chỉ tab danh sách đơn): xóa từ khóa; dropdown Thời gian / Trạng thái / Phương thức TT / Giá trị về mặc định; xóa `payment_method` và các query lọc khác còn lại; **không** dùng / giữ `payment_status` trên trang danh sách đơn; xóa ngày/tiền tùy chỉnh và lỗi; ẩn vùng tùy chỉnh; về trang 1; tải lại danh sách mặc định. Không reset bộ lọc tab hóa đơn.
12. Mỗi lần thay đổi tìm kiếm hoặc bộ lọc **hợp lệ**, hệ thống reset phân trang về trang 1.
13. Nhân viên mở một đơn "Chưa xử lý" và xem chi tiết.
14. Nhân viên bấm "Xác nhận".
15. Trong cùng một transaction, hệ thống khóa đơn, kiểm tra lại đơn vẫn "Chưa xử lý". Ở giai đoạn 2, nếu là đơn QR thì kiểm tra thêm trạng thái "Đã thanh toán". Khi các điều kiện đều đạt, hệ thống chuyển đơn sang "Đã xác nhận" và lưu lịch sử trạng thái đơn. Tồn kho đã được trừ khi đặt hàng nên không trừ lại khi xác nhận.
16. Đơn chờ Nhân viên bàn giao cho vận chuyển (UC-40); đơn chưa xuất hiện trên Trang giả lập vận chuyển.

## Alternative Flows
- **2a. Không có kết quả:** hệ thống hiển thị danh sách rỗng và thông báo "Không tìm thấy đơn hàng phù hợp".
- **2b. Xóa từ khóa tìm kiếm:** hệ thống bỏ điều kiện tìm; giữ nguyên lọc trạng thái đơn, Phương thức TT, thời gian và tổng thanh toán đang chọn; reset phân trang về trang 1.
- **14a. Nhân viên không nhận đơn:** Nhân viên dùng "Hủy đơn" (UC-22), nhập lý do. Không có thao tác "Từ chối" riêng.

## Exceptions
- **E1. Đơn không còn "Chưa xử lý":** khách vừa hủy, hệ thống vừa tự hủy hoặc Nhân viên khác vừa xử lý → từ chối thao tác, báo trạng thái hiện tại.
- **E2. Giai đoạn 2 — xác nhận đơn QR chưa thanh toán:** hệ thống không cho xác nhận, báo "Đơn chưa được thanh toán" `[GD]`.
- **E3. Lỗi lưu trạng thái hoặc lịch sử:** rollback toàn bộ thay đổi; đơn vẫn "Chưa xử lý", thông báo xác nhận không thành công.

## Postconditions
- Đơn ở trạng thái "Đã xác nhận", chờ bàn giao vận chuyển (UC-40).
- Lịch sử trạng thái đơn có thêm 1 dòng: "Chưa xử lý → Đã xác nhận", nguồn là Nhân viên, Nhân viên thực hiện, thời điểm.
- Thao tác tìm kiếm, lọc trạng thái đơn, lọc Phương thức TT (`payment_method`), lọc thời gian, lọc tổng thanh toán và phân trang không tự thay đổi trạng thái đơn hay trạng thái thanh toán.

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

### AC-3: Không xác nhận đơn QR chưa thanh toán (giai đoạn 2)
Given: đơn QR "Chưa xử lý", "Chưa thanh toán"
When: Nhân viên bấm "Xác nhận"
Then: hệ thống từ chối và báo "Đơn chưa được thanh toán"

### AC-4: Xác nhận đơn QR đã thanh toán (giai đoạn 2)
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
When: Nhân viên đổi từ khóa, trạng thái đơn, Phương thức TT, khoảng thời gian hoặc khoảng tổng thanh toán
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
Given: Nhân viên đã nhập từ khóa, chọn lọc (kể cả Phương thức TT) và/hoặc khoảng tùy chỉnh trên tab danh sách đơn
When: bấm Đặt lại bộ lọc
Then: về mặc định (không từ khóa; Thời gian / Trạng thái / Phương thức TT / Giá trị = mặc định; ẩn vùng tùy chỉnh; không còn `payment_method` và các query lọc còn lại; trang 1) và tải lại danh sách mặc định
And: không đổi bộ lọc trên tab danh sách hóa đơn

### AC-22: Dropdown Phương thức TT — lọc COD và QR (giai đoạn 2)
Given: có đơn COD và đơn QR
When: Nhân viên chọn **COD**
Then: danh sách chỉ còn đơn `payment.payment_name = COD`
When: Nhân viên chọn **QR CODE**
Then: danh sách chỉ còn đơn `payment.payment_name = QR`
When: chọn lại Phương thức TT (tất cả)
Then: không gửi `payment_method`; danh sách không lọc theo phương thức
And: Backend lọc theo `payment.payment_name` trước khi phân trang
And: trang danh sách đơn **không** có dropdown lọc theo trạng thái thanh toán và **không** gửi `payment_status`

### AC-23: Phương thức TT AND với lọc khác; bỏ qua payment_status trên URL
Given: có nhiều đơn COD khác trạng thái và ngày tạo
When: Nhân viên chọn Trạng thái "Chưa xử lý", Phương thức TT "COD", Thời gian "7 ngày gần đây"
Then: chỉ hiện đơn thỏa đồng thời cả ba điều kiện
And: ở giai đoạn 2, áp dụng cùng quy tắc khi lọc QR
When: URL còn sót `payment_status=PAID` (bookmark / link cũ)
Then: trang danh sách đơn **bỏ qua** `payment_status`; không lọc theo trạng thái thanh toán
And: tab Danh sách hóa đơn không dùng bộ lọc Phương thức TT của trang đơn hàng

### AC-24: Màn hình main–sub — danh sách 5 cột và chi tiết đơn đang chọn
Given: Nhân viên mở danh sách đơn có dữ liệu
When: xem màn hình "Quản lý đơn hàng"
Then: danh sách bên trái có đúng 5 cột theo thứ tự Mã đơn / Ngày đặt, Khách hàng, Tổng tiền, Trạng thái, PTTT; ngày đặt chỉ hiện `DD/MM/YYYY` dưới mã đơn; SĐT dưới tên khách; tối đa 10 đơn/trang kèm "Hiển thị X–Y / N đơn"
And: đơn đầu trang được chọn sẵn (dòng tô nổi bật) và khung chi tiết bên phải hiện "Chi tiết đơn hàng #MÃ" cùng các nút thao tác hợp lệ
And: bấm dòng/mã đơn khác thì khung chi tiết đổi theo đơn đó mà không mở popup, giữ bộ lọc và trang; mở `/portal/ordering/orders/{mã}` thì chuyển sang `/portal/ordering/orders?selected={mã}`

## Dependencies
- **Upstream UC:** UC-19 Đặt hàng thanh toán COD. Giai đoạn 2: UC-20 Đặt hàng QR và UC-25 Đối soát qua SePay
- **Downstream UC:** UC-40 Bàn giao đơn cho vận chuyển, UC-22 Hủy đơn hàng, UC-21 Theo dõi đơn hàng
- **External Systems:** —

## Notes
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung): danh sách portal không cache.
- Tìm kiếm, lọc trạng thái đơn, lọc Phương thức TT, lọc thời gian, lọc tổng thanh toán và phân trang thực hiện phía Backend.
- Ô tìm kiếm và ô nhập tiền tùy chỉnh sau debounce 300ms gọi Backend bằng HTMX (partial): chỉ cập nhật vùng danh sách + phân trang; không reload toàn trang; giữ focus và vị trí con trỏ trong ô tìm (đã chốt 01/12/2026 theo đề xuất A; bổ sung debounce tiền 01/12/2026).
- Contract query danh sách đơn: `q`, `status`, `payment_method` (`COD` ở giai đoạn 1, thêm `QR` ở giai đoạn 2, bỏ tham số = không lọc), `preset`, `date_from`/`date_to` (YYYY-MM-DD), `amount_preset`, `amount_from`/`amount_to` (int VND), `page`, `selected` (mã đơn đang chọn ở khung chi tiết). Không dùng `payment_status` trên trang danh sách đơn.

### Quyết định đã chốt
- Trạng thái đơn: Chưa xử lý → Đã xác nhận → Chờ lấy hàng → Đang giao → Giao thành công | Giao không thành công; Đã hủy (đã chốt 15/11/2026, cập nhật 20/11/2026).
- Bỏ thao tác "Từ chối" và trạng thái "Bị từ chối"; từ chối và hủy cùng một logic, Nhân viên dùng "Hủy đơn" (UC-22) (đã chốt 20/11/2026).
- Admin chỉ quản lý tài khoản và gán vai trò cho tài khoản; mọi thao tác vận hành cửa hàng do Nhân viên thực hiện (đã chốt 15/11/2026).
- Xác nhận đơn chỉ chuyển đơn sang "Đã xác nhận"; đơn chỉ lên Trang giả lập vận chuyển khi Nhân viên bấm "Bàn giao vận chuyển" (UC-40) (đã chốt 15/11/2026).
- Mỗi lần đơn đổi trạng thái, hệ thống lưu lịch sử: trạng thái cũ, trạng thái mới, nguồn thay đổi, người đổi (nếu có), thời điểm (theo ERD).
- Danh sách đơn Nhân viên có một ô tìm chung: mã đơn OR tên khách OR SĐT; partial match; không phân biệt hoa thường; trim; bỏ `#` ở đầu mã đơn (đã chốt 01/12/2026).
- Tìm kiếm không phân biệt dấu tiếng Việt (bỏ dấu trước khi khớp), để `Thùy` khớp `Thuỳ` và tương đương khi gõ thiếu/sai vị trí dấu trên tên khách; áp cùng chuẩn hóa cho từ khóa và các trường được tìm (đã chốt 01/12/2026).
- Lọc thời gian: Tất cả thời gian (mặc định), Hôm nay, 7 / 30 / 90 ngày gần đây, Tháng này, Tháng trước, Tùy chỉnh Từ ngày–Đến ngày; dựa trên `created_at`, múi giờ `Asia/Ho_Chi_Minh`, bao gồm toàn bộ ngày kết thúc (đã chốt 01/12/2026).
- Tìm kiếm, lọc trạng thái đơn, lọc Phương thức TT (`payment_method`), lọc thời gian và lọc tổng thanh toán (`order_total_price`) kết hợp AND giữa các nhóm; đổi bất kỳ điều kiện nào thì reset về trang 1; sắp xếp mặc định `created_at` DESC; xử lý phía Backend; empty state: "Không tìm thấy đơn hàng phù hợp" (đã chốt 01/12/2026; bổ sung lọc tổng 01/12/2026; bổ sung Phương thức TT 01/12/2026; bỏ lọc trạng thái thanh toán trên thanh bộ lọc 04/12/2026).
- Tìm kiếm danh sách đơn Nhân viên dùng HTMX partial (không full-page reload) để giữ focus ô tìm sau debounce (đã chốt 01/12/2026).
- Bộ lọc tổng thanh toán đơn: Tất cả giá trị (mặc định); Dưới 500.000đ; 500.000đ–dưới 1.000.000đ; 1.000.000đ–dưới 2.000.000đ; 2.000.000đ–dưới 5.000.000đ; Từ 5.000.000đ; Tùy chỉnh Giá trị từ–đến; nguồn `order_total_price` (đã chốt 01/12/2026).
- UI bộ lọc danh sách đơn: hàng chính (Tìm kiếm → Ngày đặt → Trạng thái → PTTT → Tổng thanh toán → Đặt lại; sắp xếp lại 07/12/2026) + vùng tùy chỉnh bên dưới; ẩn/xóa state khi rời Tùy chỉnh; ngày UI DD/MM/YYYY (API YYYY-MM-DD); cấm ngày tương lai; copy lỗi ngày/tiền thống nhất FE/BE; format tiền Việt + `đ` trên input; debounce 300ms ô tiền; Đặt lại chỉ tab đơn (đã chốt 01/12/2026; sắp xếp lại & bỏ Thanh toán 04/12/2026).
- Bỏ dropdown lọc trạng thái thanh toán / dropdown Thanh toán kết hợp trên trang Quản lý đơn hàng; giữ bộ lọc Phương thức TT (đã chốt 04/12/2026). Giai đoạn 1 nghiệm thu COD, giai đoạn 2 nghiệm thu thêm QR.
- ~~Layout bảng danh sách đơn: 8 cột fixed % mục tiêu; khách 20%; ngày/giờ 2 dòng; ellipsis tên; không áp dụng cho bảng hóa đơn (đã chốt 01/12/2026).~~ Thay bằng màn hình main–sub: danh sách 5 cột (Mã đơn / Ngày đặt, Khách hàng, Tổng tiền, Trạng thái, PTTT), 10 đơn/trang, chi tiết đơn đang chọn bên phải; bỏ trang chi tiết riêng và popup, `/portal/ordering/orders/{mã}` chuyển hướng sang `?selected={mã}`; hàng lọc: Tìm kiếm → Ngày đặt → Trạng thái → PTTT → Tổng thanh toán → Đặt lại (đã chốt 07/12/2026).

### Giả định [GD]
- UI debounce 300ms trước khi gọi Backend khi nhập ô tìm hoặc ô tiền tùy chỉnh.
- Giai đoạn 2: không cho xác nhận đơn QR khi chưa thanh toán.
- Cách kỹ thuật bỏ dấu (extension `unaccent`, hàm SQL/Python…) do triển khai chọn, miễn AC-16 đạt.
- Cách kỹ thuật hiển thị DD/MM/YYYY (ví dụ dual-input text + `type=date` ẩn, không thư viện date picker mới) do triển khai chọn, miễn AC-19 đạt.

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
- v14 (2026-12-04): bỏ lọc trạng thái thanh toán / dropdown Thanh toán kết hợp trên thanh bộ lọc; chỉ giữ Phương thức TT (COD, QR CODE); sắp xếp lại hàng chính Thời gian → Trạng thái → Phương thức TT → Giá trị → Tìm kiếm → Đặt lại; cập nhật AC-13, AC-21–AC-23 và contract query (không `payment_status`).
- v15 (2026-12-07): màn hình main–sub (danh sách ~40% | chi tiết ~60%); danh sách 5 cột, 10 đơn/trang, chọn đơn bằng `selected`; bỏ trang chi tiết riêng/popup (URL cũ chuyển hướng); hàng lọc Tìm kiếm → Ngày đặt → Trạng thái → PTTT → Tổng thanh toán → Đặt lại; viết lại Main Flow 1 và AC-24.
- v16 (2026-12-09): nghiệm thu xác nhận và lọc đơn COD ở giai đoạn 1, bổ sung các ca riêng về QR ở giai đoạn 2.
