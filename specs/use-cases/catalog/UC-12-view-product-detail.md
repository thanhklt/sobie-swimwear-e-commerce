# UC-12: Xem chi tiết sản phẩm

## Metadata
- **ID:** UC-12
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Khách vãng lai, Khách hàng

## Trigger
Người dùng bấm vào một thẻ sản phẩm (từ trang chủ, danh mục, tìm kiếm, yêu thích) hoặc truy cập trực tiếp đường dẫn (URL) sản phẩm.

## Preconditions
- Sản phẩm tồn tại và ở trạng thái Đang bán (`product_status = ACTIVE`).

## Main Flow
1. Người dùng mở trang chi tiết sản phẩm.
2. Hệ thống tải thông tin sản phẩm và hiển thị:
   - Tên sản phẩm và mô tả chi tiết lấy từ `product_description`. Nếu mô tả trống, hiển thị “Sản phẩm chưa có mô tả.” [GD]
   - Bộ ảnh (gallery) theo thứ tự hiển thị (`gallery_order_no`), ảnh đầu tiên làm ảnh chính.
   - Hệ thống chọn biên tập và hướng dẫn riêng theo mẫu tên sản phẩm. Kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô và balo không có bảng hoặc liên kết hướng dẫn size. Số đo vòng đầu của nón nằm trong mô tả sản phẩm. Các sản phẩm không khớp mẫu dùng bảng size quần áo theo giới tính.
   - Nút thả tim (yêu thích): hiển thị trạng thái đã chọn nếu Khách hàng đã đăng nhập và đã lưu sản phẩm này vào danh sách yêu thích; ngược lại hiển thị trạng thái chưa chọn.
   - Các lựa chọn kích cỡ (size) của sản phẩm. Ban đầu không chọn sẵn size, kể cả khi chỉ có một size.
   - Khoảng giá ban đầu: từ giá size thấp nhất đến giá size cao nhất trong tập các biến thể có giá bán hợp lệ (`variant_sell_price > 0`), độc lập với tình trạng tồn kho (biến thể hết hàng vẫn tham gia tính giá; biến thể chưa có giá không tham gia tính giá). Nếu mọi size hợp lệ cùng mức giá, hiển thị một mức giá duy nhất. Nếu sản phẩm có chương trình khuyến mãi theo sản phẩm còn hiệu lực (UC-28), hệ thống hiển thị đồng thời khoảng giá gốc và khoảng giá sau giảm.
   - Bộ chọn số lượng (mặc định là 1) và nút "Thêm vào giỏ hàng".
   - Khối “Sobie đề xuất cho bạn” hiển thị tối đa bốn sản phẩm Đang bán có ít nhất một biến thể có giá bán hợp lệ. Hệ thống ưu tiên sản phẩm có chung ít nhất một bộ sưu tập với sản phẩm đang xem. Nếu chưa đủ bốn, hệ thống bổ sung sản phẩm cùng giới tính và có chung ít nhất một danh mục với sản phẩm đang xem, sau đó bổ sung sản phẩm cùng giới tính còn lại (không có chung danh mục nào, kể cả sản phẩm chưa thuộc danh mục nào) nếu vẫn còn thiếu. Sản phẩm đang xem chưa thuộc danh mục nào thì bỏ qua mức cùng danh mục [GD]. Mỗi mức sắp theo `product_id`. Hệ thống loại sản phẩm đang xem và chỉ hiển thị mỗi sản phẩm một lần. Khối được ẩn khi không có sản phẩm phù hợp. Nút “Xem thêm” chờ UC-11.
3. Người dùng chọn size. Hệ thống vô hiệu hóa các size chưa có giá bán hợp lệ.
4. Hệ thống xác định biến thể theo size đã chọn và hiển thị đơn giá của size đó (giá gốc và giá sau giảm nếu có khuyến mãi).
5. Hệ thống đọc dữ liệu tồn kho của biến thể (`catalog.variant.variant_quantity`) trong module catalog và hiển thị tình trạng "Còn hàng" (khi tồn kho > 0). Bộ chọn số lượng giới hạn giá trị tối đa không vượt quá số lượng tồn kho khả dụng của biến thể.
6. Người dùng chọn số lượng mong muốn (mặc định là 1) và bấm nút "Thêm vào giỏ hàng".
7. Hệ thống gửi yêu cầu thêm biến thể và số lượng vào giỏ hàng sang module shopping (UC-18). Khi UC-18 phản hồi thành công, hệ thống hiển thị thông báo "Đã thêm vào giỏ hàng" và cập nhật số lượng trên biểu tượng giỏ hàng ở thanh điều hướng.

## Alternative Flows
- **2a. Khách hàng thả tim hoặc bỏ thả tim sản phẩm:** Khách hàng đã đăng nhập bấm nút thả tim trên trang chi tiết; hệ thống lưu hoặc xóa sản phẩm khỏi danh sách yêu thích qua module shopping (UC-38) và chuyển đổi trạng thái hiển thị của nút tim tương ứng.
- **2b. Khách vãng lai bấm nút thả tim:** Người dùng chưa đăng nhập bấm nút thả tim; hệ thống chuyển hướng tới trang Đăng nhập (UC-02) kèm tham số đường dẫn nội bộ an toàn `return_url` trỏ về trang chi tiết sản phẩm hiện tại. Sau khi đăng nhập thành công, hệ thống chuyển hướng người dùng quay lại đúng trang chi tiết sản phẩm đang xem, KHÔNG tự động thực hiện thích/bỏ thích và không tự tạo `wishlist_item`. Trạng thái hiển thị của nút tim được tải theo dữ liệu thực tế của tài khoản (hiển thị chưa chọn nếu tài khoản chưa từng lưu sản phẩm này, hoặc hiển thị đã chọn nếu tài khoản đã lưu sản phẩm này từ trước theo Main Flow bước 2 / Q4 / AC-17); người dùng có thể chủ động bấm thả tim lại nếu chưa chọn.
- **2c. Sản phẩm chưa có biến thể có giá hợp lệ:** Sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`) nhưng không có biến thể có giá bán hợp lệ (> 0). Hệ thống trả HTTP 200, vẫn hiển thị tên, mô tả và bộ ảnh, để trống khoảng giá, vô hiệu hóa các nút chọn size, bộ chọn số lượng và nút "Thêm vào giỏ hàng", đồng thời hiển thị thông báo "Sản phẩm tạm ngừng kinh doanh".
- **3a. Đổi size hoặc bỏ chọn size:** Người dùng có thể bấm một size khả dụng khác để đổi lựa chọn, hoặc bấm lại size đang chọn để bỏ chọn, kể cả khi chỉ có một size. Khi bỏ chọn, giá quay về khoảng giá ban đầu và tồn kho của biến thể trở về trạng thái chưa xác định.
- **5a. Biến thể đã chọn hết hàng:** Size có giá và tồn kho = 0 vẫn chọn được ở hàng size chính và khung mua hàng nổi. Ô vuông chỉ hiển thị chữ size ở giữa và đường chéo mảnh từ góc dưới trái lên góc trên phải. Trạng thái “Tạm hết hàng” có trong nhãn trợ năng và chú thích khi di chuột. Khi người dùng chọn size này, hệ thống hiển thị thông báo "Tạm hết hàng", vô hiệu hóa bộ chọn số lượng và nút "Thêm vào giỏ hàng", đồng thời đổi nhãn nút thành "Tạm hết hàng". Size chưa có giá vẫn bị vô hiệu hóa và hiển thị ô không có đường chéo.
- **6a. Bấm thêm vào giỏ khi chưa chọn size:** Hệ thống giữ nguyên trang và giỏ hàng, đồng thời hiển thị thông báo "Vui lòng chọn size".
- **6b. Nhập số lượng mua không hợp lệ hoặc đổi biến thể:**
  - Nếu người dùng nhập số lượng bằng tay ≤ 0, chuỗi rỗng, chữ cái, hoặc số thập phân thì hệ thống tự động đưa về 1.
  - Nếu người dùng nhập số lượng lớn hơn tồn kho khả dụng của biến thể, hệ thống tự động điều chỉnh số lượng về bằng số lượng tồn kho tối đa của biến thể đó và hiển thị thông báo cảnh báo.
  - Khi người dùng đổi sang biến thể khác có tồn kho thấp hơn số lượng đang chọn: nếu biến thể mới có tồn kho > 0, hệ thống tự động giảm số lượng về bằng tồn kho của biến thể mới; nếu biến thể mới có tồn kho = 0, hệ thống áp dụng Alternative Flow 5a (vô hiệu hóa ô số lượng và nút thêm giỏ).
- **7a. Module shopping từ chối thêm vào giỏ hàng:** Module shopping (UC-18) từ chối yêu cầu (do số lượng trong giỏ hàng cộng dồn vượt quá tồn kho hiện tại hoặc biến thể vừa hết hàng); hệ thống giữ nguyên trang chi tiết, hiển thị thông báo lỗi từ UC-18 (ví dụ: "Chỉ còn N sản phẩm") và không cập nhật số lượng giỏ hàng trên thanh điều hướng.

## Exceptions
- **E1. Sản phẩm không tồn tại hoặc Ngừng bán:** Người dùng truy cập mã sản phẩm không tồn tại trong hệ thống hoặc sản phẩm có `product_status = INACTIVE`; hệ thống hiển thị trang thông báo lỗi "Không tìm thấy sản phẩm" (HTTP 404), dùng chung template trang 404 storefront của UC-13 E1.4.

## Postconditions
- Trang chi tiết sản phẩm được hiển thị; dữ liệu của sản phẩm và biến thể trong cơ sở dữ liệu không thay đổi.
- Trường hợp người dùng thêm vào giỏ hàng thành công: giỏ hàng được cập nhật thêm dòng sản phẩm theo UC-18 (lưu ở `localStorage` đối với Khách vãng lai, hoặc lưu vào database đối với Khách hàng).
- Trường hợp Khách hàng thả tim: danh sách yêu thích của Khách hàng được cập nhật tương ứng theo UC-38.

## Acceptance Criteria

### AC-1: Hiển thị thông tin ban đầu của sản phẩm
Given: sản phẩm A ở trạng thái Đang bán, có tên, mô tả, bộ ảnh gồm 3 ảnh và các size S, M; giá size S = 300.000đ, size M = 320.000đ, không có khuyến mãi
When: người dùng mở trang chi tiết sản phẩm A
Then: hệ thống hiển thị tên, mô tả, 3 ảnh theo thứ tự và các nút chọn size (S, M) ở trạng thái chưa chọn
And: khoảng giá hiển thị là "300.000đ - 320.000đ"
And: nút "Thêm vào giỏ hàng" hiển thị bình thường, số lượng mặc định là 1

### AC-2: Bảng size theo giới tính
Given: có sản phẩm Đang bán thuộc các giới tính Nữ, Nam, Trẻ em, có sản phẩm cùng giới tính thuộc các danh mục hoặc bộ sưu tập khác nhau và có sản phẩm có hướng dẫn riêng theo mẫu tên
When: người dùng lần lượt mở trang chi tiết của từng sản phẩm
Then: trang đồ bơi hiển thị bảng size dùng chung theo giới tính. Sản phẩm cùng giới tính dùng cùng bảng số đo ở mọi danh mục và bộ sưu tập
And: mẫu tên xác định hướng dẫn riêng độc lập với danh mục. Kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô và balo không có bảng hoặc liên kết hướng dẫn size. Nếu có số đo vòng đầu, nội dung đó xuất hiện trong mô tả sản phẩm.

### AC-3: Bộ ảnh hiển thị theo thứ tự
Given: sản phẩm A có 3 ảnh với thứ tự hiển thị `gallery_order_no` lần lượt là 1, 2, 3
When: người dùng mở trang chi tiết sản phẩm A
Then: các ảnh được hiển thị đúng thứ tự 1, 2, 3 và ảnh có thứ tự 1 được hiển thị làm ảnh chính

### AC-4: (bỏ: không còn thuộc tính màu)

### AC-5: Cập nhật giá theo size
Given: sản phẩm A có giá size S = 300.000đ, size M = 320.000đ
When: người dùng bấm chọn size M
Then: đơn giá hiển thị trên trang được cập nhật thành 320.000đ

### AC-6: (bỏ: không còn thuộc tính màu)

### AC-7: Hiển thị khoảng giá ban đầu khi có khuyến mãi theo sản phẩm
Given: sản phẩm A có khuyến mãi giảm 10% còn hiệu lực, size S giá gốc 300.000đ (sau giảm 270.000đ), size M giá gốc 320.000đ (sau giảm 288.000đ)
When: người dùng mở trang chi tiết sản phẩm A (chưa chọn size)
Then: khoảng giá gốc hiển thị là "300.000đ - 320.000đ" (gạch ngang)
And: khoảng giá sau giảm hiển thị là "270.000đ - 288.000đ" kèm nhãn "-10%"

### AC-8: Hiển thị đơn giá sau khuyến mãi khi chọn size cụ thể
Given: sản phẩm A có khuyến mãi theo sản phẩm giảm 10% còn hiệu lực, size M có giá gốc 320.000đ (giá sau giảm là 288.000đ)
When: người dùng chọn size M trên trang chi tiết sản phẩm A
Then: hệ thống hiển thị giá gốc gạch ngang 320.000đ và giá sau giảm 288.000đ kèm nhãn giảm "-10%"

### AC-9: Vô hiệu hóa size INACTIVE
Given: sản phẩm A có size S ở trạng thái ACTIVE và có giá hợp lệ, size M ở trạng thái INACTIVE
When: người dùng mở trang chi tiết sản phẩm A
Then: nút size S khả dụng và nút size M bị vô hiệu hóa

### AC-10: Vô hiệu hóa size chưa có giá
Given: sản phẩm A có hai size ACTIVE, size S có giá hợp lệ và size M chưa có giá
When: người dùng mở trang chi tiết sản phẩm A
Then: nút size S khả dụng và nút size M bị vô hiệu hóa

### AC-11: Biến thể còn hàng
Given: biến thể size M của sản phẩm A có tồn kho khả dụng = 5
When: người dùng chọn size M
Then: hệ thống hiển thị tình trạng "Còn hàng"
And: bộ chọn số lượng cho phép chọn tối đa 5 sản phẩm
And: nút "Thêm vào giỏ hàng" sẵn sàng hoạt động

### AC-12: Biến thể hết hàng
Given: biến thể size L của sản phẩm A có tồn kho = 0
When: người dùng chọn size L
Then: hệ thống hiển thị tình trạng "Tạm hết hàng"
And: bộ chọn số lượng và nút "Thêm vào giỏ hàng" bị vô hiệu hóa, nhãn nút chuyển thành "Tạm hết hàng"

### AC-13: Nhắc nhở khi chưa chọn size
Given: người dùng đang xem sản phẩm A và chưa chọn size
When: người dùng bấm nút "Thêm vào giỏ hàng"
Then: hệ thống không thêm sản phẩm vào giỏ hàng
And: hiển thị thông báo nhắc nhở "Vui lòng chọn size"

### AC-14: Giới hạn và tự động điều chỉnh số lượng mua theo tồn kho
Given: biến thể size S có tồn kho khả dụng = 3
When: người dùng chọn size S và nhập số lượng mua là 5 vào ô số lượng
Then: hệ thống tự động điều chỉnh số lượng về 3 và thông báo "Số lượng mua tối đa là 3"
When: người dùng nhập số lượng là 0, chuỗi rỗng, chữ cái "abc" hoặc số thập phân "2.5"
Then: hệ thống tự động điều chỉnh số lượng về 1
Given: người dùng đang chọn size M có tồn kho khả dụng = 10, số lượng mua đang chọn là 5
When: người dùng chuyển sang chọn size S có tồn kho khả dụng = 2
Then: hệ thống tự động điều chỉnh số lượng mua từ 5 giảm về 2 và thông báo "Số lượng đã được điều chỉnh về mức tồn kho tối đa (2)"
Given: người dùng đang chọn size M có tồn kho khả dụng = 10, số lượng mua đang chọn là 3
When: người dùng chuyển sang chọn size L có tồn kho = 0
Then: hệ thống hiển thị tình trạng "Tạm hết hàng", vô hiệu hóa bộ chọn số lượng và vô hiệu hóa nút "Thêm vào giỏ hàng" (áp dụng Alternative Flow 5a)

### AC-15: Thêm vào giỏ hàng thành công
Given: biến thể size S có tồn kho khả dụng = 5, người dùng đã chọn số lượng là 2
When: người dùng bấm "Thêm vào giỏ hàng" và module shopping (UC-18) phản hồi thêm thành công
Then: hệ thống hiển thị thông báo "Đã thêm vào giỏ hàng"
And: số lượng hiển thị trên biểu tượng giỏ hàng ở thanh điều hướng được cập nhật tăng thêm 2

### AC-16: Module shopping từ chối do vượt tồn kho giỏ hàng
Given: biến thể size S có tồn kho khả dụng = 2, trong giỏ hàng hiện tại của người dùng đã có sẵn 2 sản phẩm size S
When: người dùng chọn số lượng 1 trên trang chi tiết và bấm "Thêm vào giỏ hàng"
Then: module shopping (UC-18) từ chối yêu cầu với lỗi vượt tồn kho
And: hệ thống hiển thị thông báo lỗi "Chỉ còn 2 sản phẩm"
And: số lượng trên biểu tượng giỏ hàng không thay đổi
And: bộ chọn số lượng giới hạn theo tồn kho khả dụng trừ số lượng size đó đã có trong giỏ

### AC-17: Khách hàng đã thích sản phẩm khi mở trang chi tiết
Given: Khách hàng đang đăng nhập và sản phẩm A đã có trong danh sách yêu thích của Khách hàng
When: Khách hàng mở trang chi tiết sản phẩm A
Then: nút thả tim hiển thị ở trạng thái đã chọn (active/đỏ)

### AC-18: Khách hàng thả tim và bỏ thả tim từ trang chi tiết
Given: Khách hàng đang đăng nhập, sản phẩm A chưa có trong danh sách yêu thích
When: Khách hàng bấm nút thả tim trên trang chi tiết sản phẩm A
Then: sản phẩm A được thêm vào danh sách yêu thích của Khách hàng (UC-38)
And: nút thả tim chuyển sang trạng thái đã chọn (active/đỏ)
When: Khách hàng bấm lại nút thả tim lần nữa
Then: sản phẩm A được xóa khỏi danh sách yêu thích
And: nút thả tim trở về trạng thái chưa chọn

### AC-19: Khách vãng lai bấm nút thả tim và quay lại trang sau khi đăng nhập
Given: người dùng chưa đăng nhập (Khách vãng lai) đang ở trang chi tiết sản phẩm A
When: người dùng bấm nút thả tim
Then: hệ thống chuyển hướng người dùng tới trang Đăng nhập (UC-02) kèm tham số đường dẫn nội bộ an toàn `return_url` trỏ về trang chi tiết sản phẩm A

Scenario: Tài khoản sau khi đăng nhập chưa từng lưu sản phẩm A trong danh sách yêu thích
Given: người dùng thực hiện đăng nhập thành công vào tài khoản mà sản phẩm A chưa nằm trong danh sách yêu thích của tài khoản này
When: hệ thống chuyển hướng người dùng quay lại trang chi tiết sản phẩm A theo `return_url`
Then: hệ thống KHÔNG tự động thực hiện thao tác thích hay tạo bản ghi `wishlist_item` mới chỉ vì đăng nhập
And: nút thả tim hiển thị ở trạng thái chưa chọn
And: người dùng có thể chủ động bấm nút thả tim lại để thêm sản phẩm A vào danh sách yêu thích

Scenario: Tài khoản sau khi đăng nhập đã lưu sản phẩm A trong danh sách yêu thích từ trước
Given: người dùng thực hiện đăng nhập thành công vào tài khoản mà sản phẩm A đã được lưu trong danh sách yêu thích từ trước đó
When: hệ thống chuyển hướng người dùng quay lại trang chi tiết sản phẩm A theo `return_url`
Then: hệ thống bảo toàn danh sách yêu thích cũ, không tự ý xóa hay reset trạng thái yêu thích
And: nút thả tim hiển thị ở trạng thái đã chọn (active/đỏ theo Main Flow bước 2, Q4 và AC-17)

### AC-20: Sản phẩm không tồn tại hoặc Ngừng bán
Given: sản phẩm B ở trạng thái Ngừng bán (`product_status = INACTIVE`) hoặc mã sản phẩm không tồn tại
When: người dùng truy cập vào trang chi tiết của sản phẩm B
Then: hệ thống hiển thị trang thông báo lỗi "Không tìm thấy sản phẩm" (404)

### AC-21: Bỏ chọn size (Toggle unselect)
Given: người dùng đang chọn size S của sản phẩm A
When: người dùng bấm lại vào nút size S
Then: sản phẩm trở về trạng thái chưa chọn size, tồn kho của biến thể chưa xác định và giá hiển thị quay về khoảng giá ban đầu
And: người dùng có thể bỏ chọn size ngay cả khi sản phẩm chỉ có một size

### AC-22: Tính khoảng giá ban đầu trên tập biến thể có giá hợp lệ
Given: sản phẩm A đang bán có khuyến mãi giảm 10% còn hiệu lực
And: size S chưa có giá (tồn kho 5)
And: size M có giá 200.000đ (sau giảm 180.000đ) ở trạng thái ACTIVE nhưng tồn kho = 0
And: size L có giá 250.000đ (sau giảm 225.000đ) ở trạng thái ACTIVE có tồn kho 10
When: người dùng mở trang chi tiết sản phẩm A (chưa chọn size)
Then: khoảng giá gốc ban đầu hiển thị là "200.000đ - 250.000đ" (size S chưa có giá không tham gia tính giá. Size M hết hàng vẫn tham gia tính giá)
And: khoảng giá sau giảm hiển thị là "180.000đ - 225.000đ" kèm nhãn "-10%"
When: người dùng chọn size M
Then: đơn giá gốc hiển thị là 200.000đ và giá sau giảm là 180.000đ
When: người dùng bấm bỏ chọn size M (toggle unselect)
Then: hiển thị quay trở lại khoảng giá gốc "200.000đ - 250.000đ" và giá sau giảm "180.000đ - 225.000đ"

### AC-23: Truy cập URL trực tiếp của sản phẩm cha ACTIVE nhưng không có biến thể hợp lệ
Given: sản phẩm B ở trạng thái Đang bán (`product_status = ACTIVE`) nhưng không có biến thể nào có giá bán hợp lệ (> 0)
When: người dùng truy cập trực tiếp vào URL trang chi tiết sản phẩm B
Then: hệ thống trả về mã trạng thái HTTP 200 (không trả về lỗi 404 như Exception E1)
And: hệ thống vẫn hiển thị tên, mô tả và bộ ảnh của sản phẩm B
And: không hiển thị khoảng giá bán
And: tất cả các nút chọn size, bộ chọn số lượng và nút "Thêm vào giỏ hàng" đều bị vô hiệu hóa (disabled)
And: hiển thị thông báo "Sản phẩm tạm ngừng kinh doanh"

## Dependencies
- **Upstream UC:** UC-02 Đăng nhập, UC-14 Quản lý sản phẩm, UC-15 Quản lý biến thể, UC-16 Quản lý giá bán theo size, UC-28 Quản lý khuyến mãi theo sản phẩm
- **Downstream UC:** UC-18 Quản lý giỏ hàng, UC-38 Quản lý danh sách yêu thích
- **External Systems:** Không có

## Notes
- Thẻ trong khối Sản phẩm liên quan có khung thêm nhanh theo UC-18 1a.
- Giá sau khuyến mãi theo sản phẩm lấy từ module promotion (UC-28): `giá sau giảm = giá gốc × (100% − % giảm)`, làm tròn `ROUND_HALF_UP` về số nguyên VND theo BR-004 và AGENTS.md.
- AC-7 và AC-8 chờ module promotion được triển khai. Phần giá sau giảm trong AC-22 có cùng phụ thuộc.
- Tồn kho của biến thể lấy từ cột `catalog.variant.variant_quantity` thuộc module catalog (bỏ `inventory.stock`, developer chốt 06/12/2026).
- Giỏ hàng và danh sách yêu thích giao tiếp qua service công khai của module shopping (UC-18, UC-38).
- Out of Scope (BR-GIAIDOAN1): đánh giá sản phẩm (để giai đoạn 2).

### Quyết định đã chốt
- Bộ ảnh (gallery) gắn theo sản phẩm và có thứ tự hiển thị (theo ERD, đã chốt 15/11/2026).
- Giá bán đổi theo size (đã chốt 15/11/2026).
- Có chức năng thả tim lưu sản phẩm vào danh sách yêu thích (đã chốt 15/11/2026, UC-38).
- Mẫu tên sản phẩm xác định phần biên tập và hướng dẫn size riêng. Các trường hợp còn lại dùng bảng size theo giới tính Nữ, Nam hoặc Trẻ em.
- Size chưa có giá hợp lệ vẫn hiển thị và bị vô hiệu hóa (UC-12-Q1, cập nhật 29/11/2026).
- Khi chưa chọn size, hiển thị khoảng giá min - max (kèm giá sau giảm nếu có khuyến mãi). Chọn size sẽ hiển thị đơn giá của size đó (UC-12-Q2, cập nhật 29/11/2026).
- Tập biến thể tính khoảng giá min - max ban đầu chỉ gồm biến thể có `variant_sell_price > 0`, kể cả biến thể hết hàng. Bỏ chọn size đưa giá về khoảng ban đầu (đã chốt 23/11/2026, phê duyệt liên UC theo UC-10-Q9/Q10/Q11 và UC-14-Q10).
- Tồn kho hiển thị nhãn "Còn hàng" hoặc "Tạm hết hàng". Bộ chọn số lượng giới hạn theo tồn kho khả dụng. Khi hết hàng, vô hiệu hóa nút thêm giỏ và đổi nhãn nút thành "Tạm hết hàng" (UC-12-Q3, cập nhật 29/11/2026).
- Nút thả tim: hiển thị trạng thái đã chọn nếu Khách hàng đã đăng nhập và đã thích sản phẩm; Khách vãng lai bấm tim chuyển hướng sang trang đăng nhập và quay lại trang chi tiết sau khi đăng nhập (đã chốt 22/11/2026, UC-12-Q4).
- Khi có size còn hàng, nút "Thêm vào giỏ hàng" vẫn bấm được lúc chưa chọn size để hiển thị "Vui lòng chọn size" (UC-12-Q5, đồng bộ AC-13 ngày 29/11/2026).
- Bấm size khác để đổi lựa chọn hoặc bấm lại size đang chọn để bỏ chọn, kể cả khi chỉ có một size (UC-12-Q6b, cập nhật 29/11/2026).
- Xử lý số lượng mua không hợp lệ và đổi biến thể: tự động đưa về 1 nếu nhập ≤ 0, chuỗi rỗng, chữ cái hoặc số thập phân; tự động đưa về tồn kho tối đa nếu vượt tồn; tự giảm về tồn kho mới khi đổi biến thể; khi đổi sang biến thể tồn kho 0 thì vô hiệu hóa ô số lượng và nút thêm giỏ (áp dụng 5a); kết quả thêm vào giỏ phụ thuộc service UC-18 (đã chốt 22/11/2026, UC-12-Q7).
- Khách vãng lai bấm nút thả tim: chuyển sang trang đăng nhập (UC-02) kèm tham số `return_url` nội bộ an toàn; sau đăng nhập thành công quay lại trang chi tiết, hệ thống KHÔNG tự động thực hiện thích/bỏ thích và không tự tạo `wishlist_item` mới. Trạng thái nút tim hiển thị theo đúng dữ liệu thực tế của tài khoản (chưa chọn nếu tài khoản chưa từng lưu A, hoặc đã chọn nếu tài khoản đã lưu A từ trước theo Main 2/Q4/AC-17), bảo toàn trạng thái cũ không bị reset (đã chốt 23/11/2026, developer duyệt Phương án A tại UC-12-Q8 và làm rõ ràng buộc fixture/trạng thái; khớp UC-38 Flow 1b).
- Xử lý URL trực tiếp khi sản phẩm cha ACTIVE nhưng không còn biến thể có giá > 0: trả về mã trạng thái HTTP 200 (khác Exception E1 trả về HTTP 404 khi sản phẩm cha INACTIVE hoặc không tồn tại); vẫn mở trang chi tiết hiển thị tên, mô tả, bộ ảnh nhưng không hiển thị khoảng giá bán, vô hiệu hóa toàn bộ nút chọn size và mua hàng, đồng thời hiển thị thông báo "Sản phẩm tạm ngừng kinh doanh" (đã chốt 23/11/2026, developer duyệt Phương án 1 tại UC-12-Q9b và làm rõ HTTP 200/cấm lấp giá).

### Giả định [GD]
- [GD] Cần xác nhận câu “Sản phẩm chưa có mô tả.” khi `product_description` trống.
- Khối đề xuất xét cùng danh mục khi hai sản phẩm có cùng `product_category_key`. Ưu tiên chung bộ sưu tập, rồi cùng giới tính và danh mục, rồi cùng giới tính.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): ảnh theo sản phẩm (theo ERD), chốt giá theo size chung cho mọi màu, thêm nút thả tim dẫn tới UC-38
- v3 (2026-11-15): chốt bảng size chung cố định cho cả cửa hàng; thêm AC-2, đánh số lại AC
- v4 (2026-11-22): chốt UC-12-Q1 -> Q5: hoàn thiện xử lý tổ hợp không tồn tại/ngừng bán, khoảng giá ban đầu, quy tắc tồn kho & số lượng mua, đồng bộ wishlist và hành vi nút thêm giỏ hàng; hoàn thiện Main Flow, Alternative Flows (2a, 2b, 3a, 5a, 6a, 6b), Exception E1 và bổ sung AC-11 đến AC-15
- v5 (2026-11-22): rà soát theo phản hồi của Coordinator: chuyển Status draft, gắn [GD] và bổ sung câu hỏi mở UC-12-Q6, UC-12-Q7; chuẩn hóa ranh giới gọi UC-18 ở bước 7 và Flow 7a; bổ sung AC cho khoảng giá khuyến mãi, chọn size trước, trạng thái tim ban đầu, phản hồi giỏ hàng thành công / từ chối (tổng cộng 20 ACs)
- v6 (2026-11-22): developer phê duyệt chốt UC-12-Q6 và UC-12-Q7; hoàn thiện Alternative Flow 3a, 6b; mở rộng AC-14 (thập phân, chữ cái, đổi biến thể sang tồn kho thấp hơn và tồn kho 0); bổ sung AC-21 (Toggle unselect và đổi tổ hợp); cập nhật Quyết định đã chốt; gỡ bỏ toàn bộ nhãn [GD]; chuyển Status sang ready
- v7 (2026-11-23): developer chính thức phê duyệt Phương án 1 cho UC-12-Q6b: chốt cơ chế Toggle Unselect thuần túy (giữ nghiêm ngặt Q1 disabled, không cho bấm trực tiếp vào nút đang bị vô hiệu hóa); đồng bộ quyết định liên UC-12/UC-15 (INACTIVE giữ hiển thị nhưng disabled); gỡ bỏ toàn bộ nhãn [GD]; chuyển Status sang ready
- v8 (2026-11-23): mở đợt rà soát logic vòng 2 theo yêu cầu Coordinator: chuyển Status draft, gắn [GD] tại Flow 2b, AC-19 và mở câu hỏi UC-12-Q8 (phát hiện #7: hành vi sau đăng nhập của khách vãng lai) và UC-12-Q9 (phối hợp #2 với UC-10: tập biến thể tính khoảng giá min-max)
- v9 (2026-11-23): đồng bộ tập biến thể tính giá min-max theo phê duyệt liên UC ngày 23/11/2026 tại Codex (chỉ variant ACTIVE có giá > 0, độc lập với tồn kho); bổ sung AC-22 kiểm chứng fixture giá ACTIVE/INACTIVE/tồn kho; giữ Status draft chờ developer trả lời Q8 và Q9b
- v10 (2026-11-23): developer chính thức phê duyệt Phương án A cho UC-12-Q8 (khách vãng lai đăng nhập xong quay lại trang chi tiết, nút tim chưa chọn, tự bấm tim lại) và Phương án 1 cho UC-12-Q9b (URL trực tiếp của sản phẩm cha ACTIVE nhưng toàn bộ variant INACTIVE: mở trang chi tiết nhưng hiển thị "Sản phẩm tạm ngừng kinh doanh", vô hiệu hóa đặt hàng); bổ sung Alternative Flow 2c và AC-23; gỡ bỏ toàn bộ nhãn [GD]; chuyển Status sang ready
- v11 (2026-11-23): tinh chỉnh theo phản hồi của Coordinator Codex: làm rõ 2 kịch bản tại AC-19 (chưa lưu thì hiển thị chưa chọn & không auto-like; đã lưu từ trước thì hiển thị đã chọn theo Q4/AC-17); bổ sung rõ mã HTTP 200 và cấm lấp giá từ INACTIVE tại Alternative Flow 2c và AC-23; phân biệt rõ với Exception E1 (HTTP 404); giữ Status ready
- v12 (2026-11-29): lựa chọn biến thể theo size, bỏ chọn sẵn, dùng bảng size theo dòng sản phẩm và nhãn "Tạm hết hàng". Ghi phụ thuộc promotion và giới hạn số lượng mua sau khi giỏ từ chối do vượt tồn.
- v13 (2026-11-29): lấy mô tả từ `product_description`. Thêm khối đề xuất ưu tiên cùng bộ sưu tập và bổ sung theo giới tính, danh mục. Nút “Xem thêm” chờ UC-11.
- v14 (2026-11-29): chốt điều kiện có biến thể ACTIVE có giá bán hợp lệ và bổ sung mức đề xuất cùng giới tính ở danh mục khác. Hiển thị ô size hết hàng bằng đường chéo ở hàng size chính và khung mua hàng nổi.
- v15 (2026-12-03): E1 dùng chung template trang 404 storefront của UC-13 E1.4 (developer chốt).
- v16 (2026-12-03): thay bảng theo dòng sản phẩm bằng ba bảng dùng chung theo giới tính và cập nhật AC-2.
- v17 (2026-12-03): thêm khung thêm nhanh vào thẻ sản phẩm liên quan theo UC-18 1a (Lượt E).
- v18 (2026-12-06): sản phẩm thuộc 0..N danh mục; khối đề xuất xét "cùng danh mục" theo chung ít nhất một danh mục.
- v19 (2026-12-06): tồn kho biến thể đọc từ `catalog.variant.variant_quantity` trong module catalog thay cho `inventory.stock` qua service inventory (Main Flow bước 5, Notes).
- v20 (2026-12-10): Chọn hướng dẫn theo mẫu tên sản phẩm, chuyển số đo vòng đầu vào mô tả. Quyết định này thay thế quy tắc 06/12/2026 về sản phẩm thuộc 0..N danh mục.

### AC-BUDGET — Tag khuyến mãi theo size và ngân sách

Thẻ sản phẩm chỉ bật tag khi có ít nhất một size đồng thời có giá dương, tồn khả dụng dương và đủ ngân sách giảm một đơn vị theo khuyến mãi đang có hiệu lực. So sánh số dư với chênh lệch giữa giá gốc và giá sau giảm đã làm tròn. Giá cơ sở vẫn là giá thấp nhất trong các size có giá dương. Nếu không có size đủ điều kiện ở giá này nhưng size khác đủ, hiện “Giảm theo size” cùng giá gốc, không gạch giá. Không đổi quy tắc sắp xếp, lọc size hoặc nhãn hết hàng.

Với S giá 20.000 ₫ và L giá 40.000 ₫, giảm 50%, kiểm tra các trường hợp sau.

| Tồn S / L | Số dư | Kết quả trên thẻ |
|---|---:|---|
| 1 / 1 | 10.000 ₫ | Giá 10.000 ₫ và tag -50% |
| 1 / 1 | 9.999 ₫ | Giá gốc, không tag |
| 0 / 1 | 10.000 ₫ | Giá gốc, không tag |
| 0 / 1 | 20.000 ₫ | Giá gốc 20.000 ₫ và tag “Giảm theo size” |
| 0 / 0 | 20.000 ₫ | Giá gốc, chỉ nhãn hết hàng |

Sau khi đặt hoặc hủy đơn làm thay đổi ngân sách, lần tải kế tiếp phải phản ánh số dư mới kể cả khi số dư vẫn dương và đơn dùng ưu đãi khác cùng chiến dịch.

Trên trang chi tiết, nếu chỉ một số giá đủ ngân sách, trước khi chọn size hiện khoảng giá gốc và tag “Giảm theo size” nếu có size đủ điều kiện. Khi chọn size, xét ngân sách riêng cho giá đó. Với tồn 1 / 1 và số dư 10.000 ₫, chọn S → L → S phải lần lượt thấy 10.000 ₫ → 40.000 ₫ → 10.000 ₫. L không có giá gạch ngang hoặc tag. Size hết hàng không bật tag. Giữ cách tính khoảng giá AC-22 khi mọi giá đều đủ ngân sách.
