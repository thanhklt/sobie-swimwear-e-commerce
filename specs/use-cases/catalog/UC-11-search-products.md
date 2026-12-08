# UC-11: Tìm kiếm sản phẩm

## Metadata
- **ID:** UC-11
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Khách vãng lai, Khách hàng

## Trigger
Người dùng gửi yêu cầu từ ô tìm kiếm trên thanh điều hướng (bấm Enter hoặc bấm biểu tượng tìm kiếm), bấm liên kết từ trang chủ (UC-09) hoặc truy cập trực tiếp URL tìm kiếm.

## Preconditions
- Không có.

## Main Flow
1. Người dùng gửi yêu cầu tìm kiếm. Ô tìm kiếm cho phép để trống.
2. Hệ thống cắt khoảng trắng ở hai đầu `q` nếu có. Nếu từ khóa sau khi cắt dài hơn 100 ký tự, hệ thống tự động lấy 100 ký tự đầu tiên để tìm kiếm (Q4 đã chốt 22/11/2026).
3. Hệ thống tìm các sản phẩm cha Đang bán (`product_status = 'ACTIVE'`) thỏa các bộ lọc hợp lệ. Khi có từ khóa, tên sản phẩm (`product_name`) hoặc mô tả sản phẩm (`product_description`) phải khớp chuỗi con với từ khóa, không phân biệt chữ hoa, chữ thường và dấu tiếng Việt (tương đương `unaccent` + `ILIKE` với tiếng Việt) (Q1 đã chốt 22/11/2026). Khi thiếu `q` hoặc `q` rỗng sau khi cắt khoảng trắng, hệ thống bỏ điều kiện tìm theo từ khóa.
   - **Quy tắc lọc tập sản phẩm hợp lệ:** Hệ thống loại trừ các sản phẩm cha ACTIVE không còn bất kỳ biến thể nào ở trạng thái ACTIVE có `variant_sell_price > 0` khỏi tập kết quả tìm kiếm TRƯỚC KHI tính tổng số sản phẩm, tổng số trang và thực hiện phân trang LIMIT/OFFSET (đồng bộ ngày 23/11/2026). Hệ thống không ẩn sản phẩm chỉ vì hết tồn kho. Nếu sau khi loại trừ, tập kết quả rỗng thì chuyển sang Alternative Flow 3a.
   - `exclude_accessories` là tham số boolean tùy chọn, mặc định `false`. Khi bằng `true`, hệ thống loại các sản phẩm thuộc danh mục tên "Phụ kiện" (kể cả khi sản phẩm thuộc thêm danh mục khác) trước khi đếm và phân trang. Sản phẩm chưa thuộc danh mục nào không bị loại.
   - `best_sellers=week` lấy top 15 từ reporting, kiểm tra tính hợp lệ hiện hành và lấy tối đa 10 theo hạng trước khi áp dụng các tiêu chí khác theo AND.
   - Khi Nhân viên xóa danh mục cuối của một sản phẩm theo UC-17, sản phẩm vẫn có thể xuất hiện trong tìm kiếm chung nếu đáp ứng điều kiện ở bước này.
4. Trước khi phân trang, sản phẩm còn hàng (có biến thể ACTIVE với giá > 0 và tồn kho > 0) đứng trước sản phẩm hết hàng. Trong mỗi nhóm, áp dụng tiêu chí sắp xếp đã chọn và khóa phụ `product_id ASC`. Khi thiếu `sort`, dùng thứ hạng tuần trong tập `best_sellers=week` hoặc `product_created_at DESC` cho các kết quả khác.
5. Hệ thống hiển thị trang kết quả tìm kiếm gồm:
   - H1 và tiêu đề trình duyệt cố định "Tìm kiếm nâng cao". Breadcrumb hiển thị `Trang chủ / Tìm kiếm nâng cao`.
   - Từ khóa đã tìm (nếu có) và tổng số kết quả tìm thấy.
   - `category` và `collection` nhận tên, lặp được để chọn nhiều giá trị theo OR trong từng tiêu chí. Một sản phẩm thuộc 0..N danh mục và 0..N bộ sưu tập; sản phẩm khớp khi thuộc ít nhất một giá trị đã chọn của tiêu chí và chỉ được hiển thị, đếm một lần. Sản phẩm chưa thuộc danh mục nào vẫn xuất hiện khi không lọc theo danh mục. `gender` và `size` mỗi tham số nhận một tên. Tất cả tên được so khớp bằng cách cắt khoảng trắng như unique index, gộp khoảng trắng liên tiếp và chuyển về chữ thường ở cả hai phía. Tên được mã hóa trên URL.
   - `group` nhận một slug từ danh sách nhóm phụ kiện. Slug hợp lệ lọc tên sản phẩm theo mẫu của nhóm, đồng thời giới hạn trong danh mục "Phụ kiện". Radio nhóm phụ kiện có mục "Tất cả" và chỉ hiển thị khi "Phụ kiện" là danh mục duy nhất đang chọn.
   - Danh sách sản phẩm phân trang ở trang 1 với số sản phẩm cố định là 12 sản phẩm/trang kèm điều khiển phân trang (Q6 đã chốt 22/11/2026).
   - Mỗi thẻ sản phẩm hiển thị:
     + Ảnh đại diện (`gallery_order_no = 1`).
     + Tên sản phẩm.
     + Giá bán thấp nhất theo size (`variant_sell_price`): chỉ lấy từ các biến thể ở trạng thái `ACTIVE` có `variant_sell_price > 0` (bỏ qua biến thể `INACTIVE` kể cả khi có giá thấp hơn và còn tồn kho; không xét tồn kho để tính giá) (đồng bộ ngày 23/11/2026).
     + Giá sau khuyến mãi theo sản phẩm (nếu có): tính trên mức giá bán thấp nhất hợp lệ này, làm tròn số nguyên VND theo quy tắc `ROUND_HALF_UP` (Q10 đã chốt 23/11/2026).
     + Nhãn "Hết hàng": hiển thị khi không có bất kỳ biến thể `ACTIVE` có `variant_sell_price > 0` nào còn tồn khả dụng > 0 (`catalog.variant.variant_quantity`, đọc trong module catalog) (đồng bộ ngày 23/11/2026).
6. Người dùng bấm một thẻ sản phẩm để chuyển hướng đến trang chi tiết sản phẩm tương ứng (UC-12).

## Alternative Flows
- **5a. Lọc kết quả tìm kiếm (kết hợp bộ lọc):** thay đổi checkbox Danh mục hoặc Bộ sưu tập tự gửi form về cùng trang tìm kiếm, với một `category` hoặc `collection` theo tên cho mỗi mục đã chọn. Giới tính, Nhóm phụ kiện và khoảng giá áp dụng khi bấm "Áp dụng bộ lọc". Các tiêu chí kết hợp theo AND. Bỏ chọn hết mục trong một tiêu chí thì áp dụng các tiêu chí còn lại. Hệ thống giữ `q`, `exclude_accessories`, `best_sellers`, thứ tự sắp xếp và quay về trang 1.
- **5b. Lọc theo size:** sản phẩm được hiển thị khi có ít nhất một biến thể thuộc size đã chọn, không xét còn hàng hay hết hàng và không tự thêm điều kiện ACTIVE cho bộ lọc size (Q8 đã chốt 22/11/2026, xác nhận lại ngày 23/11/2026).
- **5c. Bỏ lọc:** người dùng có thể bỏ từng tiêu chí. Chip "Bán chạy trong tuần" có nút bỏ riêng, giữ các tiêu chí khác và quay về trang 1. "Xóa bộ lọc" giữ `q` và `exclude_accessories`, xóa các tiêu chí khác và quay về trang 1.
- **5d. Đổi tiêu chí sắp xếp:** người dùng chọn tiêu chí sắp xếp khác ("Giá tăng dần", "Giá giảm dần", "Mới nhất", "Tên A–Z" hoặc "Tên Z–A"). Tiêu chí được áp dụng trong từng nhóm tồn kho:
  - "Giá tăng dần": sắp xếp theo `effective_min_price ASC, product_id ASC`.
  - "Giá giảm dần": sắp xếp theo `effective_min_price DESC, product_id ASC`.
  - "Mới nhất": sắp xếp theo `product_created_at DESC, product_id ASC`.
  - "Tên A–Z" hoặc "Tên Z–A": sắp xếp theo tên đã chuẩn hóa, rồi theo `product_id ASC`.
  Trong đó `effective_min_price` là mức giá bán thực tế thấp nhất hiển thị (giá sau khuyến mãi theo sản phẩm nếu có, làm tròn `ROUND_HALF_UP`) tính từ các biến thể `ACTIVE` có `variant_sell_price > 0`. Các tiêu chí sắp xếp đều có `product_id ASC` làm khóa phụ cuối cùng duy nhất để đảm bảo dữ liệu không bị lặp hoặc bỏ sót khi chuyển trang hoặc tải lại trang. Hệ thống giữ nguyên `q`, `exclude_accessories` và các tiêu chí lọc đang chọn rồi quay về trang 1 (Q10 đã chốt 23/11/2026, bổ sung tie-breaker ngày 23/11/2026).
- **5e. Chuyển trang:** người dùng chọn trang khác. Hệ thống hiển thị sản phẩm của trang đó, giữ nguyên `q`, `exclude_accessories`, tiêu chí sắp xếp và các tiêu chí lọc đang chọn trên URL (Q2, Q6 đã chốt 22/11/2026).
- **3a. Không có kết quả tìm kiếm:** hệ thống hiển thị thông báo "Không có sản phẩm phù hợp", tổng số bằng 0 và ẩn thanh phân trang. URL có `page` vẫn không sinh trang 0.

## Exceptions
- **E1. Đã bỏ.** Từ khóa rỗng hiển thị toàn bộ sản phẩm hợp lệ theo bộ lọc (AC-10). Từ khóa dài hơn 100 ký tự được tự cắt theo bước 2.
- **E2. Số trang yêu cầu vượt quá tổng số trang:** khi kết quả tìm kiếm có sản phẩm (tổng số trang ≥ 1), nếu người dùng yêu cầu số trang lớn hơn tổng số trang kết quả thì hệ thống hiển thị trang kết quả cuối cùng (Q6 đã chốt 22/11/2026). Trường hợp kết quả tìm kiếm là 0 sản phẩm (0 trang) thì áp dụng theo 3a.
- **E3. Giá trị lọc không tồn tại:** hệ thống bỏ qua từng tên danh mục, bộ sưu tập, giới tính, size không tồn tại và slug nhóm phụ kiện không được hỗ trợ. Nếu không còn giá trị hợp lệ trong một tiêu chí, bỏ tiêu chí đó và tiếp tục theo từ khóa cùng các tiêu chí hợp lệ khác.

## Postconditions
- Hệ thống hiển thị kết quả theo từ khóa và bộ lọc nếu có, theo thứ tự sắp xếp đã chọn hoặc mặc định. Dữ liệu sản phẩm trong cơ sở dữ liệu không thay đổi.

## Lọc khoảng giá (đã chốt 28/11/2026)

- Developer chấp thuận mở rộng bộ lọc trong phiên Codex: hai tham số GET tùy chọn `min_price`, `max_price`, biểu diễn số nguyên VND từ 0 đến 999999999999. Để trống một cận nghĩa là không giới hạn phía đó; hai cận cùng có giá trị phải thỏa `min_price <= max_price`. Dữ liệu không hợp lệ trả HTTP 400.
- Lọc theo mức giá thấp nhất đang hiển thị trên thẻ sản phẩm, lấy từ tập biến thể ACTIVE có giá > 0, không phụ thuộc tồn kho. Khi có tích hợp promotion, dùng cùng mức giá sau giảm đã làm tròn ROUND_HALF_UP như thẻ; không tính một mức giá riêng cho bộ lọc. Đã tích hợp promotion: thẻ, sắp xếp giá và lọc khoảng giá cùng dùng giá sau giảm (dev chốt 03/12/2026).
- Hai cận đều bao gồm giá trị biên. Kết hợp AND với các bộ lọc hiện có và từ khóa khi tìm kiếm. Lọc trước khi đếm tổng số, tính tổng trang và lấy trang 12 sản phẩm; không thay đổi quy tắc sắp xếp hoặc tie-breaker.
- Đổi bộ lọc hoặc sắp xếp quay về trang 1; chuyển trang và đổi danh mục giữ khoảng giá. Xóa bộ lọc bỏ cả hai cận.
- Hai ô nhập và thanh kéo chỉ điều khiển tham số gửi lên server. Miền thanh kéo lấy từ giá thật của tập sản phẩm hợp lệ sau các tiêu chí khác, trước lọc giá; mở rộng miền để giữ cận đã nhập nếu cần. Nếu hai đầu miền bằng nhau thì vô hiệu hóa thanh kéo; vẫn có thể nhập cận bằng ô nhập.

## Acceptance Criteria

### AC-1: Tìm theo tên sản phẩm
Given: có sản phẩm Đang bán tên "Bikini hoa nhí"
When: người dùng tìm từ khóa "bikini"
Then: sản phẩm "Bikini hoa nhí" có trong kết quả tìm kiếm

### AC-2: Tìm theo mô tả sản phẩm
Given: sản phẩm "Áo bơi liền thân cao cấp" Đang bán có mô tả "Chất liệu thun co giãn chống tia UV"
When: người dùng tìm từ khóa "chống tia UV"
Then: sản phẩm "Áo bơi liền thân cao cấp" có trong kết quả tìm kiếm

### AC-3: Không phân biệt chữ hoa, chữ thường và dấu tiếng Việt
Given: có sản phẩm Đang bán tên "Đồ bơi liền thân"
When: người dùng tìm từ khóa "do boi lien than" hoặc "ĐỒ BƠI"
Then: sản phẩm "Đồ bơi liền thân" có trong kết quả tìm kiếm

### AC-4: Không trả về sản phẩm Ngừng bán và sản phẩm không có biến thể ACTIVE có giá hợp lệ
Given: có 3 sản phẩm khớp từ khóa "bikini":
  - Sản phẩm A ở trạng thái Ngừng bán (`product_status = 'INACTIVE'`)
  - Sản phẩm B ở trạng thái Đang bán (`product_status = 'ACTIVE'`) nhưng chỉ có các biến thể ở trạng thái `INACTIVE` hoặc chưa có giá (`variant_sell_price` IS NULL hoặc ≤ 0)
  - Sản phẩm C ở trạng thái Đang bán (`product_status = 'ACTIVE'`) và có ít nhất 1 biến thể `ACTIVE` với `variant_sell_price > 0`
When: người dùng tìm từ khóa "bikini"
Then: chỉ sản phẩm C xuất hiện trong kết quả tìm kiếm
And: sản phẩm A và sản phẩm B đều bị loại bỏ khỏi kết quả tìm kiếm

### AC-5: Sắp xếp mặc định mới nhất trong cùng nhóm tồn kho với khóa phụ product_id ASC
Given: có 3 sản phẩm khớp từ khóa "Bikini":
  - Sản phẩm SP-0002 tạo lúc 10:00:00 UTC ngày 15/11/2026
  - Sản phẩm SP-0001 tạo lúc 10:00:00 UTC ngày 15/11/2026 (trùng thời gian tạo với SP-0002)
  - Sản phẩm SP-0003 tạo lúc 08:00:00 UTC ngày 01/11/2026
When: người dùng tìm từ khóa "Bikini" mà không chọn tiêu chí sắp xếp
Then: thứ tự hiển thị chính xác là SP-0001 (do cùng thời gian tạo mới nhất nhưng `product_id` nhỏ hơn), tiếp theo là SP-0002, và cuối cùng là SP-0003

### AC-6: Đổi tiêu chí sắp xếp theo giá tăng dần và giảm dần có phân trang 12 sp/trang và khóa phụ product_id ASC
Given: kết quả tìm kiếm từ khóa "Đồ bơi" chỉ có đúng 15 sản phẩm đủ điều kiện thỏa mãn:
  - Sản phẩm A (SP-0002) có giá gốc thấp nhất 300.000đ và có khuyến mãi giảm 50% nên giá sau giảm là 150.000đ
  - Sản phẩm B (SP-0001) có giá gốc thấp nhất 200.000đ không có khuyến mãi nên giá là 200.000đ
  - 13 sản phẩm khác (từ SP-0003 đến SP-0015) đều có cùng giá bán thực tế thấp nhất hiển thị là 250.000đ
When: người dùng chọn tiêu chí sắp xếp "Giá tăng dần"
Then: hệ thống đưa danh sách về trang 1 và hiển thị đúng 12 sản phẩm đầu tiên gồm: SP-0002 (150.000đ), SP-0001 (200.000đ), và 10 sản phẩm bằng giá xếp theo thứ tự `product_id ASC` (SP-0003, SP-0004, ..., SP-0012)
And: từ khóa "Đồ bơi" cùng các bộ lọc đang chọn vẫn được giữ nguyên
When: người dùng bấm chuyển sang trang 2
Then: trang 2 hiển thị đúng 3 sản phẩm còn lại gồm: SP-0013, SP-0014, SP-0015 (đều có giá 250.000đ và duy trì thứ tự `product_id ASC`)
And: không có sản phẩm nào bị lặp lại hoặc bị bỏ sót giữa trang 1 và trang 2; khi người dùng tải lại trang (reload), kết quả hiển thị trên trang 2 vẫn giữ nguyên
When: người dùng đổi sang tiêu chí sắp xếp "Giá giảm dần"
Then: hệ thống đưa danh sách về trang 1 và hiển thị đúng 12 sản phẩm đầu tiên gồm: 12 sản phẩm bằng giá 250.000đ xếp theo thứ tự `product_id ASC` (SP-0003, SP-0004, ..., SP-0014)
And: từ khóa "Đồ bơi" cùng các bộ lọc đang chọn vẫn được giữ nguyên
When: người dùng bấm chuyển sang trang 2
Then: trang 2 hiển thị đúng 3 sản phẩm còn lại theo thứ tự: SP-0015 (giá 250.000đ), tiếp theo là SP-0001 (giá 200.000đ), và cuối cùng là SP-0002 (giá sau khuyến mãi 150.000đ)
And: không có sản phẩm nào bị lặp lại hoặc bị bỏ sót giữa trang 1 và trang 2; các tham số tìm kiếm và bộ lọc trên URL query parameters vẫn được duy trì

### AC-7: Kết hợp đồng thời nhiều tiêu chí lọc (AND)
Given: từ khóa "Bikini" khớp với 3 sản phẩm:
  - Sản phẩm A: danh mục "Bikini", giới tính "Nữ"
  - Sản phẩm B: danh mục "Bikini", giới tính "Nam"
  - Sản phẩm C: danh mục "Áo bơi", giới tính "Nữ"
When: người dùng tìm từ khóa "Bikini" và chọn đồng thời bộ lọc danh mục "Bikini" và giới tính "Nữ"
Then: chỉ sản phẩm A được hiển thị trong kết quả tìm kiếm
And: từ khóa "Bikini" cùng hai tiêu chí lọc đều được duy trì trên URL query parameters, danh sách quay về trang 1

### AC-8: Phân trang kết quả, loại sản phẩm không hợp lệ trước phân trang và giữ tham số
Given: từ khóa "Áo tắm" khớp với:
  - 13 sản phẩm ở trạng thái Đang bán, có ít nhất một biến thể ACTIVE có giá > 0 và đều thuộc giới tính "Nữ"
  - 1 sản phẩm ở trạng thái Đang bán, cũng thuộc giới tính "Nữ" nhưng bị loại do chỉ có các biến thể ở trạng thái INACTIVE
And: người dùng đang tìm kiếm với bộ lọc giới tính "Nữ" và tiêu chí sắp xếp "Giá tăng dần"
When: người dùng gửi yêu cầu tìm kiếm từ khóa "Áo tắm"
Then: hệ thống tính toán trên tập sản phẩm hợp lệ sau khi loại trừ, tổng số kết quả hiển thị là 13 sản phẩm
And: trang 1 hiển thị đúng 12 sản phẩm đầu tiên
When: người dùng bấm chuyển sang trang 2
Then: trang 2 hiển thị đúng 1 sản phẩm còn lại
And: không xảy ra lặp lại sản phẩm giữa trang 1 và trang 2 hoặc bỏ sót sản phẩm
And: từ khóa "Áo tắm", bộ lọc giới tính "Nữ" và tiêu chí sắp xếp "Giá tăng dần" vẫn được giữ nguyên trên URL query parameters

### AC-9: Không có kết quả tìm kiếm và trường hợp toàn bộ sản phẩm bị ẩn
Given: không có sản phẩm Đang bán nào khớp với từ khóa "xyz123", hoặc có sản phẩm khớp từ khóa "Áo lặn" nhưng tất cả sản phẩm đó đều không có biến thể ACTIVE có giá > 0
When: người dùng tìm từ khóa "xyz123" hoặc "Áo lặn"
Then: hệ thống hiển thị thông báo "Không có sản phẩm phù hợp"
And: tổng số kết quả hiển thị là 0, không hiển thị thanh phân trang và không sinh trang 0

### AC-10: Từ khóa bị thiếu, rỗng hoặc chỉ có khoảng trắng
Given: `exclude_accessories` dùng giá trị mặc định `false`
When: người dùng gửi tìm kiếm với ô trống, chỉ nhập khoảng trắng hoặc mở URL tìm kiếm không có `q`
Then: hệ thống trả HTTP 200 và hiển thị toàn bộ sản phẩm hợp lệ theo bộ lọc với tiêu đề "Tìm kiếm nâng cao"

### AC-11: Cắt tỉa khoảng trắng và giới hạn độ dài từ khóa tối đa 100 ký tự
Given: có sản phẩm Đang bán tên "Bikini chấm bi"
When: người dùng gửi tìm kiếm với chuỗi có khoảng trắng ở hai đầu "   Bikini chấm bi   "
Then: hệ thống tự động cắt tỉa khoảng trắng thành "Bikini chấm bi" và trả về sản phẩm "Bikini chấm bi" trong kết quả
And: nếu người dùng nhập chuỗi dài 120 ký tự bắt đầu bằng 100 ký tự hợp lệ và 20 ký tự thừa ở cuối, hệ thống tự động cắt lấy đúng 100 ký tự đầu tiên sau khi trim để thực hiện tìm kiếm

### AC-12: Số trang yêu cầu vượt quá tổng số trang
Given: kết quả tìm kiếm có sản phẩm và chỉ có 2 trang (tổng số trang = 2)
When: người dùng truy cập trang 5 trên URL query (`?q=bikini&page=5`)
Then: hệ thống hiển thị dữ liệu của trang 2 (trang cuối cùng)

### AC-13: Thông tin hiển thị trên thẻ sản phẩm và phân biệt biến thể
Given: sản phẩm A Đang bán có:
  - Biến thể 1: trạng thái `INACTIVE`, size S, giá 100.000đ, tồn kho = 10
  - Biến thể 2: trạng thái `ACTIVE`, size M, giá 200.000đ, tồn kho = 0
  - Biến thể 3: trạng thái `ACTIVE`, size L, giá 250.000đ, tồn kho = 0
  - Sản phẩm A đang có khuyến mãi theo sản phẩm giảm 10%
And: sản phẩm B Đang bán có biến thể `ACTIVE`, size M, giá 300.000đ, tồn kho = 5
When: người dùng tìm kiếm từ khóa khớp với cả sản phẩm A và B
Then: thẻ sản phẩm A hiển thị giá bán thấp nhất lấy từ biến thể ACTIVE có giá > 0 là 200.000đ (bỏ qua biến thể INACTIVE giá 100.000đ dù còn tồn kho)
And: giá sau khuyến mãi của sản phẩm A hiển thị là 180.000đ (200.000đ × 90%, làm tròn `ROUND_HALF_UP`)
And: thẻ sản phẩm A hiển thị nhãn "Hết hàng" (vì tất cả biến thể ACTIVE có giá > 0 đều có tồn kho bằng 0)
And: thẻ sản phẩm B hiển thị giá 300.000đ và không có nhãn "Hết hàng"

### AC-14: Tìm kiếm từ danh sách Redis và giữ HTTP header
Given: `catalog:products` chứa danh sách sản phẩm hợp lệ
When: người dùng gửi yêu cầu tìm kiếm thường trên trang đầy đủ hoặc mảnh HTMX
Then: hệ thống lọc và phân trang từ danh sách Redis, không truy vấn lại danh sách từ DB
And: phản hồi có `Cache-Control: private, no-cache` và không có `ETag`

### AC-15: Điều hướng xem chi tiết sản phẩm
Given: người dùng đang ở trang kết quả tìm kiếm có sản phẩm "Bikini hoa nhí"
When: người dùng bấm vào thẻ sản phẩm "Bikini hoa nhí"
Then: hệ thống điều hướng người dùng tới trang chi tiết của sản phẩm đó (UC-12)

### AC-16: Giá trị lọc trên URL không tồn tại
Given: trong hệ thống không tồn tại danh mục có tên "danh-muc-la"
When: người dùng tìm từ khóa "Bikini" và truy cập URL có bộ lọc danh mục không tồn tại (`?q=bikini&category=danh-muc-la`)
Then: hệ thống bỏ qua tiêu chí lọc danh mục đó và hiển thị danh sách kết quả tìm kiếm theo từ khóa "Bikini" cùng các tiêu chí hợp lệ còn lại

### AC-17: Lọc giá trên thẻ trước phân trang
Given: 13 sản phẩm hợp lệ có giá trên thẻ 300.000 VND và một sản phẩm hợp lệ khác có giá 500.000 VND, đều khớp các tiêu chí còn lại
When: gửi min_price=300000, max_price=300000
Then: tổng số là 13, trang đầu có 12 sản phẩm và trang hai có 1; sản phẩm 500.000 VND bị loại trước khi đếm
And: khoảng giá giữ nguyên khi chuyển trang; thay đổi tiêu chí lọc hoặc sắp xếp quay về trang 1

### AC-18: Kiểm tra giá trị cận tại server
Given: người dùng nhập cận khoảng giá
When: cận âm, có phần thập phân, không phải số, vượt 999999999999 hoặc min_price lớn hơn max_price
Then: trả HTTP 400 và không thực hiện lọc với cận không hợp lệ
And: một cận trống không giới hạn phía đó; cả hai cận trống không áp dụng lọc giá; min_price=0 hợp lệ

### AC-19: Giá biến thể khác không thay đổi giá dùng để lọc
Given: sản phẩm có giá thấp nhất trên thẻ là 300.000 VND và một size khác có giá 500.000 VND
When: lọc khoảng 400.000 đến 600.000 VND
Then: sản phẩm không xuất hiện vì giá trên thẻ nằm ngoài khoảng, dù có một biến thể nằm trong khoảng

### AC-20: Sắp xếp tên A–Z và Z–A
Given: có sản phẩm hợp lệ khớp các bộ lọc hiện tại với tên khác nhau
When: chọn Tên A–Z (sort=name_asc) hoặc Tên Z–A (sort=name_desc)
Then: sắp xếp toàn bộ tập hợp lệ theo lower(unaccent(product_name)) tăng hoặc giảm trước khi phân trang, giữ bộ lọc và khoảng giá; đổi sắp xếp quay về trang 1

### AC-21: Tên trùng sau chuẩn hóa vẫn phân trang ổn định
Given: các tên khác nhau về dấu hoặc hoa/thường nhưng có cùng lower(unaccent(product_name))
When: sắp xếp theo tên ở một trong hai chiều
Then: các sản phẩm bằng tên chuẩn hóa luôn dùng product_id tăng dần làm khóa phụ, không đảo chiều khóa phụ theo tên

### AC-22: Chọn nhiều danh mục và kết hợp với tiêu chí khác
Given: có sản phẩm Đang bán có biến thể hợp lệ thuộc các danh mục và giới tính khác nhau
When: người dùng chọn hai danh mục và lọc theo một giới tính
Then: danh sách gồm sản phẩm thuộc một trong hai danh mục và đồng thời có giới tính đã chọn

### AC-23: Bỏ chọn hết danh mục
Given: người dùng đang lọc theo danh mục và đã chọn tiêu chí lọc khác
When: người dùng bỏ chọn hết checkbox Danh mục
Then: danh sách hiển thị toàn bộ sản phẩm hợp lệ thỏa các tiêu chí còn lại ở trang 1

### AC-24: Chọn nhiều bộ sưu tập và kết hợp với danh mục
Given: có sản phẩm Đang bán hợp lệ thuộc một hoặc cả hai bộ sưu tập được chọn, nằm trong các danh mục khác nhau
When: người dùng gửi hai tham số `collection` theo tên
Then: danh sách gồm hợp sản phẩm của hai bộ sưu tập, mỗi sản phẩm xuất hiện một lần
And: nếu gửi thêm `category` theo tên thì chỉ giữ các sản phẩm trong hợp kết quả thuộc danh mục đã chọn

### AC-25: Lọc sản phẩm bán chạy trong tuần
Given: top 15 có hơn 10 sản phẩm hợp lệ, và sản phẩm hợp lệ thứ 11 khớp một bộ lọc bổ sung
When: người dùng mở `/api/v1/catalog/search?best_sellers=week` rồi áp dụng bộ lọc
Then: mặc định lấy tối đa 10 sản phẩm hợp lệ theo hạng tuần, hiển thị còn hàng trước và giữ hạng trong từng nhóm
And: tiêu chí bổ sung áp dụng theo AND trong tập 10 sản phẩm đã chọn, không lấy bù từ sản phẩm hợp lệ thứ 11
And: đổi sắp xếp, phân trang hoặc áp dụng bộ lọc giữ `best_sellers=week`

### AC-26: Xóa toàn bộ bộ lọc
Given: trang tìm kiếm có từ khóa, tham số loại trừ phụ kiện và các bộ lọc khác
When: người dùng bấm "Xóa bộ lọc"
Then: mở `/api/v1/catalog/search` ở trang 1, giữ `q` và `exclude_accessories` nếu có, xóa các tham số còn lại và áp dụng thứ tự mặc định

## Dependencies
- **Upstream UC:** UC-14 Quản lý sản phẩm, UC-16 Quản lý giá bán theo size, UC-17 Quản lý danh mục, bộ sưu tập và thuộc tính, UC-28 Quản lý khuyến mãi theo sản phẩm
- **Downstream UC:** UC-12 Xem chi tiết sản phẩm
- **Internal Services:**
  - Module `promotion`: Service công khai để lấy thông tin khuyến mãi theo sản phẩm đang hiệu lực.
- **External Systems:** không có

### AC-27: Nhân viên thay đổi sản phẩm làm mới danh sách cache
Given: danh sách sản phẩm đã có trong `catalog:products`
When: Nhân viên sửa tên hoặc giá sản phẩm và DB commit thành công
Then: hệ thống xóa key `catalog:products`
And: lượt tìm kiếm tiếp theo hiển thị dữ liệu mới và ghi lại key với TTL 3600 giây

### AC-28: Tìm kiếm dùng DB khi Redis lỗi
Given: Redis lỗi khi đọc hoặc ghi `catalog:products`
When: người dùng yêu cầu tìm kiếm
Then: HTTP 200 trả đúng kết quả lọc từ danh sách DB và ghi log cảnh báo Redis

### AC-29: Sản phẩm còn hàng đứng trước khi tìm kiếm
Given: A còn hàng, được tạo ngày 01/11 và có giá cao hơn B; B hết hàng, được tạo ngày 10/11; cả hai khớp từ khóa
When: người dùng tìm theo từ khóa, dùng thứ tự mặc định hoặc Giá tăng dần
Then: A đứng trước B trong cả hai trường hợp

### AC-30: Bán chạy trong tuần ưu tiên còn hàng trong tập 10 đã chọn
Given: top 10 hợp lệ có cả sản phẩm còn hàng và hết hàng, sản phẩm hết hàng xếp hạng cao nhất và có giá thấp nhất, sản phẩm hợp lệ hạng 11 còn hàng
When: người dùng lọc Bán chạy trong tuần ở thứ tự mặc định hoặc Giá tăng dần
Then: nhóm còn hàng đứng trước nhóm hết hàng; từng nhóm giữ hạng tuần hoặc thứ tự giá tương ứng; sản phẩm hạng 11 không được đưa vào kết quả

## Notes
- Thẻ kết quả tìm kiếm, gồm danh sách bán chạy trong tuần, có khung thêm nhanh theo UC-18 1a.
- **Ranh giới Modular Monolith (AGENTS.md):** Module `catalog` không truy cập trực tiếp bảng `promotion.product_promotion`; dữ liệu khuyến mãi lấy qua Service công khai của promotion. Tồn kho (`catalog.variant.variant_quantity`) thuộc module catalog nên đọc trực tiếp trong catalog (bỏ `inventory.stock`, developer chốt 06/12/2026).
- **Tiền tệ & Số học tài chính (AGENTS.md):** Tiền tệ luôn biểu diễn bằng số nguyên VND. Mức giá sau khuyến mãi được tính toán và làm tròn theo phương thức `ROUND_HALF_UP`.
- **Constraint Cache (BR-GIAIDOAN1, dev đổi 03/12/2026):**
  - Trang tìm kiếm lọc, sắp xếp và phân trang trong Python từ `catalog:products` (TTL 3600 giây) và lựa chọn trong `catalog:taxa`. `q` so khớp chuỗi con trên tên và mô tả, bỏ dấu và không phân biệt hoa thường. Khi cache miss hoặc Redis lỗi, tải danh sách từ DB và trả kết quả lọc từ dữ liệu vừa tải.
  - HTTP header của phản hồi tìm kiếm: `Cache-Control: private, no-cache`, không dùng `ETag`.
- **Out of Scope (BR-GIAIDOAN1):** bộ lọc nâng cao, tự động gợi ý từ khóa (autocomplete), tìm kiếm mờ (fuzzy search) ở Giai đoạn 1.

### Quyết định đã chốt
- Tùy chọn Bán chạy nhất chỉ hiển thị ở trạng thái disabled với nhãn chưa tích hợp; chưa mở rộng Reporting/Ordering và không tạo xếp hạng giả (developer chốt 28/11/2026).
- Bổ sung Tên A–Z và Tên Z–A bằng sort=name_asc/name_desc; so sánh lower(unaccent(product_name)), dùng product_id ASC khi bằng nhau (developer yêu cầu 28/11/2026).
- Bổ sung khoảng giá theo giá thấp nhất trên thẻ; hai cận bao gồm biên, kiểm tra tại server và lọc trước đếm/phân trang (developer chốt 28/11/2026).
- Lọc sản phẩm theo giới tính, size, danh mục, bộ sưu tập (đã chốt 15/11/2026).
- Lượt D lưu danh sách sản phẩm dùng chung trong Redis và trả HTML theo AC-14. Tìm Bán chạy trong tuần áp dụng AC-25, kiểm tra và lọc tập sản phẩm hiện hành từ DB.
- Tìm kiếm không phân biệt chữ hoa, chữ thường và dấu tiếng Việt (tương đương `unaccent` + `ILIKE` với tiếng Việt) trên `product_name` và `product_description` của các sản phẩm có `product_status = 'ACTIVE'` (Q1 đã chốt 22/11/2026).
- Hỗ trợ bộ lọc kết hợp (giới tính, size, danh mục, bộ sưu tập) trên kết quả tìm kiếm theo logic AND; khi lọc, đổi sắp xếp hoặc chuyển trang luôn duy trì từ khóa tìm kiếm `q` trên URL query parameters (Q2 đã chốt 22/11/2026).
- Sắp xếp mặc định theo sản phẩm mới nhất (`product_created_at` giảm dần) (Q3 đã chốt 22/11/2026).
- `q` là tham số tùy chọn. Khi thiếu tham số hoặc chỉ còn chuỗi rỗng sau khi cắt khoảng trắng hai đầu, hệ thống hiển thị toàn bộ sản phẩm hợp lệ theo bộ lọc. Nếu từ khóa sau khi cắt khoảng trắng dài hơn 100 ký tự, hệ thống tự lấy 100 ký tự đầu để tìm kiếm (Q4 đã chốt 22/11/2026).
- Các ô Đồ bơi ở trang chủ dùng `exclude_accessories=true` để loại danh mục "Phụ kiện". Đổi bộ lọc, đổi sắp xếp và chuyển trang giữ `q`, `exclude_accessories` và `best_sellers`. "Xóa bộ lọc" giữ `q` và `exclude_accessories` nếu có, bỏ các tham số còn lại và về trang 1 (developer chốt 05/12/2026).
- Thẻ sản phẩm hiển thị: ảnh đại diện (`gallery_order_no = 1`), tên sản phẩm. Giá bán thấp nhất theo size và dùng để sắp xếp chỉ lấy từ các biến thể `ACTIVE` có `variant_sell_price > 0`, không xét tồn kho để tính giá. Giá sau khuyến mãi theo sản phẩm (nếu có) tính trên mức giá này và làm tròn theo quy tắc `ROUND_HALF_UP`. Nhãn "Hết hàng" hiển thị khi không có biến thể `ACTIVE` có giá > 0 nào còn tồn khả dụng > 0 (Q6 đã chốt 22/11/2026, đồng bộ ngày 23/11/2026 theo UC-10).
- Loại trừ sản phẩm cha `ACTIVE` không còn bất kỳ biến thể `ACTIVE` có `variant_sell_price > 0` nào khỏi tập kết quả tìm kiếm TRƯỚC KHI tính tổng số, tổng trang và phân trang LIMIT/OFFSET. Không ẩn sản phẩm chỉ vì hết tồn kho. Nếu tập còn lại rỗng thì dùng luồng không có kết quả (3a), không sinh trang 0 (đồng bộ ngày 23/11/2026 theo UC-10/UC-14).
- Phân trang cố định 12 sản phẩm/trang; số trang vượt quá tổng số trang (khi có sản phẩm) thì hiển thị trang cuối; không có kết quả hiển thị thông báo "Không có sản phẩm phù hợp" (Q6 đã chốt 22/11/2026).
- Sản phẩm còn hàng đứng trước sản phẩm hết hàng theo mọi tiêu chí (06/12/2026). Trong mỗi nhóm tồn kho, các tiêu chí sắp xếp dùng `product_id ASC` làm khóa phụ cuối cùng: `product_created_at DESC, product_id ASC`; `effective_min_price ASC, product_id ASC`; `effective_min_price DESC, product_id ASC` nhằm đảm bảo dữ liệu cố định không bị lặp hay bỏ sót sản phẩm khi chuyển trang hoặc reload (Q10 đã chốt 23/11/2026, bổ sung tie-breaker ngày 23/11/2026).
- Sản phẩm thuộc 0..N danh mục qua `catalog.product_category` (developer chốt 06/12/2026). Lọc danh mục và `exclude_accessories` dựa trên quan hệ thuộc danh mục; sản phẩm chưa thuộc danh mục nào vẫn có trong kết quả tìm kiếm và bộ sưu tập.
- Danh mục và Bộ sưu tập chọn nhiều giá trị theo OR trong từng tiêu chí và tự gửi khi đổi checkbox. Giới tính, Size và Nhóm phụ kiện chọn tối đa một giá trị. Các tiêu chí kết hợp theo AND (Q7 cập nhật 03/12/2026 theo D13, D15, D16 và Q3 lượt B2).
- 06/12/2026: bỏ nhóm Size khỏi khung lọc Tìm kiếm nâng cao; tham số `size` trên URL vẫn được hỗ trợ (luồng 5b).
- Lọc theo size: sản phẩm có ít nhất một biến thể size đó, không xét còn hàng hay hết hàng và không tự thêm điều kiện ACTIVE cho bộ lọc size (Q8 đã chốt 22/11/2026, xác nhận ngày 23/11/2026).
- Bỏ qua từng giá trị lọc không tồn tại trên URL. Chỉ bỏ cả tiêu chí khi tiêu chí đó không còn giá trị hợp lệ (Q9 đã chốt 22/11/2026).

### Giả định [GD]
- Hiện tại không còn giả định nội bộ hoặc câu hỏi mở nào bị chặn cho UC-11 (toàn bộ các quyết định và dependency đồng bộ đã được developer phê duyệt chốt).

## History
- v1 (2026-11-15): initial
- v2 (2026-11-22): chốt Q1 đến Q6: đồng bộ cache theo BR-GIAIDOAN1 (không cache kết quả tìm kiếm ở Redis), chốt phạm vi tìm kiếm unaccent trên tên và mô tả sản phẩm, bổ sung bộ lọc kết hợp (giới tính, size, danh mục, bộ sưu tập), chốt sắp xếp mặc định mới nhất, chuẩn hóa phân trang 12 sp/trang và xử lý từ khóa rỗng/trim/cắt lấy 100 ký tự đầu; bổ sung AC-2, AC-5 đến AC-15. Tách bạch các giả định Q7, Q8, Q9 chờ developer quyết định.
- v3 (2026-11-22): chốt toàn bộ Q7 (mỗi tiêu chí 1 giá trị), Q8 (lọc size không xét tồn kho), Q9 (bỏ qua giá trị lọc không hợp lệ trên URL); gỡ bỏ toàn bộ nhãn [GD]; bổ sung AC-16; chuyển Status sang ready.
- v4 (2026-11-23): mở đợt rà soát vòng 2; xử lý phát hiện #6 và phối hợp #2: developer chốt "accept" cho UC-11-Q10 (sắp xếp giá tăng/giảm theo giá thực tế thấp nhất sau khuyến mãi theo sản phẩm, làm tròn ROUND_HALF_UP); cập nhật 5d, AC-6 (bổ sung cả hai nhánh sắp xếp Giá tăng dần và Giá giảm dần cùng fixture A 150k và B 200k), Quyết định đã chốt; ghi nhận Dependency #2 chờ đồng bộ từ UC-10; giữ Status draft.
- v5 (2026-11-23): developer phê duyệt đồng bộ toàn diện catalog theo UC-10 và UC-14: gỡ bỏ Dependency #2; chốt giá min và sắp xếp chỉ từ biến thể ACTIVE có giá > 0 (không xét tồn); nhãn Hết hàng khi không có biến thể ACTIVE có giá > 0 nào còn tồn > 0; loại sản phẩm cha không có biến thể ACTIVE có giá > 0 trước khi tính tổng số/phân trang; bổ sung khóa phụ `product_id ASC` cho cả 3 tiêu chí sắp xếp; chuẩn hóa fixture qua các trang trong AC-6 (15 sản phẩm phân bổ trang 1: 12 SP, trang 2: 3 SP cho cả 2 chiều tăng/giảm) và AC-8 (13 SP hợp lệ + 1 SP bị loại đều khớp giới tính Nữ); chuyển Status sang ready.
- v6 (2026-11-28): developer chấp thuận bổ sung bộ lọc khoảng giá hoạt động thật theo giá trên thẻ; thêm min_price/max_price, quy tắc cận và AC-17..19.
- v7 (2026-11-28): thêm sắp xếp Tên A–Z/Z–A, giữ bộ lọc và khóa phụ product_id ASC; bổ sung AC-20..21.
- v8 (2026-11-30): `q` trống hiển thị toàn bộ sản phẩm. Thêm `exclude_accessories` cho ô Đồ bơi trang chủ (dev chốt) và giữ quy tắc tự cắt từ khóa dài hơn 100 ký tự.
- v9 (2026-12-03): cập nhật Q7 và luồng lọc Danh mục chọn nhiều (OR). Bổ sung AC-22 và AC-23.
- v10 (2026-12-03): gộp các trang danh sách vào trang tìm kiếm với tiêu đề cố định, lọc theo tên và nhóm phụ kiện; cập nhật Q7, E3 và bổ sung AC-24 cho bộ sưu tập chọn nhiều.
- v11 (2026-12-03): thêm bộ lọc bán chạy trong tuần và cập nhật hành vi "Xóa bộ lọc" theo Lượt C, AC-25 và AC-26.
- v12 (2026-12-06): ưu tiên sản phẩm còn hàng trước khi phân trang, gồm bộ lọc bán chạy trong tuần. Thêm AC-29 và AC-30.
- v12 (2026-12-03): dùng danh sách đã cache để tìm kiếm. Cập nhật AC-14 và thêm AC-27, AC-28.
- v13 (2026-12-03): thêm khung thêm nhanh vào thẻ kết quả tìm kiếm theo UC-18 1a (Lượt E).
- v14 (2026-12-06): sản phẩm thuộc 0..N danh mục; làm rõ lọc `category` theo quan hệ thuộc ít nhất một danh mục và `exclude_accessories` loại sản phẩm thuộc danh mục "Phụ kiện".
- (2026-12-05): theo quyết định dev giữ từ khóa và bộ lọc loại trừ phụ kiện khi xóa bộ lọc.
- (2026-12-05): đồng bộ AC-26 và Notes với hành vi "Xóa bộ lọc" ở B-8.
- v15 (2026-12-06): tồn kho xác định nhãn "Hết hàng" đọc từ `catalog.variant.variant_quantity` trong module catalog, bỏ `inventory.stock` và Service inventory (Main Flow bước 5, Internal Services, Notes).
