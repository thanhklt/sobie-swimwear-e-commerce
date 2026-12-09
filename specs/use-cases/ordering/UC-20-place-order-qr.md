# UC-20: Đặt hàng thanh toán chuyển khoản QR

## Metadata
- **ID:** UC-20
- **Module:** ordering
- **Liên quan tới BR:** BR-003
- **Status:** draft
- **Phạm vi:** Giai đoạn 2

Use case này thuộc phạm vi nghiệm thu giai đoạn 2.

## Actor
Khách hàng

## Trigger
Khách chọn phương thức "Chuyển khoản qua mã QR" trên trang thanh toán và bấm "Xác nhận đặt hàng".

## Preconditions
- Khách đã đăng nhập.
- Giỏ có ít nhất một dòng để mở checkout. Chỉ được xác nhận đặt hàng khi mọi dòng còn bán và đủ tồn cho số lượng đã chọn.

## Hành vi ở giai đoạn 1

Checkout chỉ cho đặt đơn COD theo [UC-19](UC-19-place-order-cod.md). Lựa chọn chuyển khoản QR hiển thị mờ, bị vô hiệu hóa và có nhãn "Sắp ra mắt".

## Main Flow
1. Khách thực hiện bước 1–4 và luồng 2a của UC-19 để nhập tay hoặc bấm "Sử dụng thông tin hồ sơ". Khi hồ sơ chưa đầy đủ, khách có thể lưu thông tin còn thiếu ngay tại checkout để tự điền. Khách chọn phương thức "Chuyển khoản qua mã QR".
2. Khách bấm "Xác nhận đặt hàng".
3. Trong cùng một transaction, hệ thống gọi Service công khai của `catalog` để khóa sản phẩm cha `FOR UPDATE` dùng chung với UC-14/15 như bước 6 UC-19 (khóa theo `product_key` tăng dần, giữ từ trước kiểm tra đến commit/rollback), rồi kiểm tra trực tiếp từ DB rằng sản phẩm cha có `product_status = ACTIVE` và size có giá hợp lệ; không dùng cache storefront. Nếu dòng không còn mua được thì áp dụng E6. Sau đó, hệ thống kiểm tra lại tồn kho (`catalog.variant.variant_quantity`) qua Service công khai catalog, giá hiện tại, điều kiện và lượt còn lại của khuyến mãi được chọn; trừ tồn kho, tăng lượt đã dùng của khuyến mãi được chọn (voucher hoặc khuyến mãi theo hóa đơn) `[GD]`, sinh mã đơn 8 ký tự Crockford Base32 không trùng, tạo đơn trạng thái "Chưa xử lý", thanh toán "Chưa thanh toán", hạn thanh toán = thời điểm đặt + 24 giờ, lưu lịch sử trạng thái đơn và xóa các dòng đã đặt khỏi giỏ `[GD]`.
4. Sau khi transaction thành công, hệ thống hiển thị mã VietQR gồm: tài khoản nhận chuyển khoản (hard-code), số tiền = tổng thanh toán, nội dung chuyển khoản = `SOBIE` + mã đơn; kèm số tài khoản, nội dung chuyển khoản dạng chữ để khách chuyển tay, và hạn thanh toán.
5. Khách chuyển khoản; SePay báo giao dịch qua webhook và hệ thống tự đối soát (UC-25), không cần ai bấm xác nhận.

## Alternative Flows
- **1a. Hồ sơ chưa đủ thông tin để tự điền:** áp dụng UC-19 luồng 2a và UC-04. Khách có thể lưu hồ sơ hợp lệ để tự điền hoặc đóng biểu mẫu hồ sơ để nhập tay.
- **0a. Khách chưa đăng nhập:** như UC-19 (chuyển sang UC-02).
- **4a. Khách xem lại mã QR sau:** khách mở chi tiết đơn (UC-21) để xem lại mã QR khi đơn ở "Chưa xử lý", "Chưa thanh toán" và chưa quá hạn; ẩn QR khi đơn đã hủy `[GD]`.

## Exceptions
- **E1. Hết hàng khi xác nhận:** như UC-19 E1 — không tạo đơn, rollback toàn bộ.
- **E2. Voucher không hợp lệ:** như UC-19 E2.
- **Giỏ có dòng không thể đặt tại checkout:** áp dụng cùng cách hiển thị và khóa nút đặt hàng như UC-19.
- **E3. Quá 24 giờ chưa thanh toán:** Hệ thống tự hủy đơn (UC-24); mã QR không còn hiển thị `[GD]`.
- **E4. Giá, mức giảm hoặc nguồn mức giảm thay đổi trước khi xác nhận:** hệ thống tính lại và yêu cầu khách xác nhận kết quả mới trước khi tạo đơn QR (UC-31 E5).
- **E5. Lỗi tạo đơn hoặc cập nhật giỏ:** rollback toàn bộ transaction; không tạo đơn, không trừ tồn kho, không tăng lượt khuyến mãi và các dòng giỏ vẫn giữ nguyên.
- **E6. Dòng không còn mua được khi xác nhận:** Áp dụng UC-19 E7. Không tạo đơn, giao dịch, lịch sử hay mã QR khi bị từ chối.
- **E7. Thiếu thông tin nhận hàng:** như UC-19 E3. Hệ thống báo trường thiếu trước khi tạo đơn QR.

## Postconditions
- Đơn QR ở trạng thái "Chưa xử lý", "Chưa thanh toán", có hạn thanh toán; tồn kho đã bị trừ.
- Đơn QR lưu tên người nhận, số điện thoại và địa chỉ nhận hàng theo biểu mẫu lúc xác nhận. Hồ sơ tài khoản giữ nguyên khi đặt hàng.
- Đơn lưu khuyến mãi theo sản phẩm của từng dòng (nếu có), khuyến mãi được áp cho đơn (tối đa 1), tiền giảm, phí vận chuyển và tổng thanh toán tại thời điểm đặt.
- Mỗi dòng đơn lưu giá vốn bình quân gia quyền của biến thể (`catalog.variant.variant_cost_price`, đọc qua facade catalog) vào `order_detail_cost_price` tại lúc trừ tồn, trong cùng transaction đặt hàng (UC-34, UC-37).
- Lịch sử trạng thái đơn có dòng đầu tiên: trạng thái mới "Chưa xử lý", nguồn là Khách hàng, thời điểm tạo đơn.

## Acceptance Criteria

### AC-1: Đặt hàng QR thành công
Given: khách đã đăng nhập, giỏ có "Đỏ / M" số lượng 1, tồn kho 5
When: khách điền đủ thông tin nhận hàng, chọn chuyển khoản QR và xác nhận đặt hàng lúc 10:00 ngày 20/11/2026
Then: hệ thống tạo đơn "Chưa xử lý", "Chưa thanh toán"
And: hạn thanh toán là 10:00 ngày 21/11/2026
And: tồn kho "Đỏ / M" còn 4
And: lịch sử trạng thái đơn có 1 dòng "→ Chưa xử lý"

### AC-2: Nội dung mã QR
Given: đơn QR mã 7K3M9Q2X, tạm tính 500.000đ, giảm 50.000đ, phí vận chuyển 12.000đ; tổng thanh toán 462.000đ
When: hệ thống hiển thị mã QR
Then: mã QR chứa tài khoản nhận chuyển khoản của cửa hàng, số tiền 462.000đ và nội dung "SOBIE7K3M9Q2X"
And: trang hiển thị hạn thanh toán

### AC-3: Mã đơn đúng định dạng và không trùng
Given: hệ thống đã có đơn mã 7K3M9Q2X
When: khách đặt đơn mới và bộ sinh ngẫu nhiên lần đầu trả về 7K3M9Q2X
Then: hệ thống sinh lại mã khác
And: mã đơn mới gồm đúng 8 ký tự trong `0123456789ABCDEFGHJKMNPQRSTVWXYZ`

### AC-4: Xem lại mã QR
Given: đơn QR ở trạng thái "Chưa xử lý", "Chưa thanh toán" và còn trong hạn thanh toán
When: khách mở chi tiết đơn
Then: khách thấy lại mã QR và hạn thanh toán

### AC-5: Không hiện QR khi đơn đã thanh toán
Given: đơn QR đã ở trạng thái "Đã thanh toán"
When: khách mở chi tiết đơn
Then: mã QR không hiển thị

### AC-6: Hết hàng lúc xác nhận
Given: tồn kho không đủ cho một dòng trong giỏ
When: khách xác nhận đặt hàng QR
Then: không có đơn nào được tạo, tồn kho và lượt đã dùng của khuyến mãi không đổi

### AC-7: Đơn QR chỉ gắn 1 khuyến mãi, tiền giảm theo phần trăm
Given: tạm tính 400.000đ, khách nhập voucher V giảm 10%, V có lợi hơn khuyến mãi theo hóa đơn
When: khách xác nhận đặt hàng QR
Then: đơn chỉ gắn voucher V, tiền giảm 40.000đ
And: số tiền trong mã QR = 400.000đ − 40.000đ + phí vận chuyển (mặc định 12.000đ) = 372.000đ

### AC-8: Kiểm tra lại giá và khuyến mãi
Given: giá, mức giảm hoặc điều kiện áp dụng khuyến mãi cho đơn thay đổi sau khi khách xem trang thanh toán
When: khách xác nhận đặt hàng QR
Then: hệ thống tính lại tổng thanh toán và yêu cầu khách xác nhận lại
And: chưa tạo đơn, chưa trừ tồn kho hoặc tăng lượt khuyến mãi

### AC-9: Không hiện QR khi đơn đã hủy nhưng còn hạn
Given: đơn QR đã "Đã hủy", vẫn "Chưa thanh toán" và còn trong hạn thanh toán
When: khách mở lại chi tiết đơn
Then: mã QR không hiển thị

### AC-10: Lượt giảm nhưng khuyến mãi vẫn hợp lệ
Given: voucher còn 10 lượt lúc khách xem trang thanh toán, sau đó còn 9 lượt; giá, mức giảm và điều kiện áp dụng cho đơn vẫn giữ nguyên
When: khách xác nhận đặt hàng và hệ thống kiểm tra lại lượt trong transaction
Then: đơn được tạo với cùng mức giảm và tổng thanh toán, không yêu cầu xác nhận lại
And: lượt còn lại giảm từ 9 xuống 8 do đơn này, không ghi đè theo số lượt cũ
### AC-11: Chặn đặt QR khi size không có giá hợp lệ
Given: khách có báo giá cũ nhưng size đang chọn chưa có giá hợp lệ tại DB
When: khách xác nhận đặt đơn QR
Then: hệ thống từ chối và giữ nguyên giỏ, tồn kho và lượt ưu đãi

### AC-12: Đọc lại trạng thái sau khi chờ khóa sản phẩm cha
Given: khách có báo giá hợp lệ và Nhân viên đang giữ khóa sản phẩm cha để chuyển sang Ngừng bán
When: transaction đặt đơn QR chờ cùng khóa và thao tác Ngừng bán commit trước
Then: checkout đọc lại trạng thái `INACTIVE`, từ chối tạo đơn và giữ nguyên giỏ, tồn kho, lượt ưu đãi

### AC-13: Chặn đặt QR từ báo giá cũ khi sản phẩm cha ngừng bán
Given: khách có nhiều size của cùng một sản phẩm trong giỏ, các size đều có giá hợp lệ và đủ tồn khi tải báo giá
When: Nhân viên ngừng bán sản phẩm trước khi khách gửi xác nhận QR
Then: hệ thống từ chối vì sản phẩm cha `INACTIVE`, không tạo đơn và giữ nguyên mọi dòng giỏ, tồn kho, lượt ưu đãi

Các tiêu chí UC-19 AC-7 và AC-15–AC-19 về nhập và sử dụng thông tin nhận hàng cũng áp dụng cho đơn QR.

## Dependencies
- **Upstream UC:** UC-02 Đăng nhập, UC-04 Cập nhật hồ sơ khách hàng, UC-14 Quản lý sản phẩm, UC-15 Quản lý biến thể theo size, UC-18 Quản lý giỏ hàng, UC-31 Tính mức giảm cho đơn hàng
- **Downstream UC:** UC-21 Theo dõi đơn hàng, UC-22 Hủy đơn hàng, UC-23 Xác nhận đơn hàng, UC-24 Tự hủy đơn chuyển khoản quá hạn, UC-25 Tự đối soát chuyển khoản qua webhook SePay
- **Internal Services:** `catalog` kiểm tra trạng thái sản phẩm cha và biến thể sau khi giữ khóa sản phẩm cha trong cùng transaction, đồng thời kiểm tra/trừ tồn kho và trả giá vốn biến thể (`catalog.variant.variant_quantity`, `variant_cost_price`) qua facade trong cùng transaction (bỏ `inventory.stock`, developer chốt 06/12/2026). Module ordering không truy cập trực tiếp Repository hoặc bảng của catalog/inventory.
- **External Systems:** SePay (nhận giao dịch qua UC-25)

## Notes
- Quyết định 09/12/2026: đặt đơn QR, hiển thị VietQR và các ca nghiệm thu bên dưới thuộc giai đoạn 2. Nhãn "Sắp ra mắt" và việc chỉ cho đặt COD được nghiệm thu ở UC-19.
- Khi tạo đơn, lưu doanh thu ròng từng dòng hàng sau khuyến mãi sản phẩm và phần giảm cấp đơn phân bổ theo tỷ trọng tiền hàng sau khuyến mãi sản phẩm. Phân bổ phần lẻ theo phần dư giảm dần để tổng các dòng khớp đúng tiền hàng sau giảm, không gồm phí vận chuyển.
- Luôn kiểm tra lượt còn lại trong transaction tạo đơn. Chỉ thay đổi số lượt còn lại, trong khi khuyến mãi vẫn hợp lệ và giá, mức giảm, điều kiện áp dụng cho đơn không đổi, không yêu cầu khách xác nhận lại.
- BR-GIAIDOAN1: đơn chuyển khoản quá 24 giờ kể từ lúc đặt mà chưa thanh toán thì hệ thống tự hủy.
- Tài khoản nhận chuyển khoản lấy từ cấu hình cửa hàng hard-code; phí vận chuyển lấy từ biến môi trường, mặc định 12.000đ cho mọi đơn.
- Kiểm tra/trừ tồn kho, áp khuyến mãi/voucher và tạo đơn trong cùng một transaction (AGENTS.md).
- Kiểm tra trạng thái sản phẩm cha, giá và tồn kho phải đọc DB qua Service catalog sau khi giữ khóa cùng transaction tạo đơn như UC-19, không dựa vào cache hoặc kết quả kiểm tra trước đó ở giỏ hàng; khóa dùng chung với thao tác ngừng bán của UC-14.

### Quyết định đã chốt
- Xác nhận đặt hàng đọc lại trạng thái sản phẩm cha, giá và tồn kho từ DB sau khi lấy khóa cha trong transaction.
- Trạng thái đơn: Chưa xử lý → Đã xác nhận → Chờ lấy hàng → Đang giao → Giao thành công | Giao không thành công; Đã hủy (đã chốt 15/11/2026, cập nhật 20/11/2026).
- Mã đơn: 8 ký tự ngẫu nhiên Crockford Base32, sinh bằng `secrets`, UNIQUE, trùng thì sinh lại; nội dung chuyển khoản = `SOBIE` + mã đơn (đã chốt 20/11/2026).
- Mọi mức giảm tính theo phần trăm; tiền làm tròn `ROUND_HALF_UP` về số nguyên VND (đã chốt 15/11/2026).
- Mỗi đơn áp tối đa 1 khuyến mãi (theo hóa đơn hoặc voucher); khuyến mãi theo sản phẩm được ghi theo từng dòng đơn (theo ERD).
- Mỗi lần đơn đổi trạng thái (kể cả lúc tạo), hệ thống lưu lịch sử: trạng thái cũ, trạng thái mới, nguồn thay đổi, người đổi (nếu có), thời điểm (theo ERD).

### Giả định [GD]
- Lượt đã dùng của khuyến mãi được chọn (voucher hoặc khuyến mãi theo hóa đơn) tăng khi tạo đơn; các dòng đã đặt được xóa khỏi giỏ.
- Khách chỉ xem lại được mã QR trong chi tiết đơn khi đơn "Chưa xử lý", "Chưa thanh toán" và còn trong hạn thanh toán; ẩn QR khi đơn đã thanh toán, đã hủy hoặc quá hạn.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt bộ trạng thái đơn; mức giảm theo %, làm tròn ROUND_HALF_UP; mỗi đơn tối đa 1 khuyến mãi (theo ERD); lưu lịch sử trạng thái đơn (theo ERD); thêm AC-6
- v3 (2026-11-20): theo BR-GIAIDOAN1 — mã đơn Crockford Base32, nội dung `SOBIE` + mã đơn, đối soát qua SePay (UC-25), phí vận chuyển từ biến môi trường; thêm AC-3.
- v4 (2026-11-22): đưa xóa giỏ và kiểm tra lại giá, khuyến mãi vào transaction; bổ sung rollback và AC-7.
- v5 (2026-11-22): làm rõ công thức ví dụ QR với phí ship 12.000đ; chuẩn hóa số bước và AC-1 đến AC-8.
- v6 (2026-11-22): bổ sung kiểm tra trạng thái đơn khi xem lại QR, không hiển thị QR cho đơn đã hủy.
- v7 (2026-11-23): đồng bộ AC-4 và giả định với luồng 4a; thêm AC-9 kiểm tra ẩn QR cho đơn đã hủy nhưng còn hạn.
- v8 (2026-11-23): sửa điều kiện xác nhận lại trong AC-8; thêm AC-10 cho trường hợp lượt giảm nhưng voucher vẫn hợp lệ, giữ kiểm tra lượt trong transaction.
- v9 (2026-11-20): theo BR-GIAIDOAN1 — mã đơn Crockford Base32, nội dung `SOBIE` + mã đơn, đối soát qua SePay (UC-25), phí vận chuyển từ biến môi trường; thêm AC-2b
- v10 (2026-11-23): theo phê duyệt đồng bộ UC-15-Q7 tại Codex, kiểm tra trạng thái ACTIVE/tồn kho từ DB qua Service trong transaction tạo đơn, khóa sản phẩm đồng bộ UC-15; bổ sung E6 và AC-11/12 cho cache cũ và ngừng bán đồng thời. Giữ draft và các giả định khác.
- v11 (2026-11-23): theo yêu cầu xử lý rà soát vòng 3 tại Codex, kiểm tra product_status cùng variant_status sau khi giữ khóa đồng bộ UC-14/15 trong transaction; bổ sung AC-13 chặn đặt QR khi sản phẩm cha INACTIVE dù biến thể còn ACTIVE/còn hàng. Giữ nguyên các giả định khác.

- v12 (2026-11-23): merge main, giữ kiểm tra Catalog dưới khóa cha (E6, AC-11..13), kiểm tra giá/khuyến mãi và xóa giỏ trong transaction; chỉ hiển thị QR sau commit và theo trạng thái/hạn thanh toán.
- v13 (2026-11-23): sửa AC liên UC theo quy tắc chỉ sửa Mô tả sau CONFIRMED: trạng thái INACTIVE trong fixture được đặt trước xác nhận nhập; thao tác ngừng bán sau CONFIRMED bị từ chối, đặt hàng chờ khóa rồi đọc lại ACTIVE và tiếp tục khi đủ điều kiện. Không đổi luồng nghiệp vụ hoặc các giả định khác.
- v14 (2026-11-23): áp dụng quy tắc thông tin nhận hàng và nút "Sử dụng thông tin hồ sơ" của UC-19 cho đơn QR.
- v15 (2026-11-27): áp dụng nhánh bổ sung hồ sơ tại checkout và tiêu chí tự điền của UC-19 cho QR; đồng bộ với điều kiện xác nhận lại tại UC-31.
- v16 (2026-11-30): bỏ thuộc tính màu, biến thể theo size.
- v17 (2026-12-02): lưu doanh thu ròng từng dòng cho báo cáo UC-37.
- (2026-12-05): theo quyết định dev chặn đặt QR khi giỏ có dòng không thể đặt.
- v18 (2026-12-06): kiểm tra/trừ tồn kho và đọc giá vốn trên `catalog.variant` qua facade catalog trong cùng transaction thay cho service inventory (bỏ `inventory.stock`); cập nhật Main 3, Postconditions, Internal Services.
- v19 (2026-12-09): đưa use case và các tiêu chí nghiệm thu vào giai đoạn 2.
