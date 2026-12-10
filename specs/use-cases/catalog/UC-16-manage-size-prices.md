# UC-16: Quản lý giá bán theo size

## Metadata
- **ID:** UC-16
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Nhân viên

## Trigger
Nhân viên mở khung "Biến thể và giá theo size" để sửa giá hoặc đặt giá cho biến thể cũ chưa có giá.

## Preconditions
- Nhân viên đã đăng nhập vào portal quản trị (UC-02).
- Sản phẩm đã tồn tại (UC-14).
- Sản phẩm đã có biến thể cần sửa giá hoặc đặt giá lần đầu nếu dữ liệu cũ còn `NULL`. Biến thể tạo mới trong UC-14 và UC-15 luôn có giá.

## Main Flow
Nhân viên có thể sửa giá đã lưu và đặt giá lần đầu cho biến thể cũ còn `NULL` trong khung "Biến thể và giá theo size" của UC-15. Cả hai thao tác áp dụng khi sản phẩm Đang bán hoặc Ngừng bán, kể cả sau xác nhận nhập kho. Giá bán được quản lý độc lập với đơn giá trên phiếu nhập và giá vốn bình quân.

1. Trong khung "Biến thể và giá theo size", hệ thống hiển thị ô giá bán hiện tại (số nguyên VND) bên cạnh mỗi size đã có biến thể.
2. Nhân viên nhập hoặc chỉnh sửa giá bán, sau đó bấm "Lưu biến thể" (`POST /products/{product_key}/variants`). Có thể lưu riêng thay đổi giá hoặc lưu cùng các size mới đã tick theo UC-15.
3. Hệ thống kiểm tra dữ liệu giá của tất cả các size được sửa: mỗi giá bán phải là số nguyên VND lớn hơn 0 và không vượt giới hạn lưu trữ kiểu `numeric(12,0)` (< 10^12 VND); không cho phép để trống nếu size đó đã có giá trước đó.
4. Trong một transaction, khóa dòng sản phẩm cha bằng FOR UPDATE rồi đọc các biến thể và giá bán hiện tại. Xử lý ô trống theo luồng 1a/E1. Bỏ qua giá gửi cho size chưa có biến thể nếu size đó không được tick. Ghi các giá đã thay đổi vào `variant_sell_price`, giữ khóa đến commit/rollback. Cập nhật cả lô, bao gồm biến thể mới nếu có, hoặc rollback toàn bộ theo E4. Thao tác dùng chung khóa sản phẩm với UC-14, UC-15, UC-19 và UC-34.
5. Sau khi commit Database Transaction thành công, hệ thống gửi `DEL catalog:products` tới Redis (theo quy tắc cache BR-002 / Constraints chung). Nếu làm mới Redis thành công, giá mới hiển thị ngay lập tức trên storefront và giỏ hàng; nếu Redis gặp lỗi kết nối hoặc timeout thì chuyển sang nhánh E5. Hệ thống thông báo cập nhật giá thành công.

## Alternative Flows
- **1a. Size chưa có giá:** Với biến thể chưa có giá (dữ liệu cũ), hiển thị "Chưa có giá" khi `variant_sell_price` là `NULL`. Nhân viên có thể đặt giá hoặc để trống để giữ `NULL`. Size chưa có giá chưa thể mua, kể cả khi sản phẩm đã Đang bán (UC-14, UC-12).
- **2a. Đổi giá sản phẩm đang bán:** Sản phẩm giữ trạng thái Đang bán sau khi lưu. Nếu Redis hoạt động bình thường, storefront hiển thị giá mới. Nếu Redis lỗi (E5), danh sách có thể hiển thị giá cũ trong tối đa 1 giờ (TTL). Giỏ hàng và đặt hàng đọc giá trực tiếp từ DB.
- **2b. Nhân viên hủy thao tác:** Tại bước 2, Nhân viên không bấm lưu mà chuyển sang trang khác hoặc tải lại trang; hệ thống không bắt đầu ghi dữ liệu và giữ nguyên giá cũ.

## Exceptions
- **E1. Dữ liệu giá không hợp lệ:** Từ chối cả lô nếu giá cần lưu không phải số nguyên dương, vượt giới hạn hoặc xóa trắng giá đã lưu. Hiển thị lỗi tại ô giá tương ứng và giữ dữ liệu đã nhập. Quy tắc giá bắt buộc cho size mới thuộc UC-15 E8.
- **E2.** (bỏ: đặt giá cùng lúc tạo biến thể qua UC-15)
- **E3. Sai phân quyền (RBAC):** Người dùng không có vai trò Nhân viên (Khách hàng hoặc Admin) cố gắng truy cập màn hình hoặc API đặt giá: hệ thống từ chối truy cập và trả về mã lỗi 403 Forbidden.
- **E4. Lỗi hệ thống khi ghi database:** Tại bước 4, nếu xảy ra lỗi ghi database giữa chừng đối với bất kỳ biến thể nào: hệ thống rollback toàn bộ Database Transaction, không có giá nào được cập nhật dở dang (all-or-nothing), và hiển thị thông báo lỗi hệ thống.
- **E5. Lỗi làm mới cache Redis sau commit DB:** Tại bước 5, nếu Redis bị lỗi kết nối hoặc timeout khi gửi `DEL catalog:products`: hệ thống ghi log cảnh báo, không rollback Database Transaction đã commit, và vẫn thông báo cập nhật giá thành công cho Nhân viên. Storefront có thể hiển thị giá cũ trong tối đa 1 giờ (hết TTL dự phòng của cache) hoặc cho đến lần `DEL` thành công tiếp theo. Các thao tác giỏ hàng (UC-18) và đặt hàng (UC-19) luôn đọc giá hiện hành trực tiếp từ Database (source of truth), bảo đảm không phát sinh đơn hàng theo giá cache cũ.

## Postconditions
- Giá hợp lệ của từng size được lưu tại `variant_sell_price` (số nguyên VND > 0) của biến thể tương ứng.
- Các size chưa có giá mà được để trống tiếp tục giữ giá trị `NULL` ("Chưa có giá"); size đó chưa thể mua (UC-14).
- Cache catalog tại Redis: được làm mới ngay khi Redis hoạt động bình thường; nếu Redis lỗi sau commit DB, DB vẫn giữ giá mới, ghi log cảnh báo và cache cũ tự hết hạn sau tối đa 1 giờ (TTL).
- Đơn giá của đơn đã tạo vẫn lấy từ snapshot trong ordering.order_detail. Phiếu nhập kho, tồn kho và giá vốn giữ nguyên khi lưu giá bán.

## Acceptance Criteria

### AC-1: Đặt giá cho biến thể chưa có giá
Given: sản phẩm A đang Ngừng bán, có biến thể S và M từ dữ liệu cũ, cả hai chưa có giá bán (hiển thị "Chưa có giá")
When: Nhân viên nhập giá S = 300.000đ, M = 320.000đ và bấm "Lưu biến thể"
Then: hệ thống lưu thành công trong database
And: màn hình quản lý giá hiển thị size S giá 300.000đ và size M giá 320.000đ
And: sản phẩm A vẫn ở trạng thái Ngừng bán (chưa hiển thị công khai trên storefront cho đến khi chuyển Đang bán ở UC-14)

### AC-2: (bỏ: không còn thuộc tính màu)

### AC-3: Đặt giá cho biến thể của size được chọn trong transaction
Given: sản phẩm A có biến thể size M và L
When: Nhân viên đặt giá size M = 320.000đ và bấm "Lưu biến thể"
Then: hệ thống cập nhật `variant_sell_price` của biến thể size M thành 320.000đ trong transaction
And: giá của biến thể size L không đổi

### AC-4: Giá không hợp lệ (nhỏ hơn hoặc bằng 0, số thập phân, chuỗi ký tự, vượt giới hạn lưu trữ)
Given: Nhân viên đang sửa giá sản phẩm A
When: Nhân viên nhập giá size S là giá trị không hợp lệ (lần lượt: 0, số âm -50.000đ, số thập phân 300000.5, chuỗi "abc", hoặc số ≥ 1.000.000.000.000đ) và bấm "Lưu biến thể"
Then: hệ thống từ chối lưu, không tự ý làm tròn hay cắt bớt số thập phân
And: báo lỗi "Giá bán phải là số nguyên lớn hơn 0" (hoặc "Giá vượt giới hạn cho phép") tại ô size S
And: dữ liệu trong database không thay đổi

### AC-5: Chặn xóa trắng giá của size đã có giá
Given: sản phẩm A có size S đang có giá 300.000đ
When: Nhân viên xóa trắng ô giá size S và bấm "Lưu biến thể"
Then: hệ thống từ chối lưu và báo "Giá bán không được để trống"
And: giá size S trong database vẫn giữ nguyên 300.000đ

### AC-6: Đổi giá sản phẩm đang bán (ACTIVE) khi Redis hoạt động bình thường
Given: sản phẩm A đang ở trạng thái "Đang bán" (ACTIVE) có size S giá 300.000đ
When: Nhân viên đổi giá size S thành 330.000đ và lưu thành công
Then: sản phẩm A vẫn giữ nguyên trạng thái "Đang bán"
And: key `catalog:products` được xóa sau commit và nạp lại ở lần đọc tiếp theo
And: khách hàng xem trang chi tiết sản phẩm thấy giá size S hiển thị ngay là 330.000đ

### AC-7: Đổi giá bán và bảo toàn đơn đã tạo
Given: đơn X lưu đơn giá 320.000đ của size M
When: Nhân viên đổi giá bán size M lên 350.000đ, kể cả sau khi đã xác nhận phiếu nhập
Then: giá bán hiện tại là 350.000đ và đơn X vẫn có đơn giá 320.000đ

### AC-8: Giỏ đọc giá mới và checkout xác nhận lại báo giá
Given: khách có size M trong giỏ và đã mở checkout với giá 320.000đ
When: Nhân viên lưu giá mới 350.000đ, rồi khách mở giỏ và gửi báo giá cũ để đặt đơn
Then: giỏ dùng giá 350.000đ từ DB. Checkout trả báo giá mới để khách xác nhận trước khi tạo đơn

### AC-9: Phân quyền truy cập (RBAC)
Given: người dùng đăng nhập với vai trò Khách hàng hoặc Admin
When: người dùng cố gắng truy cập màn hình hoặc API đặt giá của sản phẩm
Then: hệ thống từ chối truy cập và trả về mã lỗi 403 Forbidden

### AC-10: (bỏ: không còn khung bảng giá riêng)

### AC-11: Lưu một size có giá và giữ nguyên size chưa định giá
Given: sản phẩm A có biến thể S và M từ dữ liệu cũ, cả hai chưa có giá ("Chưa có giá")
When: Nhân viên chỉ nhập giá cho size S = 300.000đ và để trống ô giá size M, rồi bấm "Lưu biến thể"
Then: hệ thống lưu thành công
And: biến thể size S của sản phẩm A có `variant_sell_price` = 300.000đ
And: biến thể size M của sản phẩm A tiếp tục có `variant_sell_price` là NULL (hiển thị "Chưa có giá")
And: sản phẩm A vẫn Ngừng bán. Nhân viên có thể mở bán qua UC-14, size M tiếp tục chưa mua được cho đến khi có giá.

### AC-12: Lưu theo lô all-or-nothing khi có một size bị lỗi validation
Given: sản phẩm A có size S đang có giá 300.000đ và size M đang có giá 320.000đ
When: Nhân viên sửa giá size S = 350.000đ (hợp lệ) và size M = -50.000đ (không hợp lệ) rồi bấm "Lưu biến thể"
Then: hệ thống từ chối lưu toàn bộ, không bắt đầu ghi database
And: báo lỗi tại ô size M
And: giá size S trong database vẫn giữ nguyên 300.000đ và size M vẫn giữ nguyên 320.000đ
And: nếu request đổi giá S hợp lệ và gửi thêm giá của size L chưa có biến thể mà không tick L, hệ thống lưu giá S và bỏ qua giá L

### AC-13: Rollback toàn bộ khi lỗi ghi database giữa chừng
Given: Nhân viên nhập giá hợp lệ cho các size S và M của sản phẩm A trong khung biến thể
When: hệ thống đang ghi dữ liệu ở bước 4 thì xảy ra lỗi database giữa chừng
Then: hệ thống rollback toàn bộ Database Transaction
And: không có biến thể nào của size S hoặc size M bị cập nhật giá dở dang

### AC-14: Hủy thao tác giữ nguyên giá cũ
Given: sản phẩm A có size S đang có giá 300.000đ
When: Nhân viên nhập đổi giá size S thành 400.000đ nhưng không bấm lưu mà chuyển sang trang khác hoặc tải lại trang
Then: hệ thống không lưu giá mới
And: khi mở lại màn hình giá bán, giá size S vẫn giữ nguyên 300.000đ

### AC-15: Đổi giá thành công nhưng lỗi làm mới cache Redis (E5)
Given: sản phẩm A đang "Đang bán" có size S giá 300.000đ
When: Nhân viên sửa giá size S thành 350.000đ, DB commit thành công nhưng Redis gặp sự cố (timeout hoặc mất kết nối)
Then: hệ thống ghi log cảnh báo và vẫn thông báo cập nhật thành công cho Nhân viên
And: dữ liệu trong database giữ đúng giá mới 350.000đ, không bị rollback
And: trên storefront, danh sách sản phẩm có thể tiếp tục hiển thị giá cũ 300.000đ cho đến khi hết TTL 1 giờ hoặc lần `DEL` thành công tiếp theo
And: khi khách hàng thêm vào giỏ hoặc đặt hàng, hệ thống đọc giá từ database là 350.000đ, không cho phép đặt hàng theo giá cũ 300.000đ

### AC-16: Kiểm soát tương tranh khi đổi giá và tạo biến thể mới diễn ra đồng thời (Shared Parent Product Lock)
Given: sản phẩm A đang INACTIVE, có size M giá 320.000đ và chưa có size L. Nhân viên 1 lưu giá size M thành 350.000đ trong khi Nhân viên 2 lưu size mới L với giá 280.000đ. Cả hai lưu từ khung biến thể, chạy trong hai Database Transaction và cùng dùng khóa dòng sản phẩm cha `SELECT product_key FROM catalog.product WHERE product_key = :product_key FOR UPDATE;`
When: cả hai thao tác được gửi lên hệ thống và thực thi đồng thời theo thứ tự cấp khóa của từng kịch bản:
- **Kịch bản A (UC-16 được cấp khóa trước):**
  1. Transaction UC-16 lấy khóa `FOR UPDATE` trên sản phẩm A trước.
  2. Transaction UC-15 yêu cầu khóa `FOR UPDATE` trên sản phẩm A và bị chặn chờ (waiting).
  3. UC-16 cập nhật `variant_sell_price` của size M thành 350.000đ và commit transaction (giải phóng khóa).
  4. UC-15 được cấp khóa, tạo biến thể size L với giá 280.000đ và commit transaction.
- **Kịch bản B (UC-15 được cấp khóa trước):**
  1. Transaction UC-15 lấy khóa `FOR UPDATE` trên sản phẩm A trước.
  2. Transaction UC-16 yêu cầu khóa `FOR UPDATE` trên sản phẩm A và bị chặn chờ (waiting).
  3. UC-15 tạo biến thể size L với giá 280.000đ và commit transaction (giải phóng khóa).
  4. UC-16 nhận được khóa, cập nhật giá của size M thành 350.000đ và commit transaction.
Then: trong cả hai kịch bản, size M có giá 350.000đ và size L có giá 280.000đ
And: PostgreSQL commit thành công trước rồi mới gửi `DEL catalog:products` tới Redis (Redis không nằm trong transaction SQL, nếu Redis gặp lỗi sau commit thì xử lý theo nhánh E5 như đã chốt)

### AC-17: Đặt và sửa giá bán sau xác nhận nhập kho
Given: sản phẩm A có size M giá 320.000đ, size L chưa có giá. Nhân viên mở khung biến thể rồi xác nhận phiếu nhập M với giá nhập 90.000đ
When: Nhân viên lưu giá M = 350.000đ và L = 360.000đ từ form đang mở, thử với sản phẩm Đang bán và Ngừng bán
Then: cả hai giá bán được lưu. Chi tiết phiếu nhập, tồn kho, giá vốn và trạng thái bán giữ nguyên

## Dependencies
- **Upstream UC:** UC-02 Đăng nhập (xác thực và phân quyền Nhân viên), UC-14 Quản lý sản phẩm, UC-15 Quản lý biến thể theo size
- **Downstream UC:**
  - UC-10 Xem sản phẩm theo danh mục (hiển thị giá thấp nhất theo size)
  - UC-12 Xem chi tiết sản phẩm (hiển thị giá theo size đã chọn)
  - UC-14 Quản lý sản phẩm (size chưa có giá hợp lệ không thể mua)
  - UC-18 Quản lý giỏ hàng (hiển thị đơn giá hiện hành của biến thể)
  - UC-19 Đặt hàng COD và UC-20 Đặt hàng QR (giai đoạn 2) (snapshot đơn giá vào `order_detail_unit_price`)
  - UC-28 Quản lý khuyến mãi theo sản phẩm (tính % giảm trực tiếp trên giá bán của size)
- **External Systems:** Redis (lưu danh sách `catalog:products`)

## Notes
- Dùng chung khóa dòng sản phẩm để tuần tự hóa các thay đổi Catalog và xác nhận nhập kho. Mỗi nghiệp vụ ghi các trường riêng của biến thể.
- Tiền tệ luôn biểu diễn bằng số nguyên VND, ánh xạ kiểu `Decimal` trong backend và `numeric(12,0)` trong database, làm tròn `ROUND_HALF_UP` (AGENTS.md, BR-GIAIDOAN1).
- Thời gian lưu trữ UTC (`timestamptz`).
- Thao tác cập nhật giá theo lô phải thực thi trong cùng một Database Transaction và bắt buộc khóa dòng sản phẩm cha (`SELECT product_key FROM catalog.product WHERE product_key = :product_key FOR UPDATE;`) trước khi đọc trạng thái hoặc ghi dữ liệu để bảo đảm toàn vẹn dữ liệu và kiểm soát tương tranh với UC-14, UC-15 (quyết định UC-14-Q8 và phê duyệt liên UC ngày 23/11/2026 tại Codex).
- Sau khi commit transaction DB thành công, hệ thống thực hiện làm mới cache catalog ở Redis (gửi `DEL catalog:products` theo *Constraints chung - Cache*). Nếu Redis gặp sự cố kết nối hoặc timeout sau commit DB: hệ thống ghi log cảnh báo và không rollback DB; storefront có thể hiển thị giá cũ tối đa 1 giờ (TTL dự phòng); giỏ hàng và thanh toán đọc trực tiếp từ DB nên luôn áp dụng giá mới (đã chốt theo quyết định UC-17-Q6, developer duyệt 22/11/2026 tại session Codex).

### Quyết định đã chốt
- GD-5, GD-6 (10/12/2026): gộp sửa giá vào khung biến thể của UC-15 và bỏ bảng giá riêng cùng endpoint cũ.
- Quyết định cập nhật 09/12/2026: giá bán theo size độc lập với giá nhập và giá vốn. Nhân viên được đặt hoặc đổi giá bán ở cả hai trạng thái sản phẩm, kể cả sau xác nhận nhập.
- Giá bán theo size (đã chốt 15/11/2026).
- Giữ `variant_sell_price` ở biến thể theo ERD. Khi Nhân viên đặt giá cho một size, hệ thống ghi giá vào biến thể của size đó.
- Đổi giá không ảnh hưởng đơn hàng đã tạo; đơn hàng lưu snapshot `order_detail_unit_price` tại thời điểm đặt (đã chốt 22/11/2026, Q1).
- Không lưu lịch sử giá; chỉ lưu giá bán hiện hành tại cột `catalog.variant.variant_sell_price` (đã chốt 22/11/2026, Q1).
- Khi sản phẩm đang bán, sau commit storefront nhận giá mới khi xóa cache thành công. Nếu Redis lỗi thì ghi cảnh báo và giữ kết quả lưu, danh sách tự làm mới khi hết TTL hoặc xóa cache thành công. Giỏ hàng và thanh toán đọc giá trực tiếp từ DB.
- Lưu giá theo lô (toàn bộ các size được nhập/sửa trên form) trong một transaction; giá nhập bắt buộc là số nguyên VND > 0; không cho phép xóa trắng giá về NULL đối với size đã có giá (đã chốt 22/11/2026, Q4).
- Phân quyền: Chỉ tài khoản vai trò Nhân viên (`employee`) mới có quyền truy cập và chỉnh sửa giá bán; Admin và Khách hàng bị từ chối truy cập (đã chốt 22/11/2026, Q5).
- Kiểm soát tương tranh liên UC: Áp dụng giao thức dùng chung khóa dòng sản phẩm cha `SELECT product_key FROM catalog.product WHERE product_key = :product_key FOR UPDATE;` trong cùng PostgreSQL transaction giữa UC-14 (quản lý sản phẩm / chuyển trạng thái), UC-15 (tạo biến thể) và UC-16 (quản lý giá bán theo size) trước khi đọc trạng thái/giá hoặc cập nhật biến thể. Giữ khóa đến khi commit/rollback (đã chốt theo UC-14-Q8 và phê duyệt liên UC ngày 23/11/2026 tại session Codex).

### Giả định [GD]
- Không còn giả định mở.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt giá theo size, mọi màu cùng size chung giá; ghi chú lệch ERD (`variant_sell_price`)
- v3 (2026-11-15): theo data model v1 — giữ `variant_sell_price`, đặt giá theo size ghi cho mọi biến thể cùng size; thêm AC-3
- v4 (2026-11-22): chốt toàn bộ các giả định [GD] thành quyết định chính thức; hoàn thiện Main Flow (bước 1-5 kèm cập nhật cache Redis), Alternative Flows (1a size chưa có giá, 2a đổi giá sản phẩm đang bán, 2b hủy thao tác), Exceptions (E1 giá không hợp lệ/chặn xóa về NULL, E2 chưa có biến thể, E3 phân quyền RBAC); hoàn thiện AC-1 đến AC-10.
- v5 (2026-11-22): điều chỉnh hậu điều kiện cho phép size chưa định giá giữ NULL; sửa AC-1 kiểm tra ở màn hình quản trị (không gọi storefront cho sản phẩm mới); bổ sung E4, AC-11 (lưu lẻ một size, giữ NULL size còn lại), AC-12 (all-or-nothing validation theo lô), AC-13 (rollback transaction khi lỗi DB), AC-14 (hủy thao tác giữ nguyên giá); cập nhật AC-4 kiểm tra số thập phân, chuỗi và giới hạn numeric(12,0); sửa External Systems thành Redis và ghi chú xử lý lỗi Redis sau commit.
- v6 (2026-11-22): áp dụng quyết định UC-17-Q6 đã được developer phê duyệt tại session Codex (22/11/2026): cập nhật Main Flow bước 5, Alternative 2a, Postconditions; bổ sung Exception E5 và AC-15 xử lý lỗi Redis sau commit DB (không rollback DB, log cảnh báo, storefront tối đa 5 phút TTL, giỏ hàng/thanh toán luôn đọc giá mới từ DB); cập nhật AC-6; chuyển Status sang ready.
- v7 (2026-11-23): mở lại rà soát logic vòng 2 (phát hiện #3 về tương tranh giữa UC-15 và UC-16); chuyển Status về draft; đưa giả định [GD-01] về giao thức khóa bi quan dòng sản phẩm cha vào danh sách câu hỏi mở UC-16-Q6.
- v8 (2026-11-23): áp dụng quyết định UC-14-Q8 và phê duyệt phạm vi liên UC của Developer tại session Codex (23/11/2026): bổ sung khóa bi quan catalog.product FOR UPDATE vào Main Flow bước 4 và Notes; hoàn thiện Postconditions; bổ sung AC-16 kiểm chứng tương tranh cho cả 2 thứ tự xen kẽ với UC-15; giải quyết hoàn toàn GD-01 / UC-16-Q6; chuyển Status sang ready.
- v9 (2026-11-23): đồng bộ UC-14-Q11 theo quyết định developer tại Codex: khóa mọi đặt/sửa giá sau phiếu CONFIRMED, thêm E6/AC-17, sửa AC-7/8 bảo toàn giá đơn hàng và giỏ khi bị chặn; giới hạn quyền đổi giá ACTIVE vào trước nhập xác nhận; giữ ready.
- v10 (2026-11-30): bỏ thuộc tính màu, biến thể theo size.
- v11 (2026-12-03): đổi làm mới giá trên danh sách bằng DEL catalog:products sau commit. Cập nhật điều kiện TTL và AC.
- v12 (2026-12-09): cho phép đặt/sửa giá bán độc lập với xác nhận phiếu nhập và giá vốn. Cập nhật AC-7, AC-8, AC-11 và AC-17.
- v13 (2026-12-10): Giá ban đầu của biến thể được nhập khi tạo sản phẩm (UC-14). Dùng UC-16 để sửa giá và đặt giá cho biến thể thêm qua UC-15.
- v14 (2026-12-10): Áp dụng GD-5 và GD-6 của Issue #67. Giá của biến thể mới bắt buộc trong UC-14 và UC-15. Sửa giá và đặt giá cho dữ liệu cũ trong khung biến thể.
