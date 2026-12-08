# UC-10: Xem sản phẩm theo danh mục

## Metadata
- **ID:** UC-10
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Khách vãng lai, Khách hàng

## Trigger
Người dùng chọn danh mục, bộ sưu tập hoặc nhóm phụ kiện từ menu/trang chủ, hoặc mở trực tiếp trang tìm kiếm với tham số tương ứng, ví dụ `/api/v1/catalog/search?category=<tên>`.

## Preconditions
- Website đang hoạt động.

## Main Flow
1. Người dùng mở `GET /api/v1/catalog/search` (UC-11) với `category=<tên>`, `collection=<tên>` hoặc `category=Phụ kiện&group=<slug>`. Các tên trong liên kết được mã hóa trên URL.
2. Hệ thống so khớp tên theo quy tắc chuẩn hóa của cơ sở dữ liệu. Nếu có tên danh mục không tồn tại, xử lý theo E1 và tiếp tục bước 3.
3. Hệ thống truy vấn danh sách sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`) thỏa các tiêu chí duyệt hợp lệ. Trong danh sách này, nếu có từng sản phẩm không có bất kỳ biến thể `variant_status = ACTIVE` có giá bán hợp lệ (> 0) nào thì hệ thống tự động loại trừ (tạm ẩn) sản phẩm đó theo Exception E4. Việc loại trừ này được thực hiện TRƯỚC KHI tính tổng số sản phẩm, tổng số trang và lấy dữ liệu phân trang. Nếu sau khi loại trừ không còn sản phẩm Đang bán hợp lệ nào, chuyển sang Alternative Flow 3a.
4. Trước khi phân trang, hệ thống ưu tiên sản phẩm còn hàng (có biến thể ACTIVE với giá > 0 và tồn kho > 0). Trong mỗi nhóm tồn kho, dùng tiêu chí đã chọn, mặc định là `product_created_at DESC`. Khóa phụ cuối cùng là `product_id ASC`.
5. Hệ thống hiển thị trang 1 với số sản phẩm mỗi trang cố định là 12, kèm điều khiển phân trang (danh sách trang, nút Trước/Sau) và tổng số sản phẩm tìm thấy.
6. Trang "Tìm kiếm nâng cao" hiển thị Giới tính, Danh mục, Bộ sưu tập và khoảng giá. Các checkbox Danh mục và Bộ sưu tập tương ứng với tên hợp lệ trong `category` và `collection` được chọn sẵn. Khi chỉ chọn danh mục "Phụ kiện", hệ thống hiển thị lựa chọn Nhóm phụ kiện, gồm "Tất cả" và các nhóm theo slug.
7. Mỗi sản phẩm trong danh sách được hiển thị dưới dạng thẻ gồm:
   - Ảnh đại diện của sản phẩm (lấy ảnh có thứ tự `gallery_order_no = 1` trong gallery).
   - Tên sản phẩm.
   - Giá bán: hiển thị mức giá thấp nhất trong các biến thể Đang bán (`variant_status = ACTIVE`) và có giá hợp lệ (> 0) của sản phẩm. Nếu các size có mức giá khác nhau, hiển thị theo định dạng `Từ <giá thấp nhất>đ`. Nếu tất cả các size cùng mức giá, hiển thị `<giá>đ`.
   - Giá sau khuyến mãi theo sản phẩm (nếu sản phẩm đang có khuyến mãi theo sản phẩm còn hiệu lực từ module `promotion`): hiển thị giá gốc gạch ngang và giá sau giảm `Từ <giá thấp nhất sau giảm>đ` (hoặc `<giá sau giảm>đ`), làm tròn số nguyên VND theo quy tắc `ROUND_HALF_UP`.
   - Nhãn "Hết hàng": hiển thị khi tất cả các biến thể Đang bán (`variant_status = ACTIVE`) có giá hợp lệ (> 0) của sản phẩm đều có tồn kho bằng 0 (nghĩa là không còn biến thể ACTIVE nào có giá hợp lệ và có tồn kho khả dụng > 0 để mua được) (`catalog.variant.variant_quantity`, đọc trong module catalog).
8. Người dùng bấm vào một thẻ sản phẩm để chuyển sang màn hình Xem chi tiết sản phẩm (UC-12).

## Alternative Flows
- **3a. Danh mục không có sản phẩm Đang bán:**
  - Điểm xuất phát: Bước 3 trong Main Flow.
  - Điều kiện vào: Không có sản phẩm nào ở trạng thái Đang bán hợp lệ theo tiêu chí duyệt (`total_products = 0`, `total_pages = 0`).
  - Xử lý: Hệ thống hiển thị thông báo "Không có sản phẩm phù hợp". Không hiển thị danh sách sản phẩm và ẩn thanh phân trang (kể cả khi URL có tham số `page`, không sinh trang 0). Kết thúc luồng tại đây.
- **4a. Đổi tiêu chí sắp xếp:**
  - Điểm xuất phát: Bước 4 trong Main Flow.
  - Điều kiện vào: Người dùng chọn một tiêu chí sắp xếp khác từ danh sách lựa chọn: "Giá tăng dần" hoặc "Giá giảm dần".
  - Xử lý: Hệ thống sắp xếp lại danh sách sản phẩm theo giá bán thực tế thấp nhất hiển thị (tính từ các biến thể `variant_status = ACTIVE`, giá sau khuyến mãi nếu có) tăng dần hoặc giảm dần; trường hợp nhiều sản phẩm bằng giá thì luôn sử dụng `product_id` tăng dần làm tiêu chí sắp xếp phụ duy nhất (không đảo chiều `product_id` theo chiều giá) để đảm bảo phân trang tất định, đưa danh sách về trang 1, giữ nguyên các tiêu chí lọc đang chọn. Quay lại bước 5.
- **5a. Chuyển trang:**
  - Điểm xuất phát: Bước 5 trong Main Flow.
  - Điều kiện vào: Danh mục có ít nhất một trang sản phẩm (`total_pages ≥ 1`) và người dùng bấm chọn một số trang cụ thể hoặc nút chuyển trang Trước/Sau hợp lệ (`1 ≤ page ≤ total_pages`).
  - Xử lý: Hệ thống hiển thị danh sách sản phẩm của trang được chọn (tối đa 12 sản phẩm), giữ nguyên các tiêu chí lọc và sắp xếp hiện tại. Tiếp tục bước 6.
- **6a. Lọc sản phẩm:**
  - Điểm xuất phát: Bước 6 trong Main Flow.
  - Điều kiện vào: Người dùng chọn Giới tính, Nhóm phụ kiện hoặc khoảng giá rồi bấm "Áp dụng bộ lọc". Đổi Danh mục hoặc Bộ sưu tập theo luồng 6c.
  - Quy tắc: Danh mục và Bộ sưu tập cho phép chọn nhiều giá trị (OR trong từng tiêu chí). Giới tính và Nhóm phụ kiện mỗi tiêu chí cho phép chọn tối đa một giá trị.
  - Một sản phẩm thuộc 0..N danh mục và 0..N bộ sưu tập. Sản phẩm khớp tiêu chí Danh mục khi thuộc ít nhất một danh mục đã chọn, khớp tiêu chí Bộ sưu tập khi thuộc ít nhất một bộ sưu tập đã chọn. Sản phẩm khớp nhiều giá trị chỉ hiển thị và được đếm một lần. Sản phẩm chưa thuộc danh mục nào không xuất hiện khi lọc theo danh mục.
  - Xử lý: Hệ thống lọc danh sách sản phẩm thỏa mãn đồng thời tất cả các tiêu chí đã chọn (phép VÀ - AND), đưa danh sách về trang 1 và cập nhật lại phân trang cùng tổng số sản phẩm khớp bộ lọc. Quay lại bước 5.
- **6b. Lọc theo size:**
  - Điểm xuất phát: Bước 6 trong Main Flow (trường hợp người dùng chọn tiêu chí Size).
  - Xử lý: Hệ thống hiển thị các sản phẩm có ít nhất một biến thể thuộc size đã chọn, không phân biệt biến thể đó còn hàng hay hết hàng (theo quyết định đã chốt 22/11/2026). Nếu tất cả biến thể `variant_status = ACTIVE` có giá hợp lệ của sản phẩm đều hết hàng, thẻ sản phẩm vẫn hiển thị kèm nhãn "Hết hàng". Quay lại bước 5.
- **6c. Thay đổi danh mục hoặc bộ sưu tập trong bộ lọc:**
  - Điểm xuất phát: Bước 6 trong Main Flow (người dùng chọn hoặc bỏ chọn một checkbox).
  - Xử lý: Form tự gửi về cùng trang tìm kiếm (UC-11), với một tham số `category` hoặc `collection` theo tên cho mỗi checkbox được chọn. Hệ thống giữ các tiêu chí còn lại và sắp xếp, rồi hiển thị trang 1.
- **6d. Bỏ tiêu chí lọc:**
  - Điểm xuất phát: Bước 6 trong Main Flow.
  - Điều kiện vào: Người dùng bấm bỏ chọn một tiêu chí lọc cụ thể hoặc chọn "Xóa bộ lọc".
  - Xử lý: Hệ thống áp dụng các tiêu chí còn lại, đưa danh sách về trang 1 và cập nhật phân trang. Khi bấm "Xóa bộ lọc", hệ thống chỉ giữ `q` và `exclude_accessories`. Quay lại bước 5.
- **6e. Không có sản phẩm khớp bộ lọc:**
  - Điểm xuất phát: Bước 6 trong Main Flow.
  - Điều kiện vào: Sau khi áp dụng bộ lọc, không có sản phẩm nào thỏa mãn đồng thời các tiêu chí đã chọn (`total_products = 0`, `total_pages = 0`).
  - Xử lý: Hệ thống hiển thị thông báo "Không có sản phẩm phù hợp". Thanh phân trang bị ẩn (không sinh trang 0 kể cả khi URL có tham số `page`). Kết thúc luồng tại đây.

## Exceptions
- **E1. Tên danh mục không tồn tại:**
  - Điểm xuất phát: Bước 2 trong Main Flow.
  - Điều kiện vào: Một giá trị `category` không khớp tên danh mục trong cơ sở dữ liệu, kể cả liên kết cũ tới danh mục đã xóa theo UC-17.
  - Xử lý: Hệ thống bỏ qua giá trị đó. Nếu không còn tên danh mục hợp lệ, bỏ tiêu chí Danh mục và tiếp tục theo từ khóa và các bộ lọc hợp lệ còn lại (UC-11 E3).
  - Sản phẩm vẫn xuất hiện khi lọc theo các danh mục còn liên kết nếu đáp ứng điều kiện duyệt ở bước 3.
- **E2. Số trang yêu cầu không hợp lệ hoặc vượt quá tổng số trang:**
  - Điểm xuất phát: Bước 5 trong Main Flow (hoặc khi người dùng truy cập trực tiếp URL có tham số `page`).
  - Xử lý:
    + Khi danh sách có ít nhất một trang (`total_pages ≥ 1`):
      * Nếu `page > total_pages`: Hệ thống hiển thị dữ liệu của trang cuối cùng (`total_pages`).
      * Nếu `page < 1` hoặc tham số `page` không phải số nguyên dương hợp lệ (ví dụ chuỗi ký tự, số âm): Hệ thống hiển thị dữ liệu của trang 1.
    + Khi danh sách rỗng (`total_pages = 0`, do danh mục chưa có sản phẩm hoặc bộ lọc không khớp sản phẩm nào): Hệ thống không áp dụng phân trang, không sinh trang 0, mà chuyển sang hiển thị thông báo rỗng theo Alternative Flow 3a hoặc 6e.
- **E3. Giá trị lọc không tồn tại:**
  - Điểm xuất phát: Bước 6 trong Main Flow (khi tham số lọc trên URL chứa giá trị không hợp lệ).
  - Điều kiện vào: Tên giới tính, size, danh mục hoặc bộ sưu tập trên URL không tồn tại, hoặc slug nhóm phụ kiện không được hỗ trợ.
  - Xử lý: Hệ thống bỏ qua từng giá trị không hợp lệ theo UC-11 E3 và hiển thị danh sách theo các giá trị hợp lệ còn lại.
- **E4. Loại trừ từng sản phẩm Đang bán không có biến thể ACTIVE có giá hợp lệ:**
  - Điểm xuất phát: Bước 3 trong Main Flow.
  - Điều kiện vào: Trong danh sách sản phẩm `product_status = ACTIVE` của danh mục, phát hiện sản phẩm mà tất cả các biến thể đều có `variant_status = INACTIVE` hoặc chưa có biến thể ACTIVE nào có giá bán hợp lệ (> 0).
  - Xử lý: Hệ thống tự động loại trừ (tạm ẩn) từng sản phẩm không đủ điều kiện này khỏi kết quả truy vấn TRƯỚC KHI tính tổng số sản phẩm và phân trang, sau đó tiếp tục xử lý và hiển thị danh sách các sản phẩm hợp lệ còn lại. Luồng duyệt danh mục không bị dừng lại khi có sản phẩm bị loại trừ. Nếu sau khi loại trừ danh mục không còn sản phẩm hợp lệ nào (`total_products = 0`, `total_pages = 0`), hệ thống chuyển sang Alternative Flow 3a (hoặc 6e nếu lọc) hiển thị thông báo rỗng, không sinh trang 0.

## Postconditions
- Danh sách sản phẩm theo danh mục và bộ lọc được hiển thị cho người dùng; dữ liệu sản phẩm và danh mục trong hệ thống không bị thay đổi.

## Lọc khoảng giá (đã chốt 28/11/2026)

- Developer chấp thuận mở rộng bộ lọc trong phiên Codex: hai tham số GET tùy chọn `min_price`, `max_price`, biểu diễn số nguyên VND từ 0 đến 999999999999. Để trống một cận nghĩa là không giới hạn phía đó; hai cận cùng có giá trị phải thỏa `min_price <= max_price`. Dữ liệu không hợp lệ trả HTTP 400.
- Lọc theo mức giá thấp nhất đang hiển thị trên thẻ sản phẩm, lấy từ tập biến thể ACTIVE có giá > 0, không phụ thuộc tồn kho. Khi có tích hợp promotion, dùng cùng mức giá sau giảm đã làm tròn ROUND_HALF_UP như thẻ; không tính một mức giá riêng cho bộ lọc. Đã tích hợp promotion: thẻ, sắp xếp giá và lọc khoảng giá cùng dùng giá sau giảm (dev chốt 03/12/2026).
- Hai cận đều bao gồm giá trị biên. Kết hợp AND với các bộ lọc hiện có và từ khóa khi tìm kiếm. Lọc trước khi đếm tổng số, tính tổng trang và lấy trang 12 sản phẩm; không thay đổi quy tắc sắp xếp hoặc tie-breaker.
- Đổi bộ lọc hoặc sắp xếp quay về trang 1; chuyển trang và đổi danh mục giữ khoảng giá. Xóa bộ lọc bỏ cả hai cận.
- Hai ô nhập và thanh kéo chỉ điều khiển tham số gửi lên server. Miền thanh kéo lấy từ giá thật của tập sản phẩm hợp lệ sau các tiêu chí khác, trước lọc giá; mở rộng miền để giữ cận đã nhập nếu cần. Nếu hai đầu miền bằng nhau thì vô hiệu hóa thanh kéo; vẫn có thể nhập cận bằng ô nhập.

## Acceptance Criteria

### AC-1: Chỉ hiển thị sản phẩm Đang bán của danh mục
Given: danh mục "Bikini" có 3 sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`, đều có ít nhất một biến thể `variant_status = ACTIVE` có giá bán hợp lệ) và 1 sản phẩm ở trạng thái Ngừng bán (`product_status = INACTIVE`)
When: người dùng mở danh mục "Bikini"
Then: chỉ 3 sản phẩm Đang bán được hiển thị trong danh sách
And: sản phẩm Ngừng bán không xuất hiện

### AC-2: Phân trang cố định 12 sản phẩm mỗi trang
Given: danh mục "Đồ bơi một mảnh" có 30 sản phẩm Đang bán (`product_status = ACTIVE` và đều có biến thể `variant_status = ACTIVE` có giá bán hợp lệ)
When: người dùng mở danh mục
Then: trang 1 hiển thị đúng 12 sản phẩm đầu tiên
And: tổng số sản phẩm hiển thị là 30, kèm điều khiển phân trang gồm 3 trang

### AC-3: Sắp xếp mặc định theo sản phẩm mới nhất trong cùng nhóm tồn kho
Given: danh mục có sản phẩm A (tạo lúc 08:00 UTC ngày 01/11/2026) và sản phẩm B (tạo lúc 10:00 UTC ngày 10/11/2026) đều ở trạng thái Đang bán và có biến thể ACTIVE có giá bán hợp lệ
When: người dùng mở danh mục mà không chọn tiêu chí sắp xếp
Then: sản phẩm B xuất hiện trước sản phẩm A trong danh sách

### AC-4: Đổi tiêu chí sắp xếp sang Giá tăng dần căn cứ theo giá sau khuyến mãi
Given: sản phẩm A có giá gốc 300.000đ và đang có khuyến mãi theo sản phẩm giảm 50% nên giá sau giảm là 150.000đ; sản phẩm B có giá 200.000đ không có khuyến mãi (cả hai đều Đang bán và có biến thể ACTIVE có giá hợp lệ)
When: người dùng chọn tiêu chí sắp xếp "Giá tăng dần"
Then: sản phẩm A (giá thực tế 150.000đ) xuất hiện trước sản phẩm B (giá thực tế 200.000đ)
And: danh sách quay về trang 1

### AC-5: Đổi tiêu chí sắp xếp sang Giá giảm dần
Given: sản phẩm A có giá thấp nhất thực tế 300.000đ và sản phẩm B có giá thấp nhất thực tế 500.000đ (cả hai đều Đang bán và có biến thể ACTIVE có giá hợp lệ)
When: người dùng chọn tiêu chí sắp xếp "Giá giảm dần"
Then: sản phẩm B xuất hiện trước sản phẩm A
And: danh sách quay về trang 1

### AC-6: Hiển thị giá thấp nhất theo size và giá khuyến mãi trên thẻ sản phẩm
Given: sản phẩm A có size S giá 300.000đ, size M giá 350.000đ (đều là biến thể ACTIVE) và đang có khuyến mãi theo sản phẩm giảm 10%
When: người dùng xem thẻ sản phẩm A trong danh sách danh mục
Then: thẻ hiển thị ảnh đại diện có thứ tự gallery đầu tiên (`gallery_order_no = 1`), tên sản phẩm A
And: giá gốc hiển thị gạch ngang `Từ 300.000đ`
And: giá sau giảm hiển thị nổi bật `Từ 270.000đ` (300.000đ × 90%, làm tròn `ROUND_HALF_UP`)

### AC-7: Hiển thị nhãn Hết hàng trên thẻ sản phẩm
Given: sản phẩm B có 2 biến thể (size S và M, đều có `variant_status = ACTIVE` và có giá bán hợp lệ), cả 2 biến thể đều có tồn kho bằng 0 (`catalog.variant.variant_quantity`)
When: người dùng xem danh sách sản phẩm của danh mục
Then: thẻ sản phẩm B vẫn hiển thị và có gắn nhãn "Hết hàng" (không bị ẩn)
And: người dùng vẫn có thể bấm vào thẻ để xem chi tiết sản phẩm

### AC-8: Lọc theo giới tính
Given: danh mục có 2 sản phẩm gắn giới tính "Nữ" và 1 sản phẩm gắn giới tính "Nam" (đều Đang bán và có biến thể ACTIVE có giá hợp lệ)
When: người dùng chọn lọc giới tính "Nữ"
Then: chỉ 2 sản phẩm giới tính "Nữ" được hiển thị
And: danh sách đưa về trang 1

### AC-9: Lọc theo size không xét trạng thái tồn kho
Given: sản phẩm A có biến thể size M (tồn kho = 0), sản phẩm B có biến thể size M (tồn kho = 5), sản phẩm C chỉ có size S (tồn kho = 10) (cả ba đều Đang bán và có biến thể ACTIVE có giá hợp lệ)
When: người dùng chọn lọc size "M"
Then: cả sản phẩm A và sản phẩm B đều được hiển thị
And: sản phẩm C không được hiển thị

### AC-10: Lọc theo bộ sưu tập
Given: sản phẩm A thuộc bộ sưu tập "Hè 2026", sản phẩm B thuộc bộ sưu tập "Nghỉ dưỡng" và sản phẩm C không thuộc hai bộ sưu tập này (cả ba đều Đang bán và có biến thể ACTIVE có giá hợp lệ)
When: người dùng chọn hai checkbox Bộ sưu tập "Hè 2026" và "Nghỉ dưỡng"
Then: form tự gửi về trang tìm kiếm với hai tham số `collection` theo tên và chỉ hiển thị sản phẩm A và B

### AC-11: Kết hợp nhiều tiêu chí lọc (phép VÀ - AND)
Given: sản phẩm A có giới tính "Nữ" và có biến thể size M; sản phẩm B có giới tính "Nữ" nhưng chỉ có size S; sản phẩm C có giới tính "Nam" và có biến thể size M (cả ba đều Đang bán và có biến thể ACTIVE có giá hợp lệ)
When: người dùng chọn lọc giới tính "Nữ" và chọn lọc size "M"
Then: chỉ sản phẩm A được hiển thị thỏa mãn đồng thời cả 2 tiêu chí

### AC-12: Thay đổi danh mục trong bộ lọc
Given: người dùng đang xem danh mục "Bikini", checkbox "Bikini" đã được chọn và bộ lọc giới tính là "Nữ"
When: người dùng chọn thêm checkbox "Áo bơi liền thân"
Then: form tự gửi về cùng trang tìm kiếm với hai tham số `category` theo tên
And: trang 1 hiển thị sản phẩm thuộc "Bikini" hoặc "Áo bơi liền thân" đồng thời thỏa bộ lọc giới tính "Nữ"

### AC-13: Bỏ tiêu chí lọc
Given: người dùng đang lọc danh mục với tiêu chí giới tính "Nữ" và size "M"
When: người dùng bấm bỏ tiêu chí lọc size "M"
Then: hệ thống hiển thị lại các sản phẩm thỏa mãn tiêu chí giới tính "Nữ" (mọi size) tại trang 1

### AC-14: Không có sản phẩm khớp bộ lọc
Given: trong danh mục không có sản phẩm nào thuộc giới tính "Nam" có size "XS"
When: người dùng chọn lọc giới tính "Nam" và size "XS"
Then: hệ thống hiển thị thông báo "Không có sản phẩm phù hợp"
And: tổng số sản phẩm hiển thị là 0, không hiển thị thanh phân trang

### AC-15: Giữ lọc và sắp xếp khi chuyển trang hợp lệ
Given: danh mục có 25 sản phẩm giới tính "Nữ" (đều Đang bán và có biến thể ACTIVE có giá hợp lệ), người dùng chọn lọc giới tính "Nữ" và sắp xếp "Giá tăng dần"
When: người dùng chuyển sang trang 2
Then: trang 2 hiển thị các sản phẩm tiếp theo vẫn thỏa mãn giới tính "Nữ" và vẫn được sắp xếp theo "Giá tăng dần"

### AC-16: Danh mục không có sản phẩm Đang bán
Given: danh mục "Phụ kiện bơi" không có sản phẩm nào ở trạng thái Đang bán
When: người dùng mở danh mục "Phụ kiện bơi"
Then: hệ thống hiển thị thông báo "Không có sản phẩm phù hợp"
And: không hiển thị danh sách sản phẩm và phân trang

### AC-17: Tên danh mục không tồn tại bị bỏ qua
Given: tên danh mục trong tham số `category` không tồn tại trong hệ thống
When: người dùng mở trang tìm kiếm với tên đó
Then: hệ thống trả HTTP 200 và hiển thị kết quả theo các tiêu chí hợp lệ còn lại

### AC-18: Số trang yêu cầu vượt quá tổng số trang khi có dữ liệu
Given: danh mục có tổng cộng 2 trang sản phẩm (`total_pages = 2`)
When: người dùng yêu cầu tham số `page=5` trên URL
Then: hệ thống hiển thị dữ liệu của trang 2 (trang cuối cùng)

### AC-19: Số trang yêu cầu nhỏ hơn 1 hoặc không phải số hợp lệ khi có dữ liệu
Given: danh mục có 2 trang sản phẩm và người dùng truy cập tham số `page=0` hoặc `page=-3` hoặc `page=abc`
When: hệ thống xử lý yêu cầu
Then: hệ thống tự động đưa về trang 1 và hiển thị dữ liệu của trang 1

### AC-20: Có tham số trang nhưng kết quả rỗng (không sinh trang 0)
Given: danh mục không có sản phẩm Đang bán nào (hoặc bộ lọc không khớp sản phẩm nào dẫn đến `total_pages = 0`)
When: người dùng truy cập URL danh mục với tham số `page=2`
Then: hệ thống hiển thị thông báo "Không có sản phẩm phù hợp"
And: hệ thống không hiển thị thanh phân trang và không sinh trang 0

### AC-21: Giá trị lọc không tồn tại bị bỏ qua
Given: người dùng truy cập URL danh mục với tham số lọc size không tồn tại `size=XXXL` và giới tính hợp lệ `gender=Nữ`
When: hệ thống xử lý yêu cầu
Then: tiêu chí `size=XXXL` bị bỏ qua
And: hệ thống hiển thị danh sách sản phẩm lọc theo giới tính "Nữ"

### AC-22: Điều hướng xem chi tiết sản phẩm
Given: người dùng đang xem danh sách sản phẩm của danh mục "Bikini" có hiển thị sản phẩm A
When: người dùng bấm vào thẻ sản phẩm A
Then: hệ thống điều hướng người dùng sang trang chi tiết của sản phẩm A (UC-12)

### AC-23: Phản hồi HTTP và cache khi duyệt theo danh mục
Given: danh mục có sản phẩm Đang bán hợp lệ
When: người dùng mở trang tìm kiếm với `category` tương ứng
Then: hệ thống trả HTTP 200, lọc danh sách từ `catalog:products`, dùng phân loại trong `catalog:taxa` và giữ HTTP header theo UC-11 AC-14

### AC-24: Giá hiển thị trên thẻ và nhãn tồn kho chỉ tính trên biến thể ACTIVE có giá hợp lệ
Given: sản phẩm A ở trạng thái Đang bán có biến thể S (`variant_status = INACTIVE`, giá 100.000đ, tồn kho = 5) và biến thể M (`variant_status = ACTIVE`, giá 200.000đ, tồn kho = 0)
When: người dùng xem danh sách sản phẩm trong danh mục
Then: thẻ sản phẩm A hiển thị giá bán `200.000đ` (loại trừ giá của biến thể S do đã ngừng bán)
And: thẻ sản phẩm A hiển thị nhãn "Hết hàng" (do biến thể ACTIVE duy nhất là M có tồn kho = 0; số lượng tồn kho của biến thể INACTIVE không được tính)

### AC-25: Loại trừ từng sản phẩm Đang bán không có biến thể ACTIVE có giá hợp lệ
Given: danh mục có 13 sản phẩm hợp lệ (đều ở trạng thái `product_status = ACTIVE` và có ít nhất một biến thể `variant_status = ACTIVE` có giá bán > 0; trong đó có sản phẩm hết hàng nhưng vẫn hiển thị nhãn "Hết hàng", không bị ẩn) và 1 sản phẩm B (`product_status = ACTIVE` nhưng tất cả biến thể đều có `variant_status = INACTIVE` hoặc chưa có biến thể ACTIVE nào có giá bán hợp lệ > 0)
When: người dùng xem danh sách sản phẩm trong danh mục
Then: sản phẩm B bị loại trừ (tạm ẩn) hoàn toàn và không chiếm vị trí trong danh sách
And: tổng số sản phẩm hợp lệ hiển thị là 13, chia làm 2 trang
And: trang 1 hiển thị đủ 12 sản phẩm hợp lệ đầu tiên, trang 2 hiển thị đúng 1 sản phẩm hợp lệ còn lại
When: trong một danh mục khác mà tất cả sản phẩm Đang bán đều rơi vào trường hợp không có biến thể ACTIVE có giá hợp lệ như sản phẩm B
Then: toàn bộ sản phẩm trong danh mục đó bị loại trừ, tổng số sản phẩm hiển thị là 0
And: hệ thống hiển thị thông báo "Không có sản phẩm phù hợp", ẩn thanh phân trang và không sinh trang 0

### AC-26: Phân trang tất định không lặp và không bỏ sót khi có nhiều sản phẩm bằng giá
Given: danh mục có 13 sản phẩm mang mã từ SP-0001 đến SP-0013, tất cả đều ở trạng thái Đang bán, có biến thể `variant_status = ACTIVE` và đều có cùng mức giá thấp nhất thực tế là 300.000đ; dữ liệu sản phẩm cố định không thay đổi giữa các lần yêu cầu
When: người dùng chọn sắp xếp "Giá tăng dần" và xem trang 1
Then: trang 1 hiển thị đúng 12 sản phẩm từ SP-0001 đến SP-0012 theo thứ tự `product_id ASC`
When: người dùng chuyển sang trang 2
Then: trang 2 hiển thị đúng 1 sản phẩm SP-0013
And: không xuất hiện lại bất kỳ sản phẩm nào từ SP-0001 đến SP-0012 của trang 1 và không bỏ sót sản phẩm SP-0013
When: người dùng chuyển sang tiêu chí sắp xếp "Giá giảm dần"
Then: do tất cả sản phẩm bằng giá, hệ thống vẫn áp dụng tiêu chí sắp xếp phụ `product_id ASC` (không đảo chiều `product_id` theo chiều giá)
And: trang 1 vẫn hiển thị đúng 12 sản phẩm từ SP-0001 đến SP-0012 và trang 2 hiển thị SP-0013
And: khi người dùng tải lại trang (reload) ở bất kỳ tiêu chí sắp xếp nào, thứ tự hiển thị tại mỗi trang giữ nguyên nhất quán

### AC-27: Phân trang tất định khi nhiều sản phẩm trùng thời điểm tạo
Given: sản phẩm SP-0001 và SP-0002 đều ở trạng thái Đang bán, có biến thể `variant_status = ACTIVE` với giá bán hợp lệ, và có cùng thời điểm tạo `product_created_at` (08:00:00 UTC ngày 01/11/2026)
When: người dùng mở danh mục với sắp xếp mặc định "Mới nhất"
Then: sản phẩm SP-0001 xuất hiện trước sản phẩm SP-0002 trong danh sách nhờ tie-breaker `product_id ASC`

### AC-28: Lọc giá trên thẻ trước phân trang
Given: 13 sản phẩm hợp lệ có giá trên thẻ 300.000 VND và một sản phẩm hợp lệ khác có giá 500.000 VND, đều khớp các tiêu chí còn lại
When: gửi min_price=300000, max_price=300000
Then: tổng số là 13, trang đầu có 12 sản phẩm và trang hai có 1; sản phẩm 500.000 VND bị loại trước khi đếm
And: khoảng giá giữ nguyên khi chuyển trang; thay đổi tiêu chí lọc hoặc sắp xếp quay về trang 1

### AC-29: Kiểm tra giá trị cận tại server
Given: người dùng nhập cận khoảng giá
When: cận âm, có phần thập phân, không phải số, vượt 999999999999 hoặc min_price lớn hơn max_price
Then: trả HTTP 400 và không thực hiện lọc với cận không hợp lệ
And: một cận trống không giới hạn phía đó; cả hai cận trống không áp dụng lọc giá; min_price=0 hợp lệ

### AC-30: Giá biến thể khác không thay đổi giá dùng để lọc
Given: sản phẩm có giá thấp nhất trên thẻ là 300.000 VND và một size khác có giá 500.000 VND
When: lọc khoảng 400.000 đến 600.000 VND
Then: sản phẩm không xuất hiện vì giá trên thẻ nằm ngoài khoảng, dù có một biến thể nằm trong khoảng

### AC-31: Sắp xếp tên A–Z và Z–A
Given: có sản phẩm hợp lệ khớp các bộ lọc hiện tại với tên khác nhau
When: chọn Tên A–Z (sort=name_asc) hoặc Tên Z–A (sort=name_desc)
Then: sắp xếp toàn bộ tập hợp lệ theo lower(unaccent(product_name)) tăng hoặc giảm trước khi phân trang, giữ bộ lọc và khoảng giá; đổi sắp xếp quay về trang 1

### AC-32: Tên trùng sau chuẩn hóa vẫn phân trang ổn định
Given: các tên khác nhau về dấu hoặc hoa/thường nhưng có cùng lower(unaccent(product_name))
When: sắp xếp theo tên ở một trong hai chiều
Then: các sản phẩm bằng tên chuẩn hóa luôn dùng product_id tăng dần làm khóa phụ, không đảo chiều khóa phụ theo tên

### AC-33: Duyệt một danh mục bằng tên trên trang tìm kiếm
Given: danh mục "Áo bơi" có sản phẩm Đang bán hợp lệ và sản phẩm khác thuộc danh mục "Bikini"
When: người dùng mở `/api/v1/catalog/search?category=<tên Áo bơi đã mã hóa>`
Then: chỉ sản phẩm hợp lệ thuộc "Áo bơi" xuất hiện và checkbox "Áo bơi" được chọn sẵn

### AC-34: Duyệt nhóm phụ kiện trên trang tìm kiếm
Given: danh mục "Phụ kiện" có chân vịt và kính bơi, còn danh mục khác cũng có sản phẩm tên bắt đầu bằng "Chân vịt"
When: người dùng mở trang tìm kiếm với `category=Phụ kiện&group=chan-vit`
Then: chỉ sản phẩm khớp nhóm Chân vịt thuộc danh mục "Phụ kiện" được hiển thị và radio "Chân vịt" được chọn sẵn
And: slug nhóm không hợp lệ bị bỏ qua và danh sách vẫn lọc theo danh mục đã chọn

### AC-35: Sản phẩm còn hàng đứng trước trong danh mục
Given: A còn hàng, được tạo ngày 01/11 và có giá cao hơn B; B hết hàng, được tạo ngày 10/11; cả hai thuộc cùng danh mục
When: người dùng mở danh mục theo mặc định hoặc chọn Giá tăng dần
Then: A đứng trước B trong cả hai trường hợp

### AC-36: Sản phẩm thuộc nhiều danh mục hoặc chưa thuộc danh mục nào
Given: sản phẩm A Đang bán hợp lệ thuộc cả "Bikini" và "Áo bơi"; sản phẩm C Đang bán hợp lệ chưa thuộc danh mục nào
When: người dùng mở trang tìm kiếm với `category=Bikini`, rồi với `category=Bikini&category=Áo bơi`
Then: A xuất hiện ở cả hai lần, mỗi lần đúng một thẻ và được đếm một lần trong tổng số
And: C không xuất hiện ở trang lọc theo danh mục nào, nhưng vẫn xuất hiện khi mở trang tìm kiếm không có tiêu chí `category`

## Dependencies
- **Upstream UC:**
  - UC-14 Quản lý sản phẩm (cung cấp sản phẩm và trạng thái Đang bán/Ngừng bán).
  - UC-15 Quản lý biến thể theo size (cung cấp liên kết biến thể theo size và trạng thái biến thể `variant_status`).
  - UC-16 Quản lý giá bán theo size (cung cấp giá bán `variant_sell_price`).
  - UC-17 Quản lý danh mục và bộ sưu tập (cung cấp danh mục, bộ sưu tập và liên kết sản phẩm cho bộ lọc). Giới tính và size lấy từ danh sách cố định theo dữ liệu seed.
  - UC-28 Quản lý khuyến mãi theo sản phẩm (cung cấp chương trình giảm giá đang hiệu lực).
- **Downstream UC:**
  - UC-12 Xem chi tiết sản phẩm (khi người dùng bấm vào thẻ sản phẩm).
- **Internal Services:**
  - Module `promotion`: Service công khai để lấy thông tin khuyến mãi theo sản phẩm đang hiệu lực.
- **External Systems:** không có.

## Notes
- **Ranh giới Modular Monolith (AGENTS.md):** Module `catalog` không truy cập trực tiếp bảng `promotion.product_promotion`; dữ liệu khuyến mãi lấy qua Service công khai của promotion. Tồn kho (`catalog.variant.variant_quantity`) thuộc module catalog nên đọc trực tiếp trong catalog (bỏ `inventory.stock`, developer chốt 06/12/2026).
- **Tiền tệ & Số học tài chính (AGENTS.md):** Tiền tệ luôn biểu diễn bằng số nguyên VND. Mức giá sau khuyến mãi được tính toán và làm tròn theo phương thức `ROUND_HALF_UP`.
- **Thời gian & Múi giờ (AGENTS.md):** Sắp xếp sản phẩm mới nhất dựa trên `product_created_at` lưu theo chuẩn UTC.
- **Chiến lược Cache:** Duyệt danh mục trên trang tìm kiếm áp dụng quy tắc cache của UC-11.
- Thẻ sản phẩm khi duyệt danh mục có khung thêm nhanh theo UC-18 1a.
- **Out of Scope (BR-GIAIDOAN1):**
  - Mega menu, các bộ lọc nâng cao ngoài giới tính, size, danh mục, bộ sưu tập, nhóm phụ kiện và khoảng giá đã chốt 28/11/2026.

### Quyết định đã chốt
- Tùy chọn Bán chạy nhất chỉ hiển thị ở trạng thái disabled với nhãn chưa tích hợp; chưa mở rộng Reporting/Ordering và không tạo xếp hạng giả (developer chốt 28/11/2026).
- Bổ sung Tên A–Z và Tên Z–A bằng sort=name_asc/name_desc; so sánh lower(unaccent(product_name)), dùng product_id ASC khi bằng nhau (developer yêu cầu 28/11/2026).
- Bổ sung khoảng giá theo giá thấp nhất trên thẻ; hai cận bao gồm biên, kiểm tra tại server và lọc trước đếm/phân trang (developer chốt 28/11/2026).
- Lọc sản phẩm theo 4 tiêu chí: giới tính, size, danh mục, bộ sưu tập (đã chốt 15/11/2026).
- Mọi tiêu chí ưu tiên sản phẩm còn hàng trước khi phân trang (06/12/2026). Trong mỗi nhóm tồn kho, mặc định sắp mới nhất trước (`product_created_at` giảm dần).
- Hỗ trợ 5 tiêu chí sắp xếp: Mới nhất (mặc định), Giá tăng dần, Giá giảm dần, Tên A–Z và Tên Z–A. Căn cứ sắp xếp theo giá là mức giá bán thực tế thấp nhất hiển thị (giá sau khuyến mãi nếu có) (đã chốt 22/11/2026, UC-10-Q2).
- Danh mục và Bộ sưu tập chọn nhiều giá trị theo OR trong từng tiêu chí. Giới tính, Size và Nhóm phụ kiện mỗi tiêu chí chọn tối đa một giá trị. Các tiêu chí khác nhau kết hợp theo AND (dev chốt 03/12/2026, D13, D15, D16).
- Sản phẩm thuộc 0..N danh mục qua `catalog.product_category` (developer chốt 06/12/2026). Lọc danh mục giữ sản phẩm thuộc ít nhất một danh mục đã chọn; sản phẩm chưa thuộc danh mục nào chỉ xuất hiện ở tìm kiếm và bộ sưu tập, không xuất hiện ở trang lọc theo danh mục.
- 06/12/2026: bỏ nhóm Size khỏi khung lọc Tìm kiếm nâng cao; tham số `size` trên URL vẫn được hỗ trợ (luồng 6b).
- Lọc theo size: hiển thị sản phẩm có ít nhất một biến thể thuộc size đã chọn, không xét còn hàng hay hết hàng (đã chốt 22/11/2026, UC-10-Q3; giữ nguyên quy tắc lọc size độc lập với tồn kho, không phụ thuộc vào trạng thái ACTIVE của biến thể cho bộ lọc size). Riêng đối với điều kiện hiển thị nhãn "Hết hàng" trên thẻ sản phẩm, quy tắc Q9 (chốt 23/11/2026) thay thế tập xét cũ: nhãn "Hết hàng" hiển thị khi tất cả biến thể Đang bán (`variant_status = ACTIVE`) có giá hợp lệ (> 0) của sản phẩm đều có tồn kho bằng 0.
- Thẻ sản phẩm hiển thị ảnh đại diện (`gallery_order_no = 1`), tên, giá thấp nhất theo định dạng `Từ <giá thấp nhất>đ` (hoặc `<giá>đ` nếu các size cùng giá). Nếu có khuyến mãi theo sản phẩm thì hiển thị giá gốc gạch ngang và giá sau giảm `Từ <giá thấp nhất sau giảm>đ` làm tròn số nguyên VND theo `ROUND_HALF_UP` (đã chốt 22/11/2026, UC-10-Q1).
- Phân trang: Mỗi trang cố định 12 sản phẩm (đã chốt 22/11/2026, UC-10-Q7).
- Xử lý số trang: Khi có dữ liệu (`total_pages ≥ 1`), yêu cầu `page > total_pages` thì hiển thị trang cuối cùng (`total_pages`); `page < 1` hoặc không phải số nguyên dương hợp lệ thì hiển thị trang 1. Khi `total_pages = 0` thì hiển thị thông báo rỗng tương ứng, không sinh trang 0 (đã chốt 22/11/2026, UC-10-Q5).
- Đổi checkbox Danh mục hoặc Bộ sưu tập tự gửi form về cùng trang tìm kiếm, lặp `category` hoặc `collection` theo tên, giữ các bộ lọc và sắp xếp còn lại rồi về trang 1 (dev chốt 03/12/2026, B2).
- Giá trị lọc không tồn tại: tự động bỏ qua tiêu chí không hợp lệ và hiển thị danh sách theo các tiêu chí hợp lệ còn lại (đã chốt 22/11/2026, UC-10-Q8).
- Tập biến thể tính giá và nhãn tồn kho: Mức giá bán thấp nhất hiển thị trên thẻ (và giá dùng để sắp xếp) chỉ tính trên các biến thể Đang bán (`variant_status = ACTIVE`) có giá bán hợp lệ (> 0) của sản phẩm, bất kể biến thể đó còn hàng hay hết hàng; nhãn "Hết hàng" hiển thị khi tất cả biến thể `variant_status = ACTIVE` có giá hợp lệ (> 0) của sản phẩm đều có tồn kho bằng 0 (đã chốt 23/11/2026, UC-10-Q9).
- Xử lý khi sản phẩm Đang bán không có biến thể ACTIVE có giá hợp lệ: Hệ thống tự động loại trừ (tạm ẩn) từng sản phẩm này khỏi danh sách hiển thị trên storefront trước khi tính tổng số sản phẩm và phân trang, sau đó tiếp tục xử lý các sản phẩm hợp lệ còn lại; nếu cả danh mục không còn sản phẩm hợp lệ nào thì hiển thị thông báo rỗng chung của trang tìm kiếm (đã chốt 23/11/2026, UC-10-Q10).
- Tiêu chí sắp xếp phụ duy nhất (tie-breaker): Sử dụng `product_id ASC` làm tiêu chí sắp xếp phụ duy nhất cho mọi trường hợp sắp xếp (Mới nhất: `product_created_at DESC, product_id ASC`; Giá tăng dần: `effective_min_price ASC, product_id ASC`; Giá giảm dần: `effective_min_price DESC, product_id ASC`) để đảm bảo phân trang tất định (đã chốt 23/11/2026, UC-10-Q11).

### Giả định [GD]
- Hiện tại không còn giả định hoặc câu hỏi mở nào bị chặn cho UC-10.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): thêm lọc theo giới tính, size, danh mục, bộ sưu tập; chốt sắp xếp mặc định mới nhất; thêm AC lọc
- v3 (2026-11-22): chốt UC-10-Q1 đến UC-10-Q6 (sắp xếp giá tăng/giảm theo giá thực tế sau KM, lọc single-select kết hợp AND, lọc size không xét tồn kho, định dạng hiển thị giá/KM/hết hàng trên thẻ, chuyển danh mục trong bộ lọc); bổ sung ranh giới Service và cache Redis theo catalog version.
- v4 (2026-11-22): rà soát theo phản hồi Coordinator: giữ Status draft và gắn tag [GD] cho 2 mục chưa xác nhận (UC-10-Q7: 12 sản phẩm/trang, UC-10-Q8: bỏ qua tiêu chí lọc không tồn tại); chỉnh khớp mã điểm rẽ Alternative Flows (3a, 4a, 5a, 6a-6e) với các bước Main Flow; làm rõ E2 và thêm AC-20 chống sinh trang 0 khi kết quả rỗng; sửa AC-4 minh chứng rõ sắp xếp theo giá sau khuyến mãi; bổ sung AC-22 (điều hướng UC-12) và AC-23 (HTTP header & cache Redis). Tổng cộng 23 ACs.
- v5 (2026-11-22): developer phê duyệt chốt UC-10-Q7 (12 sản phẩm/trang) và UC-10-Q8 (bỏ qua tiêu chí lọc không tồn tại); gỡ bỏ toàn bộ nhãn [GD]; cập nhật Quyết định đã chốt; chuyển Status sang ready.
- v6 (2026-11-23): tiếp nhận rà soát logic vòng 2 (Phát hiện #2); chuyển Status draft; gắn tag [GD] và bổ sung câu hỏi mở UC-10-Q9 (tập biến thể ACTIVE tính giá và nhãn Hết hàng) và UC-10-Q10 (xử lý sản phẩm không có biến thể ACTIVE có giá); làm rõ bước 7, 4a và thêm Exception E4.
- v7 (2026-11-23): tiếp nhận rà soát logic vòng 3 (Phát hiện #3); bổ sung tiêu chí sắp xếp phụ duy nhất (tie-breaker) `product_id ASC` vào Main Flow 4, Alternative Flow 4a và câu hỏi mở UC-10-Q11 để đảm bảo phân trang tất định (chống lặp/bỏ sót sản phẩm khi bằng giá hoặc bằng ngày tạo).
- v8 (2026-11-23): developer phê duyệt chốt toàn bộ UC-10-Q9, Q10, Q11; hoàn thiện Main Flow 3, 4, 7, Alternative Flow 4a, 6b và Exception E4; bổ sung AC-24 (tập biến thể ACTIVE tính giá và nhãn hết hàng), AC-25 (tạm ẩn sản phẩm không có biến thể ACTIVE có giá), AC-26 (phân trang tất định không lặp/bỏ sót với 13 sản phẩm cùng giá), AC-27 (tie-breaker khi trùng ngày tạo); gỡ bỏ toàn bộ nhãn [GD]; cập nhật Quyết định đã chốt; chuyển Status sang ready (tổng cộng 27 ACs).
- v9 (2026-11-23): tinh chỉnh Main 3 & Exception E4 loại trừ từng sản phẩm không đủ điều kiện trước khi tính tổng/phân trang; hoàn thiện AC-25 (fixture hỗn hợp 13 sp hợp lệ + 1 sp bị ẩn, trường hợp tất cả bị ẩn), AC-26 (kiểm chứng cả Giá tăng dần và Giá giảm dần đều giữ tie-breaker product_id ASC, reload nhất quán), cập nhật Given AC-1/2/26/27 đầy đủ điều kiện hợp lệ mới; cập nhật Notes/Quyết định Q3 dẫn chiếu rõ quy tắc Q9 thay thế tập xét nhãn Hết hàng trong khi vẫn bảo lưu quy tắc lọc size không xét tồn.
- v10 (2026-11-30): bỏ thuộc tính màu, biến thể theo size.
- v11 (2026-11-28): developer chấp thuận bổ sung bộ lọc khoảng giá hoạt động thật theo giá trên thẻ; thêm min_price/max_price, quy tắc cận và AC-28..30.
- v12 (2026-11-28): thêm sắp xếp Tên A–Z/Z–A, giữ bộ lọc và khóa phụ product_id ASC; bổ sung AC-31..32.
- v13 (2026-12-03): Danh mục chọn nhiều. Đổi checkbox tự chuyển từ trang danh mục sang trang tìm kiếm và giữ các tiêu chí còn lại.
- v14 (2026-12-03): gộp duyệt danh mục, bộ sưu tập và nhóm phụ kiện vào trang tìm kiếm; lọc theo tên, cập nhật luồng rỗng và tên lạ, bổ sung AC-33 và AC-34.
- v15 (2026-12-06): ưu tiên sản phẩm còn hàng theo mọi tiêu chí sắp xếp trước khi phân trang. Thêm AC-35.
- v15 (2026-12-03): đồng bộ AC-23 với cache danh sách Lượt D.
- v16 (2026-12-03): đưa thêm nhanh từ thẻ danh sách vào phạm vi theo UC-18 1a (Lượt E).
- v17 (2026-12-06): sản phẩm thuộc 0..N danh mục; lọc danh mục theo quan hệ thuộc ít nhất một danh mục đã chọn, giới tính/size lấy từ danh sách cố định. Cập nhật 6a, Dependencies, Quyết định đã chốt; thêm AC-36.
- v18 (2026-12-06): tồn kho xác định nhãn "Hết hàng" đọc từ `catalog.variant.variant_quantity` trong module catalog, bỏ `inventory.stock` và Service inventory (Main Flow nhãn Hết hàng, AC-7, Internal Services, Notes).
