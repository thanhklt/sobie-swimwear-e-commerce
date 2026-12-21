# UC-30: Quản lý voucher

## Metadata
- **ID:** UC-30
- **Module:** promotion
- **Liên quan tới BR:** BR-004
- **Status:** draft

## Actor
Nhân viên

## Trigger
Nhân viên mở màn hình quản lý voucher để tạo hoặc ngừng một voucher.

## Preconditions
- Nhân viên đã đăng nhập (UC-02).
- Đã có ít nhất một Chiến dịch khuyến mãi (`CD-<4 số>`) chưa kết thúc.

## Main Flow
1. Nhân viên chọn Chiến dịch khuyến mãi chưa kết thúc và chọn "Tạo voucher".
2. Nhân viên nhập mã voucher, phần trăm giảm, giá trị đơn tối thiểu và tổng lượt dùng (số lượng được áp dụng); thời gian hiệu lực kế thừa 100% từ chiến dịch. "Thứ tự trên trang chủ" nhận số nguyên dương hoặc để trống để ẩn.
3. Hệ thống kiểm tra chiến dịch đang mở, dữ liệu hợp lệ và mã chưa tồn tại.
4. Hệ thống hiển thị popup xác nhận tóm tắt voucher: chiến dịch, thời gian chiến dịch, mã, phần trăm giảm, giá trị đơn tối thiểu, tổng lượt dùng và thứ tự trên trang chủ nếu có. Điều kiện áp dụng được cố định sau khi tạo.
5. Nhân viên bấm "Xác nhận".
6. Hệ thống lưu voucher loại CODE gắn vào chiến dịch đã chọn với số lượt đã dùng = 0. Sau khi commit, gửi `DEL catalog:home_vouchers`.
7. Khách nhập mã voucher khi đặt hàng; voucher được xét trong UC-31 khi chiến dịch đang hiệu lực và còn đủ hạn mức ngân sách VND, tạm tính ≥ giá trị đơn tối thiểu và voucher còn lượt.

## Alternative Flows
- **5a. Hủy tại popup xác nhận:** Nhân viên bấm "Hủy" → hệ thống không lưu, quay lại màn hình nhập với dữ liệu đã nhập.
- **1a. Ngừng voucher (kết thúc trước hạn):** Nhân viên chọn một voucher chưa kết thúc và bấm "Ngừng" → voucher chuyển trạng thái tắt, hết hiệu lực ngay, khách nhập mã sẽ bị báo không hợp lệ (UC-31, E1); ngày kết thúc đã chọn khi tạo giữ nguyên; voucher không bật lại được; đơn đã tạo không thay đổi. Sau khi commit, gửi `DEL catalog:home_vouchers`.
- **1b. Xem danh sách voucher:** Nhân viên xem danh sách voucher kèm tổng lượt dùng, số lượt đã dùng và trạng thái: "Sắp diễn ra" (chưa tới ngày bắt đầu), "Đang hiệu lực", "Đã kết thúc" (đã tới ngày kết thúc hoặc đã bị ngừng). Cột "Trang chủ" hiển thị số thứ tự hoặc dấu "—".
- **1c. Lọc theo khoảng thời gian:** Nhân viên chọn "từ ngày" và "đến ngày" → hệ thống chỉ hiển thị các voucher có thời gian hiệu lực giao với khoảng đã chọn (kể cả giao một phần).
- **1d. Đặt hoặc gỡ thứ tự trang chủ:** Nhân viên nhập số nguyên dương rồi lưu, hoặc để trống rồi lưu để gỡ. Thao tác chỉ dành cho voucher CODE và chỉ cập nhật thứ tự hiển thị. Sau khi commit, gửi `DEL catalog:home_vouchers`.
- **7a. Hết hạn:** hết ngày kết thúc đã chọn (múi giờ `Asia/Ho_Chi_Minh`) → voucher tự hết hiệu lực tại mốc 00:00:00 của ngày kế tiếp, chuyển "Đã kết thúc", không cần Nhân viên thao tác.

## Exceptions
- **E1 [GD]. Trùng mã không phân biệt hoa thường:** mã voucher đã tồn tại (không phân biệt hoa thường) → hệ thống báo lỗi, không lưu.
- **E2. Thiếu hoặc sai dữ liệu:** thiếu mã, phần trăm giảm không nằm trong khoảng lớn hơn 0 và nhỏ hơn 100, giá trị đơn tối thiểu âm, tổng lượt dùng ≤ 0, thứ tự trang chủ đã nhập không phải số nguyên dương, hoặc ngày kết thúc không sau ngày bắt đầu → hệ thống báo lỗi theo từng trường, không hiển thị popup xác nhận, không lưu.

## Postconditions
- Voucher được lưu sau khi Nhân viên xác nhận và dùng được cho các đơn tạo trong thời gian hiệu lực, khi còn lượt và đạt giá trị đơn tối thiểu.
- Nhân viên có thể ngừng voucher đang hiệu lực và thay đổi riêng thứ tự hiển thị trang chủ. Voucher đã ngừng không bật lại được.

## Acceptance Criteria

### AC-1: Tạo voucher hợp lệ
Given: Nhân viên đã đăng nhập, mã "SUMMER10" chưa tồn tại
When: Nhân viên tạo voucher "SUMMER10" giảm 10%, giá trị đơn tối thiểu 300.000đ, tổng lượt dùng 100, thời gian hiệu lực bao gồm hiện tại, rồi bấm "Xác nhận" ở popup
Then: voucher được lưu với số lượt đã dùng = 0

### AC-2: Popup xác nhận trước khi lưu
Given: Nhân viên đã nhập đủ dữ liệu hợp lệ cho voucher "SUMMER10"
When: Nhân viên bấm "Lưu"
Then: hệ thống hiển thị popup tóm tắt mã, phần trăm giảm, giá trị đơn tối thiểu, tổng lượt dùng, thời gian hiệu lực và lưu ý voucher không thể sửa
And: voucher chưa được lưu cho tới khi Nhân viên bấm "Xác nhận"

### AC-3: Hủy tại popup xác nhận
Given: popup xác nhận voucher "SUMMER10" đang hiển thị
When: Nhân viên bấm "Hủy"
Then: không có voucher "SUMMER10" nào được tạo

### AC-4 [GD]: Trùng mã không phân biệt hoa thường
Given: voucher "SUMMER10" đã tồn tại
When: Nhân viên tạo voucher mới với mã "summer10"
Then: hệ thống báo lỗi trùng mã
And: không có voucher mới được tạo

### AC-5: Dữ liệu không hợp lệ
Given: Nhân viên ở màn hình tạo voucher
When: Nhân viên lưu với tổng lượt dùng = 0, phần trăm giảm 0%, giá trị đơn tối thiểu âm, hoặc ngày kết thúc trước ngày bắt đầu
Then: hệ thống báo lỗi tại trường tương ứng
And: không hiển thị popup xác nhận và không lưu

### AC-6: Điều kiện của voucher đã tạo được cố định
Given: voucher "SUMMER10" đã được tạo
When: Nhân viên mở danh sách hoặc chi tiết voucher "SUMMER10"
Then: không có thao tác sửa mã, phần trăm giảm, giá trị đơn tối thiểu, tổng lượt dùng hay thời gian
And: "Ngừng" có sẵn nếu voucher chưa kết thúc và "Thứ tự trang chủ" chỉ đổi thứ tự hiển thị

### AC-7: Ngừng voucher
Given: voucher "SUMMER10" đang hiệu lực, đơn D đã được tạo với "SUMMER10"
When: Nhân viên ngừng voucher, sau đó khách nhập "SUMMER10" khi đặt hàng
Then: hệ thống báo voucher không hợp lệ
And: số tiền giảm của đơn D giữ nguyên
And: voucher "SUMMER10" hiển thị "Đã kết thúc", ngày kết thúc vẫn là ngày đã chọn khi tạo
And: voucher "SUMMER10" không có thao tác bật lại

### AC-8: Một khách dùng nhiều lần
Given: voucher "SUMMER10" còn lượt, khách K đã dùng "SUMMER10" ở một đơn trước
When: khách K đặt đơn mới với "SUMMER10" và tạm tính đạt giá trị đơn tối thiểu
Then: voucher vẫn được xét cho đơn mới
And: chỉ tổng lượt dùng bị giới hạn

### AC-9: Lọc theo khoảng thời gian
Given: voucher "A1" hiệu lực 01/11 → 10/11, voucher "B2" hiệu lực 20/11 → 30/11, voucher "C3" hiệu lực 05/12 → 31/12
When: Nhân viên lọc danh sách từ 05/11 đến 25/11
Then: danh sách hiển thị "A1" và "B2"
And: không hiển thị "C3"

### AC-10: Trạng thái hiển thị
Given: hôm nay 20/11; voucher "P1" hiệu lực 25/11 → 30/11, "Q1" hiệu lực 15/11 → 25/11, "R1" hiệu lực 01/11 → 10/11
When: Nhân viên mở danh sách voucher, sau đó khách nhập "P1" khi đặt hàng hôm nay
Then: "P1" hiển thị "Sắp diễn ra", "Q1" hiển thị "Đang hiệu lực", "R1" hiển thị "Đã kết thúc"
And: hệ thống báo "P1" chưa đến thời gian hiệu lực (UC-31 E2)

### AC-11: Hết hiệu lực đúng mốc hết ngày kết thúc
Given: voucher "SUMMER10" có ngày kết thúc 20/11/2026 theo lịch `Asia/Ho_Chi_Minh` (mốc hết hiệu lực = 00:00:00 ngày 21/11/2026 `Asia/Ho_Chi_Minh`, lưu UTC)
When: tại thời điểm ngay trước mốc (23:59:59 ngày 20/11/2026 `Asia/Ho_Chi_Minh`), khách nhập "SUMMER10" với đơn đủ điều kiện
Then: voucher vẫn "Đang hiệu lực" và được xét trong UC-31
When: tại đúng mốc 00:00:00 ngày 21/11/2026 `Asia/Ho_Chi_Minh`, khách nhập "SUMMER10"
Then: voucher hiển thị "Đã kết thúc" và hệ thống báo đã hết hạn (UC-31 E2)

### AC-12: Đặt và gỡ thứ tự voucher trên trang chủ
Given: Nhân viên có một voucher CODE và một khuyến mãi loại khác
When: Nhân viên đặt thứ tự dương rồi lưu ô trống trên voucher, và thử đặt thứ tự cho khuyến mãi loại khác
Then: cột "Trang chủ" của voucher cập nhật thành số đã chọn rồi thành "—", với các điều kiện áp dụng được giữ nguyên
And: yêu cầu đặt thứ tự cho khuyến mãi loại khác bị từ chối

## Dependencies
- **Upstream UC:** UC-02
- **Downstream UC:** UC-31, UC-37
- **External Systems:** không có

## Notes
- Lượt dùng được trừ và hoàn theo quy tắc ở UC-31.
- Voucher trang chủ đọc `catalog:home_vouchers`. Key hết hạn theo mốc bắt đầu/kết thúc gần nhất của voucher có thứ tự, tối thiểu 1 giây và tối đa 1 giờ. Khi đặt hàng dùng hết lượt voucher, xóa key sau commit. Lỗi Redis ghi log và giữ kết quả đã commit.

**Quyết định đã chốt**
- Giảm theo phần trăm; không có mức giảm tối đa; tiền làm tròn `ROUND_HALF_UP` về số nguyên VND (đã chốt 15/11/2026, theo ERD).
- Voucher (loại CODE) có: mã duy nhất, phần trăm giảm, giá trị đơn tối thiểu, tổng lượt dùng (số lượng được áp dụng), số lượt đã dùng, ngày bắt đầu, ngày kết thúc, trạng thái (theo ERD).
- Voucher chỉ giới hạn tổng lượt dùng; không giới hạn số lần mỗi khách (đã chốt 15/11/2026).
- Khi tạo voucher, mã, phần trăm, giá trị đơn tối thiểu, tổng lượt dùng và thời gian được cố định. Nhân viên có thể ngừng voucher hoặc thay đổi riêng thứ tự hiển thị trang chủ (C-Q1, 03/12/2026).
- Hết hiệu lực theo 2 cách: hết ngày kết thúc đã chọn, hoặc Nhân viên ngừng trước hạn; ngừng trước hạn chỉ đổi trạng thái sang tắt, ngày kết thúc giữ nguyên (đã chốt 20/11/2026, data model v2, Q25, Q28).
- Nhân viên chọn ngày bắt đầu / ngày kết thúc theo lịch `Asia/Ho_Chi_Minh`. Ngày bắt đầu có hiệu lực từ 00:00:00 ngày đó; ngày kết thúc áp dụng đến hết ngày đã chọn — hết hiệu lực tại 00:00:00 của ngày kế tiếp (`Asia/Ho_Chi_Minh`). Hệ thống lưu các mốc dạng `timestamptz` UTC; điều kiện hiệu lực: `start <= now < end` (đã chốt 24/11/2026).
- Voucher đã ngừng không bật lại được; muốn áp lại thì tạo voucher mới (đã chốt 20/11/2026, data model v2, Q22).
- Trạng thái hiển thị: Sắp diễn ra, Đang hiệu lực, Đã kết thúc — tính từ trạng thái bật / tắt và ngày bắt đầu / kết thúc, không lưu riêng (đã chốt 20/11/2026, data model v2, Q23c, Q27).
- Khi tạo voucher, hệ thống hiển thị popup xác nhận; chỉ lưu khi Nhân viên bấm xác nhận (đã chốt 15/11/2026).
- Danh sách voucher lọc được theo khoảng thời gian để Nhân viên tra cứu (đã chốt 15/11/2026).
- Lọc theo khoảng thời gian: hiển thị voucher có thời gian hiệu lực giao với khoảng đã chọn, kể cả giao một phần (đã chốt 15/11/2026).
- Mã voucher lưu đúng như Nhân viên nhập (giữ nguyên hoa/thường); chỉ kiểm tra trùng và tra cứu là không phân biệt hoa thường (đã chốt 05/12/2026)

**Giả định [GD]**
- Mã voucher không phân biệt hoa thường (được ràng buộc bởi unique index trên `lower(code_promotion_code)`).

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): giảm theo phần trăm, thêm giá trị đơn tối thiểu, chốt chỉ giới hạn tổng lượt dùng (theo ERD)
- v3 (2026-11-15): bỏ thao tác sửa voucher (chỉ ngừng); thêm popup xác nhận khi tạo
- v4 (2026-11-15): thêm lọc danh sách theo khoảng thời gian (1c, AC-9)
- v5 (2026-11-15): chốt quy tắc lọc theo thời gian (giao khoảng)
- v6 (2026-11-20): theo data model v2 — ngừng trước hạn giữ ngày kết thúc, không bật lại (1a, AC-7); thêm 7a hết hạn; chốt trạng thái Sắp diễn ra / Đang hiệu lực / Đã kết thúc (1b, AC-10)
- v7 (2026-11-23): đồng bộ ràng buộc dữ liệu với data model v2; làm rõ giả định mã voucher không phân biệt hoa thường tại AC/E1; đồng bộ hành vi voucher đã ngừng với UC-31
- v8 (2026-11-24): chốt mốc hết hiệu lực = hết ngày kết thúc theo `Asia/Ho_Chi_Minh` (7a, Quyết định đã chốt); thêm AC-11 nghiệm thu ngay trước và đúng tại mốc
- v9 (2026-12-03): thêm thứ tự trang chủ lúc tạo và thao tác đặt hoặc gỡ sau khi tạo. Làm rõ AC-6 và thêm AC-12.
- v10 (2026-12-03): DEL catalog:home_vouchers sau commit, quy định TTL theo mốc hiệu lực và voucher hết lượt.
- v11 (2026-12-05): chốt lưu mã đúng hoa/thường như Nhân viên nhập, kiểm tra trùng và tra cứu không phân biệt hoa thường.
- v12 (2026-12-19): gắn voucher CODE vào Chiến dịch (`CD-<4 số>`), kế thừa 100% thời gian và kiểm soát thêm hạn mức ngân sách VND của chiến dịch.
