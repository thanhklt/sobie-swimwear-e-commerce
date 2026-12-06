# UC-09: Xem trang chủ

## Metadata
- **ID:** UC-09
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Khách vãng lai, Khách hàng

## Trigger
Người dùng truy cập địa chỉ gốc của website (`/`).

## Preconditions
- Website đang hoạt động.

## Main Flow
1. Người dùng mở trang chủ website.
2. Hệ thống hiển thị thanh điều hướng (header) gồm logo thương hiệu, menu danh mục sản phẩm (UC-10), ô tìm kiếm (UC-11), liên kết hotline, link Zalo (lấy từ cấu hình cửa hàng), biểu tượng giỏ hàng (UC-18), danh sách yêu thích (UC-38) và khu vực tài khoản người dùng (Khách hàng hiển thị tên tài khoản / Khách vãng lai hiển thị nút Đăng nhập, Đăng ký).
3. Hệ thống tải và hiển thị các khối sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`) và có ít nhất một biến thể Đang bán (`variant_status = ACTIVE`) với giá bán hợp lệ (`variant_sell_price > 0`). Các sản phẩm cha ACTIVE nhưng không còn biến thể ACTIVE nào có giá > 0 sẽ bị tạm ẩn khỏi các khối hiển thị (lọc bỏ trước khi áp dụng giới hạn số lượng sản phẩm của từng khối để bù suất bằng sản phẩm hợp lệ tiếp theo, không đổi trạng thái sản phẩm trong cơ sở dữ liệu) (đã chốt 23/11/2026):
   - **Khối Bán chạy:** Xét tối đa 15 sản phẩm theo hạng của module `reporting`, lọc sản phẩm hợp lệ, xếp còn hàng trước rồi lấy tối đa 4. Trong mỗi nhóm tồn kho giữ hạng theo tổng số lượng bán, chỉ tính đơn chuyển sang "Giao thành công" trong 7 ngày (168 giờ UTC) gần nhất. Nếu bằng số lượng, ưu tiên sản phẩm có đơn giao thành công gần nhất, rồi theo `product_id` tăng dần (đã chốt 29/11/2026).
   - **Khối Hàng mới:** Tối đa 8 sản phẩm hợp lệ, ưu tiên còn hàng. Trong mỗi nhóm tồn kho, xếp theo `product_created_at DESC, product_id ASC`. Chỉ bù bằng sản phẩm hết hàng khi chưa đủ 8.
   - **Khối Bộ sưu tập:** Hiển thị tối đa 5 banner của các bộ sưu tập được Nhân viên chọn (UC-17), theo vị trí trang chủ tăng dần từ 1 đến 5, kể cả bộ sưu tập chưa có sản phẩm. Mỗi banner có ảnh, tên, mô tả nếu có và liên kết tìm kiếm theo tên bộ sưu tập. Từ hai banner trở lên, hiển thị nút trước/sau và chấm vị trí trong khung trượt điều khiển được bằng bàn phím. Khung trượt tự chuyển sang banner kế tiếp sau mỗi 5 giây và quay vòng; tạm dừng khi rê chuột hoặc focus bằng bàn phím vào khung trượt hoặc khi tab bị ẩn; bấm nút trước/sau hoặc chấm thì đếm lại từ đầu; không tự chuyển khi người dùng bật giảm chuyển động (đã chốt 04/12/2026).
   - **Khối Mã giảm giá:** Hiển thị voucher được Nhân viên đặt thứ tự trang chủ, đang bật, còn lượt và thỏa `start <= now < end`. Sắp xếp theo thứ tự tăng dần, dùng `promotion_id` tăng dần nếu bằng nhau. Mỗi mã hiển thị một dòng với phần trăm giảm và giá trị đơn tối thiểu.
4. Mỗi sản phẩm trong các khối hiển thị dưới dạng thẻ sản phẩm gồm:
   - Ảnh đại diện của sản phẩm (ảnh có thứ tự `gallery_order_no = 1` trong gallery; nếu sản phẩm chưa có ảnh thì hiển thị ảnh mặc định placeholder).
   - Tên sản phẩm.
   - Giá bán: Mức giá bán thấp nhất tính từ các biến thể Đang bán (`variant_status = ACTIVE`) có giá hợp lệ (`variant_sell_price > 0`) của sản phẩm (`min(variant_sell_price)`). Tồn kho không tham gia vào điều kiện tính giá bán. Biến thể Ngừng bán (`INACTIVE`) dù có giá rẻ hơn cũng không được tính vào giá thẻ sản phẩm (đã chốt 23/11/2026).
   - Giá sau khuyến mãi theo sản phẩm: Nếu sản phẩm đang có khuyến mãi theo sản phẩm còn hiệu lực (UC-28), hiển thị cả giá gốc và giá sau giảm (tính theo % giảm trên giá thấp nhất nói trên, làm tròn số nguyên VND theo `ROUND_HALF_UP`).
   - Nhãn "Hết hàng": Hiển thị khi không có biến thể Đang bán (`ACTIVE`) có giá > 0 nào còn tồn kho khả dụng > 0 (`variant_quantity > 0` trong `catalog.variant`). Biến thể Ngừng bán (`INACTIVE`) dù còn tồn kho trong kho cũng không được tính vào tồn kho khả dụng để gỡ nhãn Hết hàng. Sản phẩm không tự ẩn khỏi danh sách chỉ vì hết tồn kho (vẫn hiển thị bình thường kèm nhãn "Hết hàng") (đã chốt 23/11/2026).
5. Hệ thống hiển thị chân trang (footer) gồm thông tin hotline, link Zalo và các liên kết thông tin: Giới thiệu, Chính sách, FAQ (UC-13).
6. Người dùng có thể thực hiện một trong các thao tác:
   - Bấm vào một thẻ sản phẩm để xem chi tiết sản phẩm (UC-12).
   - Bấm vào mục trong menu Danh mục hoặc Bộ sưu tập để mở `/api/v1/catalog/search` với `category` hoặc `collection` theo tên đã mã hóa (UC-10).
   - Gửi yêu cầu từ ô tìm kiếm, có thể để trống từ khóa (UC-11).
   - Bấm ô "Đồ bơi nữ", "Đồ bơi nam" hoặc "Đồ bơi trẻ em" để mở trang tìm kiếm với `gender=<tên giới tính>` đã mã hóa và `exclude_accessories=true` (UC-11).
   - Bấm ô "Phụ kiện" để mở trang tìm kiếm với `category=Phụ kiện` đã mã hóa. Menu Phụ kiện cũng dùng đường dẫn đó và thêm `group=<slug>` cho từng nhóm.
   - Bấm "Xem tất cả sản phẩm" ở khối "Bán chạy trong tuần" để xem top 10 sản phẩm hợp lệ, còn hàng trước rồi theo hạng, hoặc ở khối "Khám phá thêm" để xem toàn bộ sản phẩm hợp lệ, còn hàng trước rồi theo thứ tự mới nhất (UC-11).
   - Bấm "Khám phá bộ sưu tập" trên banner để mở trang tìm kiếm với `collection` là tên bộ sưu tập đã mã hóa.
   - Bấm vào hotline để gọi điện hoặc link Zalo để mở liên kết ngoài.

## Alternative Flows
- **3a. Khối rỗng:** Ẩn khối Bán chạy hoặc Khám phá thêm khi không còn sản phẩm hợp lệ. Ẩn khối Bộ sưu tập khi không có bộ sưu tập được chọn. Ẩn khối Mã giảm giá khi không còn voucher đủ điều kiện hiển thị.
- **3b. Khối bán chạy còn từ 1 đến 3 sản phẩm:** Sau khi lọc top 15 của `reporting` theo bước 3, hệ thống hiển thị đúng số sản phẩm hợp lệ còn lại. Danh sách chỉ lấy từ top 15. Nếu còn 0 sản phẩm thì ẩn khối (đã chốt 29/11/2026).
- **3c. Sản phẩm cha ACTIVE không có biến thể ACTIVE có giá > 0:** Sản phẩm bị tạm ẩn khỏi các khối hiển thị (Khám phá thêm, Bán chạy); trạng thái trong DB không thay đổi; hệ thống tự động bù suất bằng sản phẩm hợp lệ tiếp theo để đảm bảo đủ số lượng tối đa của khối (nếu còn sản phẩm hợp lệ) (đã chốt 23/11/2026).
- **4a. Sản phẩm hiển thị nhãn Hết hàng:** Thẻ sản phẩm vẫn hiển thị ảnh, tên, giá bán và nhãn "Hết hàng"; người dùng vẫn có thể bấm vào thẻ để xem chi tiết sản phẩm (UC-12) nhưng không thể đặt hàng (đã chốt 22/11/2026).
- **6a. Người dùng bấm vào danh mục:** Hệ thống mở trang tìm kiếm với `category` theo tên danh mục (UC-10).
- **6b. Người dùng tìm kiếm:** Hệ thống chuyển hướng sang trang kết quả tìm kiếm (UC-11).
- **6c. Người dùng bấm vào thẻ sản phẩm:** Hệ thống chuyển hướng sang trang chi tiết sản phẩm tương ứng (UC-12).
- **6d. Người dùng bấm ô Đồ bơi:** Hệ thống mở trang tìm kiếm với `exclude_accessories=true` và `gender` là tên giới tính Nữ, Nam hoặc Trẻ em tương ứng.
- **6e. Người dùng bấm "Xem tất cả sản phẩm":** Liên kết của khối Bán chạy mở `/api/v1/catalog/search?best_sellers=week`. Liên kết của khối Khám phá thêm mở `/api/v1/catalog/search` không tham số.

## Exceptions
- **E1. Lỗi khi tải dữ liệu sản phẩm:** Hệ thống vẫn hiển thị khung trang chủ (header, footer, menu) và hiển thị thông báo lỗi "Không tải được sản phẩm, vui lòng thử lại" ở vùng nội dung chính.
- **E2. Redis không khả dụng hoặc lỗi kết nối cache:** Hệ thống tự động fallback gọi các service công khai liên quan để truy vấn dữ liệu trực tiếp từ cơ sở dữ liệu, render trang chủ bình thường mà không làm gián đoạn trải nghiệm người dùng (đã chốt 22/11/2026).

## Postconditions
- Trang chủ hiển thị thành công; dữ liệu trên hệ thống không thay đổi.

## Acceptance Criteria

### AC-1: Hiển thị sản phẩm đang bán
Given: có sản phẩm ở trạng thái Đang bán (ACTIVE) có biến thể ACTIVE có giá > 0 và sản phẩm ở trạng thái Ngừng bán (INACTIVE)
When: Khách vãng lai hoặc Khách hàng mở trang chủ
Then: chỉ sản phẩm Đang bán hợp lệ được hiển thị trong các khối
And: mỗi thẻ hiển thị đúng ảnh đại diện (`gallery_order_no = 1`), tên sản phẩm và giá bán

### AC-2: Hiển thị giá khuyến mãi theo sản phẩm
Given: sản phẩm A đang có khuyến mãi theo sản phẩm giảm 10% còn hiệu lực, giá biến thể ACTIVE thấp nhất là 300.000đ
When: người dùng mở trang chủ
Then: thẻ sản phẩm A hiển thị giá gốc 300.000đ và giá sau giảm 270.000đ

### AC-3: Nhãn hết hàng khi mọi biến thể ACTIVE hết tồn kho
Given: sản phẩm B có biến thể size S (`variant_status = ACTIVE`, giá 200.000đ) có tồn kho = 0 (`catalog.variant.variant_quantity`), và không còn biến thể ACTIVE nào khác
When: người dùng mở trang chủ
Then: thẻ sản phẩm B hiển thị nhãn "Hết hàng"
And: người dùng vẫn có thể bấm vào thẻ sản phẩm B để chuyển sang UC-12

### AC-4: Không hiển thị nhãn hết hàng khi còn ít nhất một biến thể ACTIVE còn hàng
Given: sản phẩm C có biến thể Đỏ-M (`ACTIVE`, giá 200.000đ) tồn kho = 0 nhưng biến thể Đỏ-L (`ACTIVE`, giá 220.000đ) tồn kho = 2
When: người dùng mở trang chủ
Then: thẻ sản phẩm C không hiển thị nhãn "Hết hàng"

### AC-5: Hotline và link Zalo
Given: cấu hình cửa hàng có hotline "0901234567" và link Zalo "https://zalo.me/..."
When: người dùng mở trang chủ
Then: hotline và link Zalo hiển thị đúng giá trị cấu hình ở header và footer

### AC-6: Ẩn khối rỗng
Given: không có sản phẩm hợp lệ cho một khối sản phẩm, không có banner bộ sưu tập hoặc không có voucher đủ điều kiện trang chủ
When: người dùng mở trang chủ
Then: từng khối không có dữ liệu tương ứng được ẩn

### AC-7: Lỗi tải dữ liệu sản phẩm
Given: hệ thống gặp lỗi kết nối cơ sở dữ liệu khi lấy danh sách sản phẩm
When: người dùng mở trang chủ
Then: trang vẫn hiển thị khung header, footer và thông báo "Không tải được sản phẩm, vui lòng thử lại", không trả về trang trắng

### AC-8: Khối bán chạy xếp theo tổng số lượng bán trong 168 giờ
Given: trong 168 giờ gần nhất tính từ thời điểm tác vụ tính, có 3 đơn chuyển sang "Giao thành công": đơn 1 mua 5 cái sản phẩm SP-0001 (A), đơn 2 và đơn 3 mỗi đơn mua 1 cái sản phẩm SP-0002 (B); cả A và B đều Đang bán hợp lệ
When: tác vụ tính bán chạy đã chạy ghi cache và người dùng mở trang chủ
Then: khối bán chạy hiển thị A trước B (tổng A = 5, tổng B = 2)

### AC-9: Chỉ tính đơn chuyển sang Giao thành công trong 168 giờ gần nhất (UTC)
Given: sản phẩm C chỉ có một đơn chuyển sang "Giao thành công" cách thời điểm tác vụ tính 170 giờ; sản phẩm D có một đơn đặt cách thời điểm đó 180 giờ nhưng chuyển sang "Giao thành công" cách 2 giờ; cả C và D đều Đang bán hợp lệ
When: tác vụ tính bán chạy đã chạy ghi cache và người dùng mở trang chủ
Then: C không nằm trong khối bán chạy và D được tính vào khối

### AC-10: Tối đa 4 sản phẩm cho khối bán chạy
Given: có 7 sản phẩm Đang bán hợp lệ, đều còn hàng và đều có đơn chuyển sang "Giao thành công" trong 168 giờ gần nhất tính từ thời điểm tác vụ tính
When: tác vụ tính bán chạy đã chạy ghi cache và người dùng mở trang chủ
Then: khối bán chạy hiển thị đúng 4 sản phẩm có tổng số lượng bán lớn nhất

### AC-11: Sản phẩm ngừng bán biến mất ngay khỏi khối bán chạy mà không chờ tác vụ 10 phút
Given: sản phẩm SP-0001 (A) đang nằm trong 4 sản phẩm bán chạy hiển thị trên trang chủ
When: Nhân viên chuyển sản phẩm A sang trạng thái Ngừng bán (UC-14), rồi người dùng tải lại trang chủ ngay sau đó
Then: sản phẩm A không còn xuất hiện trong khối bán chạy
And: hệ thống hiển thị sản phẩm hợp lệ tiếp theo trong top 15 đã cache mà không cần chờ lần chạy tiếp theo của tác vụ định kỳ 10 phút

### AC-12: Trạng thái đơn được tính vào khối bán chạy
Given: trong 168 giờ gần nhất tính từ thời điểm tác vụ tính:
  - Sản phẩm SP-0004 (D) có đơn chuyển sang "Giao thành công"
  - Sản phẩm SP-0005 (E) chỉ có đơn ở trạng thái "Chưa xử lý", "Đã xác nhận", "Chờ lấy hàng" hoặc "Đang giao"
  - Sản phẩm SP-0006 (F) chỉ có đơn ở trạng thái "Đã hủy" hoặc "Giao không thành công"
When: tác vụ tính bán chạy đã chạy ghi cache và người dùng mở trang chủ
Then: số lượng mua của sản phẩm D được tính vào khối bán chạy
And: số lượng mua của sản phẩm E và sản phẩm F không được tính vào khối bán chạy

### AC-13: Tiêu chí phụ khi hòa số lượng bán trong khối bán chạy (Tie-breaker)
**Kịch bản 1: Hòa số lượng bán, khác thời điểm giao thành công gần nhất**
Given: trong 168 giờ gần nhất, sản phẩm SP-0001 (A) và sản phẩm SP-0002 (B) đều có tổng số lượng bán là 4; đơn giao thành công gần nhất của A chuyển trạng thái lúc 10:00 UTC, của B lúc 09:00 UTC cùng ngày
When: tác vụ tính bán chạy đã chạy ghi cache và người dùng mở trang chủ
Then: sản phẩm A được xếp trước sản phẩm B trong khối bán chạy

**Kịch bản 2: Hòa số lượng bán và cùng thời điểm giao thành công gần nhất**
Given: trong 168 giờ gần nhất, sản phẩm SP-0001 và sản phẩm SP-0002 đều có tổng số lượng bán là 3; đơn giao thành công gần nhất của cả hai sản phẩm chuyển trạng thái cùng lúc 10:00 UTC (nằm trong cùng một đơn hàng)
When: tác vụ tính bán chạy đã chạy ghi cache và người dùng mở trang chủ
Then: sản phẩm SP-0001 được xếp trước sản phẩm SP-0002 do có mã `product_id` nhỏ hơn

### AC-14: Khối bán chạy hiển thị số lượng thực tế khi còn từ 1 đến 3 sản phẩm
Given: trong 168 giờ gần nhất, sau khi tác vụ chạy và hệ thống lọc bỏ sản phẩm không hợp lệ từ top 15, chỉ còn 3 sản phẩm hợp lệ
When: người dùng mở trang chủ
Then: khối bán chạy hiển thị đúng 3 sản phẩm đó, không báo lỗi và không hiển thị ô trống

### AC-15: Khối Hàng mới ưu tiên còn hàng trước khi lấy tối đa 8
Given: có 10 sản phẩm Đang bán hợp lệ, gồm 7 sản phẩm còn hàng và 3 sản phẩm hết hàng tạo mới hơn
When: người dùng mở trang chủ
Then: khối Hàng mới hiển thị 7 sản phẩm còn hàng theo thời điểm tạo giảm dần rồi đến sản phẩm hết hàng mới nhất

### AC-16: Hiển thị tối đa 5 banner theo vị trí trang chủ
Given: có 6 bộ sưu tập có ảnh, trong đó Hè 2026 ở vị trí 1, Demo ở vị trí 2, ba bộ khác ở vị trí 3–5 và một bộ không được chọn
When: người dùng mở trang chủ
Then: hệ thống hiển thị đúng 5 banner theo vị trí tăng dần, có nút trước/sau và chấm vị trí
And: mỗi nút "Khám phá bộ sưu tập" dẫn tới trang tìm kiếm với tên bộ sưu tập đã mã hóa

### AC-17: Thẻ sản phẩm hiển thị giá bán thấp nhất từ các biến thể ACTIVE có giá > 0
Given: sản phẩm A có các biến thể `variant_status = ACTIVE`: size S giá 250.000đ, size M giá 280.000đ, size L giá 300.000đ
When: người dùng xem thẻ sản phẩm A trên trang chủ
Then: thẻ sản phẩm A hiển thị giá bán là 250.000đ

### AC-18: Hiển thị ảnh mặc định khi sản phẩm chưa có ảnh
Given: sản phẩm SP-0007 ở trạng thái Đang bán hợp lệ nhưng chưa có bản ghi ảnh nào trong `catalog.gallery`
When: người dùng mở trang chủ
Then: thẻ sản phẩm SP-0007 hiển thị ảnh mặc định (placeholder), không bị lỗi vỡ giao diện

### AC-19: Fallback khi Redis mất dữ liệu hoặc lỗi kết nối cache
Given: dữ liệu Redis của khối bán chạy hoặc các key `catalog:products`, `catalog:taxa`, `catalog:home_vouchers` thiếu, hỏng hoặc Redis lỗi
When: người dùng truy cập trang chủ
Then: hệ thống trả HTTP 200, dùng dữ liệu đọc từ DB cho phần bị lỗi và ghi log cảnh báo khi Redis lỗi
And: với ba key catalog, nếu cache miss thì thử ghi lại key với TTL tương ứng và trả chính dữ liệu vừa đọc

### AC-20: Điều hướng xem sản phẩm theo danh mục
Given: người dùng đang ở trang chủ, thanh điều hướng menu có danh mục "Bikini"
When: người dùng bấm vào danh mục "Bikini"
Then: hệ thống mở `/api/v1/catalog/search?category=Bikini` và hiển thị sản phẩm hợp lệ của danh mục "Bikini" (UC-10)

### AC-21: Điều hướng tìm kiếm sản phẩm
Given: người dùng đang ở trang chủ, nhập từ khóa "áo bơi tay dài" vào ô tìm kiếm và xác nhận tìm kiếm
When: hệ thống xử lý tìm kiếm
Then: hệ thống chuyển hướng người dùng sang trang kết quả tìm kiếm với từ khóa "áo bơi tay dài" (UC-11)

### AC-22: Điều hướng xem chi tiết sản phẩm
Given: thẻ sản phẩm SP-0001 hiển thị trong một khối trên trang chủ
When: người dùng bấm vào thẻ sản phẩm SP-0001
Then: hệ thống chuyển hướng người dùng sang trang chi tiết sản phẩm của SP-0001 (UC-12)

### AC-23: Phân biệt biến thể INACTIVE còn tồn kho và biến thể ACTIVE hết tồn kho
Given: sản phẩm SP-0010 có:
  - Biến thể size S ở trạng thái Ngừng bán (`variant_status = INACTIVE`), giá 100.000đ, tồn kho khả dụng = 5 (`variant_quantity`)
  - Biến thể size M ở trạng thái Đang bán (`variant_status = ACTIVE`), giá 200.000đ, tồn kho khả dụng = 0 (`variant_quantity`)
  - Không còn biến thể nào khác
When: người dùng mở trang chủ
Then: thẻ sản phẩm SP-0010 hiển thị giá bán là 200.000đ (không lấy giá 100.000đ của biến thể INACTIVE)
And: thẻ sản phẩm SP-0010 hiển thị nhãn "Hết hàng" (không tính 5 tồn kho của biến thể INACTIVE để gỡ nhãn Hết hàng)

### AC-24: Tạm ẩn sản phẩm cha ACTIVE không còn biến thể ACTIVE có giá > 0 và bù suất hiển thị
**Kịch bản 1: Bù suất trong khối Hàng mới (giới hạn 8 sản phẩm)**
Given: hệ thống có đúng 9 sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`) với thời điểm tạo mới nhất giảm dần từ SP-0001 đến SP-0009; trong đó sản phẩm mới nhất SP-0001 không có biến thể hợp lệ nào (toàn bộ biến thể ở trạng thái `INACTIVE` hoặc không có giá bán > 0), còn 8 sản phẩm SP-0002 đến SP-0009 đều có ít nhất một biến thể `ACTIVE` có giá > 0
When: người dùng mở trang chủ
Then: sản phẩm SP-0001 bị tạm ẩn khỏi khối "Hàng mới" mà không bị thay đổi trạng thái trong cơ sở dữ liệu (`product_status` của SP-0001 trong DB vẫn là `ACTIVE`)
And: khối "Hàng mới" hiển thị đủ đúng 8 thẻ sản phẩm hợp lệ gồm SP-0002 đến SP-0009 (SP-0001 bị ẩn không chiếm suất của các sản phẩm hợp lệ)

**Kịch bản 2: Banner khi sản phẩm thuộc bộ sưu tập không còn hợp lệ**
Given: Hè 2026 được chọn lên trang chủ và mọi sản phẩm của bộ sưu tập đều mất biến thể hợp lệ
When: người dùng mở trang chủ
Then: banner Hè 2026 vẫn hiển thị và dẫn tới trang tìm kiếm theo tên bộ sưu tập

### AC-25: Kiểm tra trạng thái hiện hành từ Database khi render khối Bán chạy và giới hạn Top 15
**Kịch bản 1: Loại bỏ sản phẩm không hợp lệ trong top 15, bù bằng ranks tiếp theo**
Given: tác vụ reporting đã ghi nhận danh sách top 15 bán chạy vào Redis theo thứ tự xếp hạng từ rank 1 đến rank 15 (sản phẩm R1 đến R15); sau đó sản phẩm ở rank 1 (R1) bị Nhân viên chuyển sang Ngừng bán (`product_status = INACTIVE`) hoặc toàn bộ biến thể bị chuyển sang `INACTIVE`, còn 14 sản phẩm từ rank 2 đến rank 15 (R2 đến R15) đều Đang bán hợp lệ và còn hàng
When: người dùng mở trang chủ (kể cả khi việc xóa key `catalog:products` ở Redis gặp sự cố hoặc chưa hoàn tất)
Then: khi render trang chủ, module `catalog` kiểm tra trực tiếp trạng thái hiện hành từ cơ sở dữ liệu, loại bỏ ngay sản phẩm R1 khỏi danh sách hiển thị
And: khối Bán chạy hiển thị đúng 4 sản phẩm hợp lệ tiếp theo, từ hạng 2 đến hạng 5 (R2 đến R5)

**Kịch bản 2: Toàn bộ top 15 bị loại bỏ và có sản phẩm hợp lệ ở rank 16 trong Database**
Given: tác vụ reporting đã ghi nhận top 15 sản phẩm bán chạy vào Redis (R1 đến R15); trong cơ sở dữ liệu có sản phẩm R16 xếp hạng 16 về số lượng bán và đang ở trạng thái Đang bán hợp lệ; tại thời điểm render trang chủ, toàn bộ 15 sản phẩm trong top 15 đã cache (R1 đến R15) đều bị Ngừng bán hoặc không còn biến thể hợp lệ
When: người dùng mở trang chủ
Then: hệ thống lọc bỏ toàn bộ 15 sản phẩm không hợp lệ trong top 15 và ẩn hoàn toàn khối Bán chạy khỏi trang chủ
And: hệ thống tuyệt đối không truy vấn lấy thêm sản phẩm ngoài top 15 (sản phẩm rank 16 không được đưa vào khối Bán chạy)

### AC-26: Bộ sưu tập không được chọn không hiển thị banner
Given: cả Hè 2026 và Demo có ảnh. Hè 2026 được chọn nhưng chưa có sản phẩm, Demo không được chọn và có sản phẩm hợp lệ
When: người dùng mở trang chủ
Then: chỉ hiển thị banner Hè 2026, có liên kết tìm kiếm theo tên đã mã hóa và không có nút điều khiển khung trượt
And: nếu bỏ chọn Hè 2026, khối Bộ sưu tập được ẩn

### AC-27: Hiển thị voucher được chọn theo thứ tự
Given: các voucher đã được đặt thứ tự, gồm hai voucher cùng thứ tự có mã chương trình khác nhau, một voucher hết hạn, một voucher hết lượt và một voucher đã ngừng
When: người dùng mở trang chủ
Then: chỉ voucher đang hiệu lực và còn lượt được hiển thị, theo thứ tự tăng dần rồi `promotion_id` tăng dần
And: hiển thị phần trăm đã bỏ số 0 thừa và dùng dấu phẩy thập phân

### AC-28: Xem tất cả sản phẩm bán chạy trong tuần
Given: khối Bán chạy trong tuần đang hiển thị
When: người dùng bấm "Xem tất cả sản phẩm" của khối
Then: hệ thống mở `/api/v1/catalog/search?best_sellers=week` theo UC-11

### AC-29: Khối Bán chạy ưu tiên còn hàng trước khi chọn 4 trong top 15
Given: các sản phẩm hợp lệ hạng 1, 3, 4, 5, 6 hết hàng và hạng 2, 7, 15 còn hàng, chỉ các hạng đó có sản phẩm hợp lệ trong top 15
When: người dùng mở trang chủ
Then: khối Bán chạy hiển thị lần lượt hạng 2, 7, 15 và 1

## Dependencies
- **Upstream Services & UC:**
  - Module `catalog` (UC-14, UC-15, UC-16, UC-17): Cung cấp thông tin sản phẩm (Đang bán/Ngừng bán), danh sách biến thể (`variant_status = ACTIVE`), giá bán theo size (`variant_sell_price > 0`), tồn kho biến thể (`variant_quantity`, xác định nhãn "Hết hàng"; cập nhật bởi UC-19/20/22/24/34/35 qua facade catalog), danh mục, bộ sưu tập và bộ ảnh gallery.
  - Module `reporting` (Service tổng hợp bán chạy): Cung cấp tác vụ định kỳ 10 phút tính top 15 sản phẩm bán chạy trong 168 giờ gần nhất và ghi vào Redis (phân biệt với UC-37 Xem dashboard vốn tính theo kỳ báo cáo và chỉ tính đơn giao thành công).
  - Module `promotion` (Service khuyến mãi, UC-28): Cung cấp thông tin khuyến mãi đang hiệu lực theo sản phẩm.
  - Module `ordering` (UC-19, UC-20, UC-22): Nguồn dữ liệu đơn hàng và trạng thái đơn phục vụ tác vụ tính bán chạy của module `reporting`.
  - Module `shipping` (UC-36): Cung cấp trạng thái giao hàng phục vụ loại trừ đơn giao không thành công cho tác vụ của module `reporting`.
- **Downstream UC:**
  - UC-10 Xem sản phẩm theo danh mục
  - UC-11 Tìm kiếm sản phẩm
  - UC-12 Xem chi tiết sản phẩm
  - UC-13 Xem trang giới thiệu, chính sách, FAQ
  - UC-18 Quản lý giỏ hàng
  - UC-38 Quản lý danh sách yêu thích
- **External Systems:**
  - Redis: Lưu danh sách top 15 sản phẩm bán chạy (TTL 30 phút).

## Notes
- Cache Lượt D (dev đổi 03/12/2026): Khám phá thêm lấy 8 sản phẩm mới nhất từ `catalog:products`, banner từ `catalog:taxa`, voucher từ `catalog:home_vouchers`. Trên cache miss, tải PostgreSQL, thử ghi lại key kèm TTL và dùng chính dữ liệu vừa tải. HTML render mỗi request và trả `Cache-Control: private, no-cache`, không có `ETag`.
- Khối bán chạy theo BR-002 Constraints (cập nhật 29/11/2026):
  - Tác vụ nền chạy mỗi 10 phút thuộc module `reporting` tính top 15 sản phẩm theo tổng số lượng bán (cộng dồn mọi biến thể). Chỉ tính đơn chuyển sang "Giao thành công" trong 168 giờ tính lùi từ thời điểm tác vụ tính (UTC). Ghi vào Redis (TTL 30 phút, chỉ lưu `product_id` và số lượng bán).
  - Khi bằng số lượng bán, ưu tiên sản phẩm có đơn giao thành công gần nhất. Nếu vẫn bằng nhau, sắp theo `product_id` tăng dần.
  - Khi render trang chủ, module `catalog` đọc top 15 từ Redis. Module `catalog` kiểm tra trạng thái sản phẩm cha (`product_status = ACTIVE`) và tập biến thể hợp lệ (`variant_status = ACTIVE`, `variant_sell_price > 0`) hiện hành trực tiếp từ cơ sở dữ liệu. Nhờ đó, việc loại bỏ sản phẩm không hợp lệ diễn ra ngay lập tức tại thời điểm render mà không phụ thuộc vào việc xóa key `catalog:products` ở Redis có thành công hay không (đã chốt 23/11/2026).
  - `catalog` gọi service công khai của module `promotion` để lấy giá khuyến mãi theo sản phẩm, và kết hợp thông tin sản phẩm trong module `catalog` (tên, ảnh, giá theo size, tồn kho biến thể `variant_quantity`). Hệ thống lọc bỏ các sản phẩm Ngừng bán (INACTIVE) hoặc không còn biến thể ACTIVE có giá > 0 rồi lấy tối đa 4 sản phẩm hợp lệ đầu tiên trong top 15. Nếu còn 1–3 sản phẩm thì hiển thị số còn lại. Nếu còn 0 sản phẩm thì ẩn khối.
  - Xử lý fallback: Nếu Redis trống, dữ liệu cache không hợp lệ hoặc gặp sự cố kết nối, `catalog` gọi service công khai của module `reporting` để tính toán danh sách bán chạy trực tiếp từ Database, gọi service công khai của `promotion` tương ứng; tồn kho đọc từ `catalog.variant` trong module catalog. Tuyệt đối không đọc trực tiếp bảng cơ sở dữ liệu của module khác.
  - Nhánh dự phòng của khối Bán chạy chỉ đọc DB. Tác vụ định kỳ ghi key xếp hạng.
- Trang chủ lấy tối đa 4 sản phẩm từ top 15 của 168 giờ gần nhất. Dashboard (UC-37) lấy top 10 theo kỳ báo cáo (tháng hoặc khoảng ngày chọn). Cả hai dùng thời điểm đơn chuyển sang "Giao thành công".
- Tập biến thể và hiển thị thẻ sản phẩm (đã chốt 23/11/2026):
  - Sản phẩm cha ở trạng thái `ACTIVE` nhưng không còn biến thể `ACTIVE` nào có giá > 0 sẽ bị tạm ẩn khỏi các khối danh sách trên trang chủ; trạng thái sản phẩm trong DB không đổi; lọc trước khi giới hạn số lượng (8 cho Khám phá thêm, 4 cho Bán chạy) để bù suất bằng sản phẩm hợp lệ tiếp theo.
  - Sản phẩm không tự ẩn chỉ vì mọi biến thể hết tồn kho (vẫn hiển thị bình thường kèm nhãn "Hết hàng").
  - Giá bán hiển thị trên thẻ là mức giá thấp nhất tính từ các biến thể `ACTIVE` có giá hợp lệ (`variant_sell_price > 0`). Tồn kho không tham gia điều kiện tính giá. Biến thể `INACTIVE` dù có giá rẻ hơn cũng không được tính vào giá thẻ.
  - Khuyến mãi theo sản phẩm tính trên giá thấp nhất này: `min_price * (100 - promotion_discount_percent) / 100`, làm tròn theo `ROUND_HALF_UP` thành số nguyên VND.
  - Ảnh đại diện lấy ảnh có `gallery_order_no = 1` trong `catalog.gallery`; nếu sản phẩm chưa có ảnh thì hiển thị ảnh mặc định (placeholder). Giữ nguyên cách hiển thị giá / ảnh đã chốt tại UC-09, không tự thêm định dạng thẻ mới.
  - Nhãn "Hết hàng" hiển thị khi không có biến thể `ACTIVE` có giá > 0 nào còn tồn kho khả dụng > 0 (`variant_quantity > 0`). Biến thể `INACTIVE` dù còn tồn kho trong kho cũng không được tính vào tồn kho khả dụng để gỡ nhãn Hết hàng.
- Out of Scope (BR-GIAIDOAN1): Mega menu, thanh thông báo chạy.
- Thẻ Bán chạy và Khám phá thêm có khung thêm nhanh theo UC-18 1a.

### Quyết định đã chốt
- Khối Bán chạy tính theo tổng số lượng bán của mỗi sản phẩm. Chỉ tính đơn chuyển sang "Giao thành công" trong 168 giờ gần nhất (UTC) theo thời điểm chuyển trạng thái. Khi bằng số lượng, ưu tiên sản phẩm có đơn giao thành công gần nhất, rồi `product_id` tăng dần (đã chốt 29/11/2026).
- Ranh giới module Bán chạy: Tác vụ định kỳ 10 phút thuộc `reporting` ghi top 15 vào Redis. `catalog` kiểm tra trực tiếp trạng thái hiện hành rồi lấy tối đa 4 sản phẩm hợp lệ đầu tiên trong top 15. Còn 1–3 sản phẩm thì hiển thị số còn lại, còn 0 thì ẩn khối. Redis lỗi thì fallback qua Database (cập nhật 29/11/2026).
- Khối Hàng mới lấy tối đa 8 sản phẩm sau khi ưu tiên còn hàng; khối Bán chạy lấy tối đa 4 trong top 15 sau khi ưu tiên còn hàng (06/12/2026).
- Khối Bộ sưu tập hiển thị tối đa 5 bộ do Nhân viên chọn, theo vị trí đã lưu, độc lập với trạng thái và số lượng sản phẩm (06/12/2026, thay quyết định C-Q2 ngày 03/12/2026).
- Khối Mã giảm giá: chọn theo thứ tự trang chủ do Nhân viên quản lý theo UC-30 (D10, 03/12/2026).
- Tập biến thể tính giá thẻ và tồn kho: Giá thẻ chỉ tính min từ các biến thể `ACTIVE` có `variant_sell_price > 0`; tồn kho không tham gia điều kiện tính giá; biến thể `INACTIVE` rẻ hơn không được tính. Nhãn "Hết hàng" hiển thị khi không có biến thể `ACTIVE` có giá > 0 nào còn tồn kho khả dụng > 0; biến thể `INACTIVE` còn tồn kho không được tính (đã chốt 23/11/2026 theo UC-10-Q9/Q10).
- Tạm ẩn sản phẩm cha: Sản phẩm cha `ACTIVE` không còn biến thể `ACTIVE` có giá > 0 thì tạm ẩn khỏi các khối trang chủ, không đổi trạng thái DB; lọc trước khi áp giới hạn số lượng để bù suất bằng sản phẩm hợp lệ tiếp theo; không tự ẩn khi hết tồn kho (đã chốt 23/11/2026 theo UC-10-Q11 & UC-14-Q10).
- Quy chuẩn thẻ sản phẩm: Giá sau khuyến mãi làm tròn VND nguyên (`ROUND_HALF_UP`); ảnh đại diện lấy `gallery_order_no = 1` hoặc placeholder (đã chốt 22/11/2026).

### Giả định [GD]
*(Không còn giả định chưa được giải quyết; toàn bộ giả định đã được developer phê duyệt và chuyển thành Quyết định đã chốt).*

## History
- v1 (2026-11-15): initial
- v2 (2026-11-21): theo BR-GIAIDOAN1 v20 — thêm khối bán chạy (bước 2, AC-7 → AC-11); ghi chiến lược cache
- v3 (2026-11-21): theo BR-GIAIDOAN1 v22 — HTML trang chủ không còn `public, max-age=60`; trả `private, no-cache` + `ETag`, chỉ cache dữ liệu ở Redis (Notes)
- v4 (2026-11-21): theo BR-GIAIDOAN1 v23 — bỏ `ETag` (Notes)
- v5 (2026-11-22): chốt toàn bộ giả định UC-09-Q1 → UC-09-Q4: quy cách khối Hàng mới (8 SP), khối Bộ sưu tập (4 SP/BST), tie-breaker và trạng thái đơn tính bán chạy (loại hủy và giao không thành công), ranh giới reporting/catalog, fallback Redis, quy cách thẻ giá min và ảnh đại diện, bổ sung AC-12 → AC-18.
- v6 (2026-11-22): rà soát theo chỉ đạo coordinator: tinh chỉnh Dependencies tách khỏi UC-37, làm rõ ranh giới gọi service công khai (reporting/promotion/inventory) trong Notes fallback, bổ sung kịch bản tie-breaker theo product_id (AC-13), chuẩn hóa điều kiện 168 giờ UTC & đọc sau khi cache ở các AC bán chạy, bổ sung AC-18 (ảnh placeholder), AC-20 → AC-22 (điều hướng).
- v7 (2026-11-23): đồng bộ theo quyết định developer duyệt tại Codex (UC-10-Q9/Q10/Q11 & UC-14-Q10): chuẩn hóa tập biến thể tính giá thẻ (ACTIVE, giá > 0), điều kiện nhãn Hết hàng (ACTIVE có giá > 0 và tồn kho > 0), quy tắc tạm ẩn sản phẩm cha không còn biến thể hợp lệ và bù suất trước khi giới hạn, kiểm tra trạng thái hiện hành từ DB cho top 15 bán chạy không phụ thuộc version cache, bổ sung AC-23 → AC-25 (tổng cộng 25 AC).
- v8 (2026-11-29): khối Bán chạy lấy tối đa 4 sản phẩm hợp lệ trong top 15 và chỉ tính đơn chuyển sang "Giao thành công" trong 168 giờ gần nhất. Cập nhật tiêu chí phụ và AC tương ứng.
- v9 (2026-11-30): cập nhật điều hướng các ô Đồ bơi theo giới tính và loại Phụ kiện. Hai liên kết "Xem tất cả sản phẩm" mở trang tìm kiếm với sắp xếp mặc định Mới nhất (dev chốt).
- v10 (2026-12-03): cập nhật liên kết danh mục, bộ sưu tập, giới tính và phụ kiện sang trang tìm kiếm với tên đã mã hóa.
- v11 (2026-12-03): lấy dữ liệu sản phẩm, banner và voucher thực theo Lượt C. Cập nhật AC-6, AC-16, AC-24 và thêm AC-26–28.
- v12 (2026-12-06): ưu tiên còn hàng trong Hàng mới và Bán chạy, lấy tối đa 5 banner theo vị trí Nhân viên chọn. Cập nhật AC-10, AC-15, AC-16, AC-24–26 và thêm AC-29.
- v12 (2026-12-03): đồng bộ cache Khám phá thêm, banner và voucher trang chủ với Lượt D. Cập nhật AC-19.
- v13 (2026-12-03): đưa thêm nhanh từ thẻ trang chủ vào phạm vi theo UC-18 1a (Lượt E).
- v14 (2026-12-04): khung trượt bộ sưu tập tự chuyển sau 5 giây (Lượt I).
- v15 (2026-12-06): tồn kho đọc từ `catalog.variant.variant_quantity` ngay trong module catalog, bỏ `inventory.stock` và lời gọi service inventory (Main Flow nhãn Hết hàng, AC liên quan, Dependencies, Notes).
