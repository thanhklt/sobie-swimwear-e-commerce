# UC-14: Quản lý sản phẩm

## Metadata
- **ID:** UC-14
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Nhân viên (Khách hàng và Admin không có quyền truy cập chức năng này).

## Trigger
Nhân viên mở mục Sản phẩm trong portal quản trị.

## Preconditions
- Nhân viên đã đăng nhập thành công vào portal quản trị (UC-02).
- Hệ thống đã có danh sách Giới tính và danh sách Size cố định theo dữ liệu seed để chọn (không có màn hình quản lý giới tính, size). Sản phẩm thuộc đúng một danh mục và có thể thuộc 0..N bộ sưu tập.
- Sau khi bất kỳ biến thể nào của sản phẩm thuộc phiếu nhập `CONFIRMED`, Nhân viên vẫn được sửa Mô tả, trạng thái bán, giá bán theo size (UC-16) và danh mục nếu tương thích size. Liên kết bộ sưu tập được quản lý ở UC-17. Các thao tác đổi tên, giới tính, gallery và thêm biến thể bị khóa. Phiếu `DRAFT` hoặc `CANCELLED` chưa kích hoạt khóa chỉnh sửa.

## Main Flow
1. Hệ thống hiển thị danh sách sản phẩm có phân trang cố định 20 sản phẩm/trang, sắp xếp theo sản phẩm mới tạo nhất lên đầu (`product_created_at` giảm dần). Màn hình hỗ trợ:
   - Tìm kiếm theo Tên sản phẩm hoặc Mã sản phẩm (`SP-xxxx`).
   - Lọc theo Trạng thái (Tất cả / Đang bán / Ngừng bán), Danh mục (sản phẩm thuộc danh mục đã chọn, qua `catalog.product.product_category_key`), Giới tính.
   - Mỗi dòng hiển thị: Mã sản phẩm, Ảnh đại diện (ảnh vị trí số 1), Tên sản phẩm, Danh mục duy nhất của sản phẩm, Giới tính, Trạng thái (Đang bán / Ngừng bán), Ngày tạo.
2. Nhân viên chọn "Thêm sản phẩm".
3. Nhân viên nhập thông tin sản phẩm:
   - Tên sản phẩm (bắt buộc, tối đa 255 ký tự, không trùng với tên sản phẩm đã có).
   - Mô tả (tùy chọn).
   - Giới tính (bắt buộc, chọn đúng 1 giới tính từ danh sách giới tính cố định).
   - Danh mục (bắt buộc, chọn đúng một mục, đặt trước khối size).
   - Khi chọn hoặc đổi danh mục, HTMX gọi `GET /api/v1/catalog/staff/products/new/sizes?category_key=<uuid>`, thay khối size và giá, bỏ lựa chọn và giá cũ. APPAREL cho chọn một hoặc nhiều size XS–4XL. SHOES cho chọn một hoặc nhiều size 36–44. FREE hiển thị Free size và tự tạo đúng một biến thể, không yêu cầu chọn.
   - Giá bán cho từng size đã chọn (bắt buộc, số nguyên VND > 0, < 10^12). Free size cũng bắt buộc nhập giá.
   - Bộ sưu tập quản lý tại UC-17.
   - Bộ ảnh (gallery): có thể chọn một hoặc nhiều tệp JPEG, PNG hoặc WebP, tối đa 5 MB mỗi ảnh. Trước khi lưu, Nhân viên có thể xem trước, kéo thả hoặc bấm Lên/Xuống để đổi thứ tự và gỡ từng ảnh. Ảnh đầu là ảnh đại diện. Có thể để trống và thêm sau.
   - Không nhập bảng size: cửa hàng dùng một bảng size chung cố định (BR-002).
4. Nhân viên bấm "Lưu sản phẩm".
5. Trong CÙNG MỘT Database Transaction duy nhất (bảo đảm tính nguyên tử từ bước kiểm tra đến ghi):
   - Không khóa dòng Giới tính và Size: hai danh sách cố định theo seed, không có màn hình sửa hoặc xóa trên portal. Khóa ngoại của CSDL bảo đảm giá trị được chọn còn tồn tại; nếu không tồn tại (form cũ) thì rollback và yêu cầu tải lại form (dev chốt 06/12/2026).
   - Hệ thống chuẩn hóa cắt bỏ khoảng trắng thừa ở đầu và cuối tên sản phẩm (`trim()`).
   - Kiểm tra các trường bắt buộc (Tên sản phẩm, Giới tính, Danh mục và ít nhất một Size nếu loại size là APPAREL hoặc SHOES) -> nếu thiếu hoặc để trống sau khi trim thì rollback và chuyển sang Exception E1.
   - Kiểm tra mỗi size đã chọn hoặc Free size do hệ thống tự chọn có giá bán hợp lệ. Nếu thiếu hoặc sai thì từ chối cả lần lưu theo E1. Bỏ qua giá kèm theo size không được chọn.
   - Kiểm tra độ dài tên sản phẩm không vượt quá 255 ký tự -> nếu vượt quá rollback và chuyển sang Exception E1.
   - Kiểm tra tính duy nhất của tên sản phẩm nguyên tử (yêu cầu cơ chế bảo đảm duy nhất toàn cục như unique index ở database hoặc advisory lock, phân biệt với khóa dòng sản phẩm đơn lẻ): so sánh chuỗi sau khi trim, không phân biệt hoa/thường, không cho phép trùng với bất kỳ sản phẩm nào khác trong hệ thống (kể cả khi có 2 request gửi đồng thời) -> nếu trùng rollback và chuyển sang Exception E1.
   - Tự động cấp mã sản phẩm duy nhất `product_id` theo định dạng `SP-<4 số tăng dần>` (ví dụ SP-0001, không cho sửa).
   - Tạo bản ghi sản phẩm trong bảng `catalog.product` với tên sản phẩm đã trim (giữ nguyên định dạng chữ hoa/thường nhân viên nhập), trạng thái mặc định `INACTIVE` (Ngừng bán), `product_total_score_review = 0`.
   - Với mỗi size đã chọn, tạo một bản ghi `catalog.variant`: SKU `variant_id` sinh theo quy tắc `<mã SP>-<SIZE>` của UC-15, `variant_sell_price` là giá đã nhập cho size đó. Biến thể mới có tồn kho `variant_quantity = 0` và giá vốn `variant_cost_price = 0` theo DEFAULT cột, không tạo dòng tồn kho riêng (developer chốt 06/12/2026). SKU trùng hoặc vượt 60 ký tự thì rollback toàn bộ, không tạo sản phẩm, báo lỗi như UC-15 E4 [GD].
   - Lỗi kỹ thuật khi tạo biến thể: rollback toàn bộ, không lưu sản phẩm hay biến thể nào (AC-32).
   - Ghi `product_category_key` bắt buộc và kiểm tra size thuộc loại của danh mục trong cùng transaction với tạo sản phẩm và biến thể. Sản phẩm mới chưa thuộc bộ sưu tập.
   - Sau khi có mã sản phẩm, tải các ảnh hợp lệ lên Cloudflare R2. Lưu URL công khai vào `catalog.gallery.gallery_url` với `gallery_order_no` đánh số liên tục từ 1 theo thứ tự gửi tệp.
6. Hệ thống commit Database Transaction thành công, hiển thị thông báo "Thêm sản phẩm thành công" và chuyển đến màn hình chi tiết sản phẩm vừa tạo.
7. Nhân viên tiếp tục cấu hình sản phẩm:
   - Bổ sung ảnh gallery nếu chưa có (Alternative Flow 2d).
   - Thêm biến thể qua UC-15 nếu cần (các biến thể ban đầu đã được tạo ở bước 5).
   - Có thể chuyển danh mục hoặc gắn bộ sưu tập tại UC-17.
   - Sửa giá theo size qua UC-16 khi cần.
8. Nhân viên chọn "Đang bán" và lưu. Nhân viên có thể đổi sang Đang bán hoặc Ngừng bán bất cứ lúc nào, kể cả sau phiếu nhập `CONFIRMED`. Thao tác đổi trạng thái không phụ thuộc vào biến thể, ảnh, giá hay tồn kho.
9. Trong một transaction, hệ thống khóa dòng sản phẩm cha `FOR UPDATE`, cập nhật `product_status` và `product_updated_at`, rồi commit. Sau commit gửi `DEL catalog:products catalog:taxa`. Nếu Redis lỗi, áp dụng E9.
10. Storefront chỉ đưa sản phẩm Đang bán có ít nhất một biến thể giá hợp lệ vào danh sách công khai. Khi chưa có giá hợp lệ, trang chi tiết vẫn hiển thị thông tin và vô hiệu hóa thao tác mua theo UC-12. Khách chỉ mua được size có giá hợp lệ và đủ tồn. Nếu mọi size có giá đã hết tồn, thẻ sản phẩm hiển thị "Hết hàng".

## Alternative Flows

- **1a. Tìm kiếm, lọc và phân trang danh sách:**
  - Điều kiện vào: Nhân viên nhập từ khóa tìm kiếm (theo tên hoặc mã `SP-xxxx`), chọn bộ lọc (trạng thái, danh mục, giới tính) hoặc chuyển trang tại danh sách sản phẩm.
  - Xử lý: Hệ thống truy vấn trực tiếp Database (không cache theo quy định portal quản trị), trả về danh sách sản phẩm thỏa mãn điều kiện tìm kiếm/lọc và phân trang tương ứng (20 sản phẩm/trang). Lọc theo danh mục giữ sản phẩm có `product_category_key` bằng khóa danh mục đã chọn.

- **2a. Sửa sản phẩm:**
  - Điều kiện vào: Nhân viên chọn sửa một sản phẩm từ danh sách hoặc màn hình chi tiết.
  - Xử lý:
    1. Form có Tên sản phẩm, Mô tả, Giới tính và Danh mục. Mã sản phẩm chỉ đọc. Size quản lý ở UC-15 và bộ sưu tập ở UC-17. Sau phiếu `CONFIRMED`, tên và giới tính chỉ đọc. Nhân viên vẫn có thể sửa mô tả và đổi sang danh mục tương thích size.
    2. Nhân viên sửa thông tin và bấm "Lưu thay đổi".
    3. Trong CÙNG MỘT Database Transaction duy nhất (bảo đảm tính nguyên tử từ kiểm tra đến ghi):
       - Đổi Giới tính không khóa dòng giới tính (danh sách cố định, dev chốt 06/12/2026); khóa ngoại của CSDL bảo đảm giá trị còn tồn tại. Giá trị không hợp lệ thì rollback, yêu cầu tải lại form.
       - Khóa dòng sản phẩm cha `FOR UPDATE` và kiểm tra phiếu `CONFIRMED` qua facade inventory. Nếu đã nhập kho, form thông tin chỉ lưu Mô tả, danh mục tương thích và dấu thời gian sửa. Request sửa tên hoặc giới tính bị từ chối toàn bộ theo E10. Đổi trạng thái bán dùng thao tác riêng tại bước 8–9.
       - Hệ thống chuẩn hóa cắt khoảng trắng thừa đầu/cuối của tên sản phẩm (`trim()`), kiểm tra độ dài tối đa 255 ký tự, kiểm tra đủ trường bắt buộc.
       - Kiểm tra tính duy nhất tên sản phẩm nguyên tử: cho phép giữ nguyên tên hiện tại của chính sản phẩm đang sửa, nhưng chặn nếu trùng với bất kỳ sản phẩm nào khác trong hệ thống (so sánh chuỗi sau khi trim, không phân biệt hoa/thường). Nếu không hợp lệ -> rollback và chuyển sang Exception E1.
       - Trước khi đổi danh mục, kiểm tra mọi biến thể thuộc loại size của danh mục đích. Từ chối toàn bộ lần lưu nếu có size không tương thích.
       - Cập nhật thông tin trong bảng `catalog.product` với tên đã trim (giữ nguyên định dạng hoa/thường nhập) và ghi nhận `product_updated_at = now()`.
    4. Sau khi Database Transaction commit thành công:
       - Hệ thống gửi `DEL catalog:products` tới Redis để làm mới cache storefront ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB, cache storefront làm mới sau tối đa TTL 1 giờ hoặc lần `DEL` thành công tiếp theo (Exception E9).
       - Hệ thống hiển thị thông báo "Cập nhật sản phẩm thành công".

- **2b. Ngừng bán sản phẩm:**
  - Điều kiện vào: Sản phẩm đang ở trạng thái `ACTIVE` (Đang bán). Nhân viên bấm "Ngừng bán" và xác nhận.
  - Xử lý:
    1. Trong transaction, khóa dòng sản phẩm cha `FOR UPDATE` rồi cập nhật trạng thái sang `INACTIVE` và `product_updated_at`. Thao tác này áp dụng cả với sản phẩm đã có phiếu `CONFIRMED`.
    2. Sau khi Database Transaction commit thành công:
       - Hệ thống gửi `DEL catalog:products catalog:taxa` tới Redis để làm mới cache công khai ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB, vẫn thông báo thành công cho Nhân viên (Exception E9); độ trễ tối đa TTL 1 giờ chỉ áp dụng cho các dữ liệu đọc từ cache công khai.
    3. Tác động trạng thái Ngừng bán trên hệ thống và storefront:
       - **Đối với dữ liệu đọc trực tiếp từ Database (không qua cache Redis công khai):** Request mới ngay lập tức nhận diện trạng thái `INACTIVE` từ Database kể cả khi Redis báo lỗi xóa key:
         + Trang chi tiết (UC-12) báo không tìm thấy sản phẩm.
         + Danh sách yêu thích của khách hàng đã đăng nhập (UC-38, không cache) lập tức hiển thị nhãn "Ngừng bán" và vô hiệu hóa nút xem chi tiết.
         + Khối Top 5 bán chạy trên trang chủ khi render (UC-09, BR-002) luôn lọc theo trạng thái sản phẩm hiện hành từ Database nên sản phẩm tự động biến mất ngay mà không cần chờ tác vụ định kỳ 10 phút của reporting.
         + Mọi thao tác mua hàng (thêm vào giỏ UC-18, đặt hàng COD UC-19, đặt hàng QR UC-20 ở giai đoạn 2) luôn đọc trạng thái trực tiếp từ Database và lập tức từ chối khi sản phẩm cha ở trạng thái `INACTIVE`.
       - **Đối với danh sách đọc từ cache công khai (UC-09 Khám phá thêm, UC-10/11 tìm kiếm):**
         + Khi Redis thực hiện `DEL` thành công: lượt tải danh sách tiếp theo đọc DB và loại sản phẩm khỏi kết quả.
         + Khi Redis lỗi sau commit: chỉ các dữ liệu cache công khai này mới có thể trễ tối đa theo TTL dự phòng còn lại (tối đa 1 giờ) hoặc cho đến lần `DEL` thành công tiếp theo.
       - **Lưu ý về client đang mở sẵn:** Khách hàng đang mở sẵn màn hình trên trình duyệt cần tải lại trang (reload) để thấy trạng thái mới; cơ chế hết hạn cache TTL không tự động làm thay đổi giao diện trình duyệt đã nạp sẵn DOM.
    4. Hệ thống hiển thị thông báo "Đã chuyển sản phẩm sang trạng thái Ngừng bán".

- **2c. Giữ sản phẩm và biến thể đã tạo:** Portal không cung cấp nút hoặc endpoint xóa sản phẩm hay biến thể. Để dừng bán toàn bộ size, Nhân viên chuyển sản phẩm sang Ngừng bán theo luồng 2b. Hệ thống giữ bản ghi, tồn kho, SKU, ảnh, danh mục, bộ sưu tập và các liên kết đến giao dịch.

- **2d. Quản lý bộ ảnh (gallery):**
  - Điều kiện vào: Nhân viên mở mục Quản lý ảnh của sản phẩm.
  - Xử lý:
    1. Nhân viên có thể thực hiện:
       - Thêm ảnh mới: chọn một hoặc nhiều tệp JPEG, PNG hoặc WebP hợp lệ để tải lên R2. Có thể đặt ảnh mới vào vị trí bất kỳ cùng các ảnh đã lưu. Nếu yêu cầu không gửi vị trí ảnh mới thì nối sau các ảnh đã lưu còn giữ lại.
       - Đổi thứ tự hiển thị: xem trước rồi kéo thả hoặc bấm Lên/Xuống để thay đổi vị trí các ảnh.
       - Xóa ảnh: chọn xóa một hoặc nhiều ảnh khỏi gallery.
    2. Trong Database Transaction: khóa dòng sản phẩm cha (`SELECT ... FOR UPDATE` trên bảng `catalog.product`), kiểm tra phiếu `CONFIRMED` qua Service công khai `inventory`; nếu có thì chặn toàn bộ thao tác thêm/xóa/đổi thứ tự ảnh theo E10.
    3. Kiểm tra điều kiện ràng buộc: Nếu sản phẩm đang ở trạng thái `ACTIVE` (Đang bán) mà thao tác xóa ảnh làm bộ ảnh rỗng (0 ảnh) -> hệ thống từ chối xóa và chuyển sang Exception E7.
    4. Hệ thống tự động chuẩn hóa và đánh lại số thứ tự `gallery_order_no` thành dãy số nguyên liên tục 1, 2, 3... đến N.
       - Ảnh có `gallery_order_no = 1` mặc định là ảnh đại diện (thumbnail) của sản phẩm trên storefront và quản trị.
       - Cập nhật các bản ghi trong bảng `catalog.gallery`. Đổi thứ tự giữ nguyên tên và URL của những ảnh đã có.
    5. Sau khi Database Transaction commit thành công:
       - Chỉ dọn object ảnh do thao tác Gallery quản lý khi URL đã hết tham chiếu trong DB.
       - Gửi `DEL catalog:products` ở Redis để làm mới cache ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB (Exception E9), cache storefront làm mới sau tối đa TTL 1 giờ.
       - Hệ thống thông báo "Cập nhật bộ ảnh thành công".

- **8a. Chuyển Đang bán khi chưa đủ điều kiện:** xem Exception E3.

## Exceptions

- **E10. Khóa chỉnh sửa thông tin sau xác nhận nhập kho:** Sau khi khóa sản phẩm cha, nếu tồn tại biến thể thuộc phiếu `CONFIRMED`, hệ thống chặn đổi tên, giới tính, gallery và thêm biến thể. Trong form thông tin, Nhân viên sửa được Mô tả và danh mục tương thích. Trạng thái bán, giá bán theo size và liên kết bộ sưu tập vẫn đổi được qua các thao tác riêng.
  - Server kiểm tra lại trong transaction. Request sửa đồng thời Mô tả và trường bị khóa phải rollback toàn bộ, kể cả khi gửi từ form cũ. Tồn kho về 0 không gỡ khóa.

- **E1. Thiếu trường bắt buộc, sai định dạng hoặc tên sản phẩm bị trùng:**
  - Thiếu tên sản phẩm hoặc tên chỉ chứa khoảng trắng: hệ thống từ chối lưu và báo "Tên sản phẩm là bắt buộc".
  - Tên sản phẩm vượt quá 255 ký tự: hệ thống từ chối lưu và báo "Tên sản phẩm không được vượt quá 255 ký tự".
  - Chưa chọn giới tính: hệ thống từ chối lưu và báo "Vui lòng chọn giới tính cho sản phẩm".
  - Chưa chọn danh mục: từ chối lưu và yêu cầu chọn danh mục hợp lệ.
  - Với APPAREL hoặc SHOES, chưa chọn size báo "Vui lòng chọn ít nhất một size". Gửi size ngoài loại của danh mục bị từ chối. Với FREE, server tự chọn Free size nếu biểu mẫu không gửi size.
  - Chưa nhập giá cho size đã chọn: báo "Giá bán là bắt buộc" tại ô tương ứng. Giá sai định dạng báo lỗi tại ô giá theo UC-16 E1. Hệ thống giữ dữ liệu đã nhập và không tạo sản phẩm hay biến thể.
  - Trùng tên sản phẩm đã có trong hệ thống (so sánh chuỗi sau khi trim, không phân biệt hoa/thường, bao gồm cả trường hợp 2 request cạnh tranh gửi cùng tên đồng thời thì đúng một request thành công và một request bị chặn bởi lỗi này): hệ thống từ chối lưu và báo "Tên sản phẩm đã tồn tại".

- **E7. Chặn xóa ảnh cuối cùng của sản phẩm đang Đang bán:**
  - Điều kiện: Sản phẩm đang ở trạng thái `ACTIVE` (Đang bán), nhân viên thực hiện xóa ảnh khiến số lượng ảnh trong gallery trở về 0.
  - Xử lý: Hệ thống từ chối xóa ảnh và thông báo: "Không thể xóa ảnh cuối cùng khi đang bán".

- **E8. Chặn thêm size chưa có giá vào sản phẩm đang bán:** Áp dụng khi tạo biến thể theo UC-15. Thao tác đổi trạng thái sản phẩm vẫn theo bước 8–9.

- **E9. Lỗi xóa key Redis sau khi Database Transaction đã commit:**
  - Điều kiện: Thao tác cập nhật sản phẩm (đổi thông tin, đổi trạng thái Đang bán/Ngừng bán, sửa gallery) đã commit Database Transaction thành công nhưng lệnh `DEL catalog:products` ở Redis bị lỗi kết nối hoặc timeout.
  - Xử lý:
    + Hệ thống ghi log cảnh báo mức warning kèm chi tiết lỗi Redis để đội ngũ kỹ thuật theo dõi.
    + Tuyệt đối KHÔNG rollback Database Transaction đã commit (Database là nguồn sự thật duy nhất).
    + Vẫn trả về thông báo thành công cho Nhân viên bình thường.
    + Giới hạn độ trễ: Chỉ các dữ liệu thực sự đọc từ cache công khai (Khám phá thêm UC-09 và danh sách UC-10/11) mới có thể phản ánh trễ tối đa trong thời gian TTL dự phòng còn lại (tối đa 1 giờ) hoặc cho đến lần `DEL` thành công tiếp theo. Các nghiệp vụ và truy vấn đọc trực tiếp Database (chi tiết UC-12, wishlist UC-38, giỏ hàng UC-18, đặt hàng UC-19 và UC-20 (giai đoạn 2), khối bán chạy UC-09) luôn thấy dữ liệu và trạng thái mới nhất ngay sau khi SQL commit.

- **E11. Lỗi tải ảnh hoặc lưu bộ ảnh:** Nếu một tệp sai định dạng, vượt 5 MB hoặc tải lên R2 thất bại thì báo lỗi và từ chối cả lần lưu. Nếu không lưu được DB, giữ bộ ảnh hiện có. Dọn object vừa tạo khi xác nhận URL hết tham chiếu. Nếu chưa xác định được kết quả commit, giữ object và ghi log để tránh làm hỏng đường dẫn đã lưu.

## Postconditions
- Sản phẩm được tạo, cập nhật hoặc đổi trạng thái đúng theo thao tác. Ngừng bán và Mở bán giữ nguyên các bản ghi sản phẩm và biến thể.
- Mã sản phẩm tự nhiên `SP-xxxx` được cấp duy nhất, không thể sửa đổi trong suốt vòng đời sản phẩm.
- Sản phẩm mới tạo có đúng 1 giới tính, một biến thể có giá bán cho mỗi size đã chọn thuộc đúng một danh mục và chưa thuộc bộ sưu tập nào.
- Sau khi DB commit thay đổi sản phẩm hoặc gallery, hệ thống gửi `DEL catalog:products`. Nếu thay đổi ảnh hưởng nhóm điều hướng (đổi trạng thái), hệ thống xóa thêm `catalog:taxa`.
- Nếu Redis bị lỗi khi gửi `DEL catalog:products` sau khi DB đã commit: hệ thống ghi log cảnh báo mức warning, không rollback DB; độ trễ tối đa TTL 1 giờ chỉ áp dụng cho dữ liệu đọc từ cache công khai, các truy vấn trực tiếp Database luôn thấy trạng thái mới nhất ngay sau khi commit.
- Nếu Database Transaction bị rollback: hệ thống tuyệt đối không gửi `DEL catalog:products`.
- Màn hình quản trị sản phẩm luôn truy vấn trực tiếp Database với `Cache-Control: no-store`.

## Acceptance Criteria

### AC-1: Thêm sản phẩm hợp lệ
Given: Nhân viên đã đăng nhập và danh sách cố định có giới tính "Nữ", size "S", "M"
When: Nhân viên nhập tên "  Bikini Liền Thân Classic  ", chọn giới tính "Nữ", danh mục APPAREL, size "S", "M", nhập giá bán lần lượt 300.000đ và 320.000đ rồi lưu
Then: hệ thống tự động cắt khoảng trắng thừa thành "Bikini Liền Thân Classic" và lưu vào DB với đúng định dạng chữ hoa/thường nhập trong cùng một transaction
And: sản phẩm được tạo thành công ở trạng thái Ngừng bán (`INACTIVE`)
And: hệ thống tự cấp mã sản phẩm duy nhất theo định dạng `SP-<4 số>` (ví dụ `SP-0001`)
And: sản phẩm xuất hiện trong danh sách quản trị sản phẩm
And: trong cùng transaction, hệ thống tạo 2 biến thể `<mã SP>-S`, `<mã SP>-M` với giá đã nhập tương ứng

### AC-2: Thiếu trường bắt buộc
Given: Nhân viên đang thêm sản phẩm
When: Nhân viên để trống tên sản phẩm hoặc không chọn giới tính, không chọn danh mục hoặc không chọn size khi danh mục yêu cầu và bấm lưu
Then: hệ thống từ chối lưu và chỉ rõ trường bắt buộc còn thiếu
And: không có sản phẩm hay biến thể nào được tạo

### AC-3: Trùng tên sản phẩm
Given: hệ thống đã tồn tại sản phẩm có tên "Bikini Liền Thân Classic"
When: Nhân viên tạo một sản phẩm mới với tên "   bikini liền thân classic   "
Then: hệ thống từ chối lưu và chỉ báo lỗi "Tên sản phẩm đã tồn tại" tại ô Tên sản phẩm

### AC-3b: Đảm bảo tính duy nhất nguyên tử khi cạnh tranh tạo tên sản phẩm trùng lặp
Given: hai nhân viên đồng thời gửi yêu cầu tạo sản phẩm với tên "Bikini Hè" và "  bikini hè  " (sau khi trim và chuyển chữ thường là trùng nhau)
When: hệ thống xử lý hai yêu cầu trong hai Database Transaction song song
Then: đúng một sản phẩm được tạo thành công
And: yêu cầu còn lại bị từ chối với thông báo lỗi E1 "Tên sản phẩm đã tồn tại"

### AC-4: Tên sản phẩm vượt quá 255 ký tự
Given: Nhân viên đang thêm hoặc sửa sản phẩm
When: Nhân viên nhập tên sản phẩm dài hơn 255 ký tự và bấm lưu
Then: hệ thống từ chối lưu và báo lỗi "Tên sản phẩm không được vượt quá 255 ký tự"

### AC-5: Sửa thông tin sản phẩm
Given: sản phẩm A có mã `SP-0001` đã tồn tại
When: Nhân viên đổi tên thành "Bikini Liền Thân Cao Cấp", sửa mô tả và bấm lưu
Then: thông tin mới được cập nhật thành công sau khi Database Transaction commit
And: mã sản phẩm `SP-0001` được giữ nguyên không đổi
And: key `catalog:products` được xóa khỏi Redis sau khi commit DB thành công

### AC-6: Chuyển Đang bán thành công
Given: Nhân viên có quyền đổi trạng thái sản phẩm đang Ngừng bán
When: Nhân viên chọn Đang bán và lưu
Then: hệ thống giữ khóa sản phẩm cha tới commit, cập nhật sản phẩm sang `ACTIVE` và làm mới `catalog:products`, `catalog:taxa` sau commit

### AC-6b: Đổi trạng thái sau khi xác nhận phiếu nhập
Given: sản phẩm có một biến thể thuộc phiếu `CONFIRMED`
When: Nhân viên chuyển sản phẩm sang Ngừng bán rồi mở bán lại
Then: cả hai yêu cầu đều thành công. Các biến thể, giá, tồn kho và lịch sử phiếu nhập giữ nguyên

### AC-7: Mở bán khi chưa có biến thể
Given: sản phẩm Ngừng bán chưa có biến thể
When: Nhân viên chọn Đang bán và lưu
Then: sản phẩm chuyển sang `ACTIVE`. Khách chưa có size để mua

### AC-8: Mở bán khi có size chưa có giá
Given: có size chưa có giá bán
When: Nhân viên chuyển sản phẩm sang Đang bán
Then: cập nhật trạng thái thành công và khách chỉ mua được size có giá hợp lệ, đủ tồn

### AC-9: Mở bán khi chưa có ảnh gallery
Given: sản phẩm chưa có ảnh gallery
When: Nhân viên chuyển sản phẩm sang Đang bán
Then: cập nhật trạng thái thành công. Storefront dùng ảnh mặc định nếu cần

### AC-10: Ngừng bán sản phẩm
Given: sản phẩm A đang ở trạng thái Đang bán (`ACTIVE`)
When: Nhân viên chuyển A sang Ngừng bán (`INACTIVE`)
Then: trong cùng một transaction: dòng sản phẩm A được khóa FOR UPDATE, cập nhật sang trạng thái `INACTIVE` và commit thành công
And: sau khi commit DB, hệ thống gửi `DEL catalog:products` thành công
And: ở request tiếp theo trên storefront, sản phẩm A không còn xuất hiện ở trang chủ, trang danh mục, kết quả tìm kiếm và không mở được trang chi tiết (khách hàng đã mở sẵn trang cần tải lại trang)
And: sản phẩm A bị loại khỏi khối Top 5 bán chạy trên trang chủ ở request tiếp theo mà không cần chờ tác vụ định kỳ 10 phút

### AC-16: Portal không xóa sản phẩm đã tạo
Given: Nhân viên mở trang quản lý một sản phẩm đã tạo
When: Nhân viên xem các thao tác hoặc gửi POST đến đường dẫn xóa cũ
Then: không có thao tác xóa. POST đến đường dẫn xóa cũ trả HTTP 404 và bản ghi sản phẩm, biến thể cùng các liên kết vẫn tồn tại

### AC-17: Quản lý gallery và ảnh đại diện
Given: sản phẩm A có 3 ảnh với thứ tự hiển thị 1, 2, 3
When: Nhân viên đổi ảnh vị trí số 2 lên vị trí số 1 và lưu
Then: ảnh mới ở vị trí số 1 trở thành ảnh đại diện của sản phẩm A
And: các ảnh còn lại được tự động chuẩn hóa thứ tự liên tục 2, 3
And: key `catalog:products` được xóa khỏi Redis sau khi commit DB

### AC-18: Chặn xóa ảnh cuối cùng khi sản phẩm đang Đang bán
Given: sản phẩm A đang ở trạng thái `ACTIVE` (Đang bán) và chỉ còn đúng 1 ảnh trong gallery
When: Nhân viên thực hiện xóa ảnh đó
Then: hệ thống từ chối xóa ảnh và hiển thị thông báo "Không thể xóa ảnh cuối cùng khi đang bán"
And: ảnh đó vẫn được giữ nguyên trong gallery của sản phẩm A

### AC-19: Tìm kiếm, lọc và phân trang danh sách sản phẩm quản trị
Given: hệ thống có 25 sản phẩm khớp đồng thời danh mục "Bikini", trạng thái "Đang bán" và tên chứa từ khóa "Classic", cùng một số sản phẩm khác không khớp (khác danh mục, trạng thái Ngừng bán hoặc không chứa từ khóa "Classic")
When: Nhân viên lọc theo danh mục "Bikini", trạng thái "Đang bán", tìm theo từ khóa "Classic"
Then: hệ thống hiển thị chính xác 25 sản phẩm thỏa mãn đồng thời cả 3 điều kiện tìm kiếm/lọc trên và loại trừ các sản phẩm không khớp
And: danh sách được sắp xếp sản phẩm mới tạo nhất lên đầu (`product_created_at` DESC)
And: phân trang danh sách hiển thị đúng 20 sản phẩm trên trang đầu tiên và 5 sản phẩm ở trang thứ hai

### AC-20: Phân quyền quản lý sản phẩm
Given: người dùng đăng nhập với vai trò Khách hàng, hoặc Admin, hoặc người dùng chưa đăng nhập
When: truy cập vào màn hình hoặc gửi yêu cầu API quản lý sản phẩm
Then: hệ thống từ chối truy cập và chuyển hướng hoặc báo lỗi quyền truy cập

### AC-21: Tạo sản phẩm với một danh mục và nhiều size
Given: danh mục APPAREL có size S và M
When: Nhân viên mở form, chọn giới tính Nữ, danh mục và hai size S, M, nhập giá bán cho từng size rồi lưu
Then: form có ô Danh mục và ô giá tương ứng với từng size, không có ô Bộ sưu tập
And: sản phẩm Ngừng bán có đúng danh mục đã chọn và hai biến thể SKU S, M với giá đã nhập tương ứng, tồn kho và giá vốn bằng 0 trong cùng transaction
And: sản phẩm chưa thuộc bộ sưu tập nào

### AC-22: Ngừng bán sản phẩm giữ lại các biến thể
Given: sản phẩm có một hoặc nhiều biến thể
When: Nhân viên chuyển sản phẩm sang Ngừng bán
Then: tất cả bản ghi biến thể, giá, tồn và liên kết được giữ nguyên. Khách không thể mua bất kỳ size nào

### AC-23: Đồng bộ chống cạnh tranh giữa chuyển Đang bán và sửa dữ liệu con
Given: sản phẩm A đang được xử lý chuyển sang Đang bán trong Transaction T1 (đang giữ khóa FOR UPDATE trên dòng A)
When: một thao tác sửa ảnh hoặc biến thể của A được gửi tới trong Transaction T2
Then: T2 phải chờ T1 hoàn tất rồi kiểm tra quy tắc chỉnh gallery hoặc thêm size theo dữ liệu đã commit. Việc đổi trạng thái không phụ thuộc vào các điều kiện của thao tác chỉnh sửa này.

### AC-24: Chặn thêm size mới chưa có giá bán khi sản phẩm cha đang Đang bán
Given: sản phẩm A đang ở trạng thái `ACTIVE` (Đang bán) với các biến thể size S và M đã có giá bán
When: Nhân viên thực hiện thêm biến thể mới có size XL chưa được thiết lập giá bán (tại UC-15)
Then: hệ thống từ chối thêm biến thể và hiển thị thông báo "Sản phẩm đang Đang bán, không thể thêm size mới chưa có giá bán. Vui lòng thiết lập giá cho size XL trước hoặc chuyển sản phẩm sang Ngừng bán"
And: sản phẩm A và danh sách biến thể giữ nguyên không đổi

### AC-25: Sửa sản phẩm giữ nguyên tên chính nó và cạnh tranh đổi tên sang cùng tên
Given: sản phẩm A có tên "Bikini Classic" và sản phẩm B có tên "Bikini Summer"
When: Nhân viên sửa sản phẩm A (đổi mô tả hoặc giới tính) nhưng giữ nguyên tên "Bikini Classic"
Then: hệ thống lưu cập nhật thành công, không báo lỗi trùng tên
And: Khi hai nhân viên đồng thời sửa sản phẩm A thành "Bikini Sport" và sản phẩm B thành "  bikini sport  " trong hai transaction song song
Then: đúng một sản phẩm được cập nhật tên thành công, sản phẩm còn lại bị từ chối với thông báo lỗi E1 "Tên sản phẩm đã tồn tại"

### AC-26: Xử lý lỗi xóa key Redis sau khi commit DB thành công
Given: sản phẩm A đang `ACTIVE`, chưa có phiếu CONFIRMED, có biến thể giá hợp lệ; fixture cache danh sách `catalog:products` và top 15 reporting đều chứa A; cache còn TTL không quá 1 giờ và Redis vẫn đọc được
When: Nhân viên Ngừng bán A, Database Transaction đã commit `product_status = INACTIVE` vào PostgreSQL, nhưng lệnh `DEL catalog:products` ở Redis bị timeout hoặc lỗi kết nối
Then: hệ thống ghi nhận log cảnh báo (warning log) kèm chi tiết lỗi Redis
And: toàn bộ thay đổi dữ liệu trong PostgreSQL được giữ nguyên, tuyệt đối KHÔNG rollback Database Transaction đã commit
And: hệ thống vẫn trả về thông báo thao tác thành công cho Nhân viên
And: các truy vấn đọc trực tiếp Database (chi tiết UC-12, wishlist UC-38, giỏ hàng UC-18, đặt hàng UC-19 và UC-20 (giai đoạn 2), lọc khối bán chạy UC-09) lập tức thấy trạng thái mới nhất từ Database
And: chỉ các dữ liệu đọc từ cache công khai (Khám phá thêm UC-09 và danh sách UC-10/11) chấp nhận có thể cũ (stale cache) tối đa trong thời gian TTL dự phòng còn lại (tối đa 1 giờ) hoặc cho đến lần `DEL` thành công tiếp theo
And: với thao tác Ngừng bán A, request trang chủ ngay sau commit có thể còn thấy A trong Khám phá thêm từ cache cũ, nhưng khối Bán chạy loại A qua kiểm tra trạng thái DB hiện hành, dù cache top 15 của reporting vẫn chứa A
And: khi cache cũ hết TTL hoặc key được xóa thành công, request mới cho Khám phá thêm không còn trả A; TTL không tự thay DOM đã mở trên trình duyệt

### AC-27: Sản phẩm đã nhập kho vẫn được sửa Mô tả
Given: sản phẩm A có biến thể thuộc phiếu nhập `CONFIRMED`, tên/giới tính/giá/trạng thái/gallery đã được lưu
When: Nhân viên chỉ sửa Mô tả của A và lưu
Then: server khóa sản phẩm, kiểm tra lại phiếu xác nhận qua Service inventory trong cùng transaction và chỉ lưu Mô tả cùng dấu thời gian kỹ thuật
And: mọi dữ liệu còn lại giữ nguyên; sau commit làm mới cache theo quy tắc thành công/lỗi Redis hiện có

### AC-28: Khóa các trường và thao tác thuộc E10 sau nhập kho, kể cả API và request hỗn hợp
Given: A có một phiếu nhập `CONFIRMED`; thực hiện mỗi tình huống độc lập với tồn kho còn hàng hoặc đã về 0
When: Nhân viên lần lượt gửi yêu cầu đổi tên hoặc giới tính, sửa gallery, thêm biến thể hoặc gửi form có cả Mô tả và tên mới
Then: các thay đổi cấu hình bị từ chối theo E10. Đổi trạng thái bán và giá bán được kiểm tra tại AC-6b và UC-16 AC-17.
And: toàn bộ DB giữ nguyên, kể cả Mô tả trong request hỗn hợp; không gửi `DEL catalog:products`
And: chặn cả request gửi trực tiếp và form đã mở trước khi phiếu chuyển sang CONFIRMED
And: E10 không chặn chuyển A sang danh mục tương thích hoặc gắn/gỡ bộ sưu tập tại UC-17

### AC-29: Khóa chỉnh sửa cấu hình chỉ áp dụng sau xác nhận nhập kho
Given: A chỉ có phiếu DRAFT và CANCELLED; B có hai biến thể, chỉ một biến thể từng thuộc phiếu CONFIRMED và tồn kho hiện tại của cả hai bằng 0
When: Nhân viên sửa tên A hợp lệ và sửa tên B
Then: A được sửa theo Flow 2a; B bị chặn theo E10, không phụ thuộc biến thể nào đã nhập hay còn hàng

### AC-30: Tuần tự hóa khóa sửa với xác nhận nhập kho
Given: A chưa có phiếu CONFIRMED, form sửa tên đã mở; transaction xác nhận nhập và transaction sửa tên dùng cùng khóa cha theo hợp đồng Service công khai
When: thực hiện độc lập hai thứ tự cấp khóa: xác nhận nhập giữ khóa trước, hoặc sửa tên giữ khóa trước
Then: nếu xác nhận nhập commit trước, request sửa tên chờ khóa rồi đọc lại CONFIRMED và bị từ chối theo E10, tên giữ nguyên
And: nếu sửa tên commit trước, thay đổi hợp lệ được giữ; xác nhận nhập sau đó thành công thì những yêu cầu chỉnh sửa cấu hình theo E10 tiếp theo bị chặn
And: không có thay đổi bị cấm nào commit dựa trên kết quả kiểm tra trước xác nhận nhập; nhánh từ chối không gửi `DEL catalog:products`

### AC-31: Đổi danh mục khi sửa sản phẩm
Given: sản phẩm có ít nhất một biến thể
When: Nhân viên đổi danh mục trong form sửa
Then: lưu danh mục mới khi toàn bộ size hiện hữu thuộc loại size của danh mục đó
And: nếu có size không tương thích, báo lỗi và giữ danh mục cùng dữ liệu đã lưu trước đó

### AC-32: Tạo sản phẩm và biến thể nguyên tử
Given: Nhân viên tạo sản phẩm với giới tính "Nữ", size "S" và "M"
When: việc tạo biến thể size M gặp lỗi
Then: toàn bộ Database Transaction bị rollback
And: không có sản phẩm hay biến thể nào được lưu
And: hệ thống báo lỗi và yêu cầu thử lại

### AC-33: Tải nhiều ảnh khi tạo sản phẩm
Given: Nhân viên tạo sản phẩm với tệp JPEG, PNG hoặc WebP hợp lệ
When: Nhân viên sắp xếp bộ ảnh trong danh sách xem trước rồi gửi biểu mẫu tạo sản phẩm
Then: URL ảnh có mẫu `/product-image/{product_id}/{uuid.uuid4().hex}.{định_dạng}` trên R2. Ảnh được lưu đúng thứ tự trong danh sách xem trước. Ảnh đầu là ảnh đại diện và có thể đọc từ storefront. Tạo sản phẩm với bộ ảnh trống cũng thành công.

### AC-34: Thêm ảnh vào bộ ảnh đã có
Given: sản phẩm có ảnh cũ kèm URL đã lưu
When: Nhân viên sửa thứ tự hoặc bỏ một ảnh, tải thêm ảnh và kéo một ảnh mới lên vị trí 1
Then: ảnh mới ở vị trí 1 là ảnh đại diện. Nếu yêu cầu không gửi vị trí ảnh mới thì các ảnh mới nối sau ảnh cũ còn giữ lại. Hệ thống đánh lại thứ tự từ 1 tới N và giữ nguyên URL ảnh cũ. Object ảnh bị bỏ chỉ được dọn nếu thuộc Gallery và đã hết tham chiếu.
And: nếu vị trí ảnh mới được gửi nhưng có số thứ tự không hợp lệ, bị trùng với ảnh khác hoặc sai số lượng tệp, hệ thống trả 400 và giữ nguyên bộ ảnh.

### AC-35: Từ chối cả lần lưu khi ảnh hoặc giao dịch bị lỗi
Given: biểu mẫu có một hoặc nhiều ảnh
When: một ảnh hỏng, vượt giới hạn dung lượng, lỗi tải lên R2 hoặc lỗi ghi DB
Then: giữ nguyên dữ liệu trước lần lưu. Các object mới không còn tham chiếu được dọn khi xác minh được kết quả lưu. Nếu phiếu nhập đã xác nhận trước khi nhân viên gửi form cũ, trả lỗi khóa chỉnh sửa và giữ bộ ảnh hiện hành.

### AC-36: Tải và kiểm tra size theo danh mục
Given: có danh mục APPAREL, SHOES và FREE
When: Nhân viên chọn hoặc đổi danh mục ở form tạo
Then: khối size tải lại theo loại đã chọn. APPAREL chỉ có XS–4XL, SHOES chỉ có 36–44
And: thiếu danh mục hoặc gửi size ngoài loại bị từ chối, không ghi sản phẩm hay biến thể

### AC-37: Tạo sản phẩm Free size
Given: danh mục thuộc loại FREE
When: Nhân viên mở khối size, nhập giá và lưu sản phẩm không gửi `size_key`
Then: biểu mẫu hiển thị Free size và ô giá bắt buộc, không có ô chọn size
And: DB lưu đúng một biến thể có tên size Free size, hậu tố SKU FREESIZE và giá đã nhập
And: nếu thiếu giá, hệ thống trả 400 và báo lỗi tại ô giá Free size

### AC-38: Tạo sản phẩm bắt buộc giá theo size
Given: danh mục APPAREL có size S, M và L
When: Nhân viên chọn S, M và nhập giá hợp lệ cho cả hai size
Then: sản phẩm và hai biến thể được lưu với đúng giá đã nhập. Giá gửi kèm size L không được chọn bị bỏ qua, kể cả khi giá đó không hợp lệ.
And: nếu thiếu giá M hoặc giá M không hợp lệ, hệ thống trả 400, không tạo sản phẩm hay biến thể, giữ dữ liệu đã nhập và báo lỗi tại ô giá M.

## Dependencies
- **Upstream UC:**
  - UC-02 Đăng nhập (xác thực quyền Nhân viên quản trị).
  - Dữ liệu seed danh sách Giới tính và Size cố định (không có UC quản lý).
- **Downstream UC:**
  - UC-09 Xem trang chủ (hiển thị sản phẩm mới, khối bán chạy).
  - UC-10 Xem sản phẩm theo danh mục (lọc và duyệt sản phẩm công khai).
  - UC-11 Tìm kiếm sản phẩm (tìm kiếm sản phẩm công khai).
  - UC-12 Xem chi tiết sản phẩm (hiển thị thông tin chi tiết, gallery, giá và chọn biến thể).
  - UC-15 Quản lý biến thể theo size (thêm size khi được phép và giữ các biến thể đã tạo).
  - UC-17 Quản lý danh mục và bộ sưu tập (chuyển danh mục, thêm/gỡ sản phẩm trong bộ sưu tập).
  - UC-16 Quản lý giá bán theo size (sửa giá hoặc đặt giá cho size thêm sau qua UC-15).
  - UC-28 Quản lý khuyến mãi theo sản phẩm (áp dụng mức giảm giá cho sản phẩm).
  - UC-33 Lập phiếu nhập (nhập hàng theo biến thể của sản phẩm).
  - UC-38 Quản lý danh sách yêu thích (khách hàng thả tim sản phẩm).
- **Internal Services:**
  - Module `inventory` kiểm tra phiếu xác nhận khi Catalog sửa cấu hình bị khóa. Catalog đọc tồn kho trực tiếp từ biến thể của chính module.

- **External Systems:** Cloudflare R2 lưu tệp ảnh, Redis làm mới dữ liệu danh sách sau commit.

## Notes
- **Khóa sau nhập kho (UC-14-Q11, cập nhật 09/12/2026):** Sau phiếu `CONFIRMED`, khóa tên, giới tính, gallery và việc thêm size. Nhân viên vẫn sửa được Mô tả, trạng thái bán, giá bán và liên kết danh mục, bộ sưu tập. Tồn kho về 0 không gỡ khóa.
- **Hợp đồng với inventory:** kiểm tra phiếu xác nhận qua Service công khai dùng cùng DB transaction sau khóa sản phẩm cha; UC-34 khóa dòng phiếu nhập, rồi gọi Service Catalog khóa tất cả sản phẩm theo `product_key ASC` trước khi khóa biến thể theo `variant_key ASC`. Giữ khóa đến commit/rollback và kiểm tra lại dữ liệu đã commit sau khi chờ. UC-34 đã đồng bộ đặc tả hợp đồng này theo yêu cầu xử lý rà soát tại Codex ngày 23/11/2026; chưa xác nhận triển khai/kiểm thử runtime.
- **Thứ tự khóa:** UC-14/15 không khóa Giới tính/Size vì hai danh sách cố định, không ai sửa hoặc xóa khi hệ thống chạy; khóa ngoại của CSDL bảo đảm tồn tại (dev chốt 06/12/2026). Các thao tác kiểm tra và ghi danh mục hoặc size dùng khóa giao dịch chung với UC-17 trước khi khóa sản phẩm. Thêm/gỡ bộ sưu tập dùng luồng riêng. Sản phẩm khóa theo `product_key ASC`, sau đó mới đến biến thể.
- Service inventory kiểm tra CONFIRMED từ Catalog chỉ đọc trạng thái đã commit, không khóa dòng phiếu nhập sau khi Catalog đã khóa sản phẩm. Khóa sản phẩm chung với UC-34 ngăn một lần xác nhận mới chen vào giữa kiểm tra và ghi; không đảo sang thứ tự sản phẩm → phiếu nhập.
- Giao thức khóa/kiểm tra này dùng isolation `READ COMMITTED`: truy vấn CONFIRMED phải chạy sau khi đã được cấp khóa sản phẩm, không tái sử dụng dữ liệu form, kết quả tải trước hoặc snapshot transaction cũ. Câu lệnh mới sau chờ khóa phải thấy lần xác nhận đã commit.
- **Quy tắc Cache (BR-GIAIDOAN1):** 
  - Thay đổi sản phẩm hoặc gallery: xóa `catalog:products` sau commit. Khi thay đổi ảnh hưởng nhóm điều hướng, xóa thêm `catalog:taxa`.
  - Nếu Database Transaction bị rollback: tuyệt đối không gửi `DEL catalog:products`.
  - Nếu Database Transaction commit thành công nhưng Redis bị lỗi/timeout: hệ thống ghi log warning, không rollback DB, vẫn thông báo thành công cho Nhân viên; độ trễ tối đa TTL 1 giờ chỉ áp dụng cho dữ liệu thực sự đọc từ cache công khai (Khám phá thêm và danh sách tìm kiếm). Các truy vấn trực tiếp Database không cache (chi tiết, wishlist, giỏ hàng, đặt hàng, lọc khối bán chạy) luôn nhận trạng thái mới nhất từ DB. Cache TTL không tự động làm mới giao diện trình duyệt của khách hàng nếu khách hàng không tải lại trang.
  - Màn hình quản trị sản phẩm tuyệt đối không cache, luôn đọc Database trực tiếp với `Cache-Control: no-store`.
- **Ranh giới Modular Monolith (AGENTS.md):** Module `catalog` không truy cập trực tiếp các bảng của `ordering`, `inventory`, `promotion` hay `shopping`. Việc kiểm tra ràng buộc giao dịch hoặc dọn dữ liệu liên quan được thực hiện qua Service công khai của các module đó.
- **Toàn vẹn Transaction & Đồng bộ chống cạnh tranh (AGENTS.md):** 
  - Đổi trạng thái bán và ghi dữ liệu Catalog cùng giữ khóa cha `FOR UPDATE` đến commit hoặc rollback để tuần tự hóa với checkout và xác nhận nhập kho.
  - Lưu ý quan trọng: Khóa dòng sản phẩm đơn lẻ này (`FOR UPDATE`) chỉ bảo vệ tính nhất quán dữ liệu của chính sản phẩm đó; nó không thể thay thế cho cơ chế bảo đảm tính duy nhất toàn cục của tên sản phẩm (uniqueness giữa các sản phẩm khác nhau). Cơ chế bảo đảm tính duy nhất nguyên tử tên sản phẩm cần giải pháp toàn cục riêng (unique constraint ở database hoặc cơ chế khóa toàn cục tương đương).

### Quyết định đã chốt
- Admin chỉ quản lý tài khoản và gán vai trò cho tài khoản; mọi thao tác vận hành cửa hàng do Nhân viên thực hiện (đã chốt 15/11/2026).
- Sản phẩm gồm: mã tự nhiên `product_id`, tên, mô tả, trạng thái, 1 giới tính, 1 danh mục, 0..N bộ sưu tập, bộ ảnh (gallery) gắn theo sản phẩm có thứ tự hiển thị (đã chốt 15/11/2026 theo ERD; danh mục bắt buộc ngày 10/12/2026).
- Dev duyệt 10/12/2026: một danh mục bắt buộc và loại size bất biến APPAREL, SHOES hoặc FREE. Tạo, sửa và chuyển sản phẩm kiểm tra size tương thích trong cùng giao dịch với cập nhật.
- Đánh giá sản phẩm (review) để giai đoạn 2, không làm trong MVP; `product_total_score_review` mặc định 0 (đã chốt 15/11/2026).
- Bảng size không phải trường của sản phẩm; cả cửa hàng dùng một bảng size chung, nội dung cố định (hard-code như trang thông tin) (đã chốt 15/11/2026).
- Sản phẩm có 2 trạng thái: Đang bán (`ACTIVE`) và Ngừng bán (`INACTIVE`). Sản phẩm mới tạo ở trạng thái Ngừng bán. Mã sản phẩm dạng `SP-<4 số tăng dần>` do hệ thống cấp, không cho sửa (đã chốt 22/11/2026, UC-14-Q1).
- Ngày 09/12/2026, chốt bỏ điều kiện ảnh, giá, biến thể, tồn kho và phiếu nhập khi đổi trạng thái sản phẩm. Kiểm tra giá và tồn áp dụng khi khách mua.
- Tên sản phẩm là duy nhất trong toàn hệ thống (so sánh không phân biệt hoa/thường dựa trên chuỗi đã trim). Tên lưu trong DB là tên đã được trim, giữ nguyên định dạng chữ hoa/thường người dùng nhập (đã chốt 22/11/2026, UC-14-Q3).
- Bộ ảnh (gallery) có thứ tự liên tục từ 1..N. Ảnh có thứ tự = 1 mặc định là ảnh đại diện trên storefront và quản trị. Đổi vị trí hoặc xóa ảnh sẽ tự động chuẩn hóa lại thứ tự trong Database Transaction (đã chốt 22/11/2026, UC-14-Q4).
- Danh sách quản trị phân trang cố định 20 sản phẩm/trang, sắp xếp mới nhất lên đầu (`product_created_at` DESC), hỗ trợ tìm theo tên hoặc mã SP, lọc kết hợp theo trạng thái, danh mục, giới tính (đã chốt 22/11/2026, UC-14-Q5, UC-14-Q5a).
- Nhân viên không xóa sản phẩm hoặc biến thể đã tạo. Ngừng bán dùng trạng thái sản phẩm `INACTIVE` và giữ dữ liệu đã lưu.
- Chặn xóa ảnh cuối cùng trong bộ ảnh (gallery) nếu sản phẩm đang ở trạng thái `ACTIVE` (Đang bán); không tự động chuyển trạng thái ngầm (đã chốt 22/11/2026, UC-14-Q7).
- Quy tắc chỉnh gallery và thêm size khi sản phẩm đang bán áp dụng cho từng thao tác đó. Đổi trạng thái không yêu cầu đáp ứng các quy tắc chỉnh sửa. UC-14, UC-15 và UC-16 dùng chung khóa dòng sản phẩm cha khi ghi.
- Bảo đảm tính duy nhất nguyên tử của tên sản phẩm lúc ghi trong cùng một Database Transaction (phân biệt tạo mới và sửa giữ nguyên tên chính nó; 2 request gửi đồng thời thì đúng một request thành công và một request báo lỗi E1) (đã chốt 23/11/2026, UC-14-Q9).
- Sau khi DB commit, gửi `DEL` key theo quy tắc cache. Redis lỗi thì ghi log cảnh báo và báo thành công. Dữ liệu cũ tồn tại tối đa đến hết TTL 1 giờ hoặc lần xóa thành công tiếp theo. Khi DB rollback, bỏ qua `DEL` (dev đổi 03/12/2026).

### Giả định [GD]
- [GD] Danh sách giới tính và size cố định theo dữ liệu seed, thêm giá trị mới chỉ qua seed.
- Biến thể tạo cùng sản phẩm có giá bán đã nhập (dev chốt 10/12/2026); tồn kho và giá vốn = 0 theo DEFAULT cột `catalog.variant` (phần tồn kho đã chốt 06/12/2026).
- [GD] SKU trùng hoặc vượt 60 ký tự khi tạo sản phẩm thì rollback cả sản phẩm, dùng thông báo của UC-15 E4.
- [GD] Thiếu size khi tạo mới dùng thông báo "Vui lòng chọn ít nhất một size" như UC-15 E1.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt chỉ Nhân viên quản lý sản phẩm
- v3 (2026-11-15): theo ERD — thông tin sản phẩm gồm 1 danh mục, 1 giới tính, nhiều bộ sưu tập, gallery có thứ tự; review để giai đoạn 2; thêm AC-10 → AC-12
- v4 (2026-11-15): chốt bảng size chung cố định, bỏ bảng size khỏi thông tin sản phẩm
- v5 (2026-11-22): chốt các nguyên tắc cơ bản (cấp mã SP-xxxx tự nhiên, điều kiện mở bán, tính duy nhất tên sản phẩm, thứ tự gallery và ảnh đại diện).
- v6 (2026-11-22): rà soát theo phản hồi của Coordinator: chuẩn hóa preconditions; bổ sung trim tên và validation độ dài 255 ký tự; đưa toàn bộ kiểm tra và thao tác xóa vào cùng 1 Database Transaction với nhánh rollback bảo toàn dữ liệu; tách riêng commit DB trước khi tăng Redis cache version; gắn nhãn [GD] cho các câu hỏi mở.
- v7 (2026-11-22): chốt toàn bộ các câu hỏi mở theo phê duyệt của developer (UC-14-Q5a: 20 sản phẩm/trang; UC-14-Q6: chặn xóa sản phẩm đã từng gắn khuyến mãi do ràng buộc DBML [delete: restrict]; UC-14-Q7: chặn xóa ảnh cuối cùng của sản phẩm đang ACTIVE).
- v8 (2026-11-23): rà soát logic vòng 2 (phát hiện #1 và #4): bổ sung nguyên tắc bất biến điều kiện mở bán trong suốt thời gian sản phẩm ACTIVE, cơ chế khóa dòng cha FOR UPDATE chống race condition cạnh tranh giữa mở bán và sửa con; chuẩn hóa kiểm tra duy nhất nguyên tử tên sản phẩm lúc ghi (phân biệt create/update), phân biệt rõ với khóa dòng đơn lẻ; bổ sung AC-3b cạnh tranh tên, AC-22 chặn xóa biến thể cuối cùng, AC-23 đồng bộ chống race condition; mở hai câu hỏi [GD] UC-14-Q8 và UC-14-Q9; chuyển Status sang draft.
- v9 (2026-11-23): developer phê duyệt chốt dứt điểm vòng 2 (UC-14-Q8: điều kiện mở bán là bất biến suốt khi ACTIVE, chặn mọi thao tác làm mất điều kiện và yêu cầu Ngừng bán trước, không tự đổi trạng thái ngầm, đồng bộ qua khóa dòng cha FOR UPDATE; UC-14-Q9: bảo đảm tính duy nhất nguyên tử tên sản phẩm lúc ghi); gỡ bỏ toàn bộ nhãn [GD]; chuyển Status sang ready.
- v10 (2026-11-23): rà soát theo ý kiến Coordinator: làm rõ quy trình nguyên tử trong CÙNG một transaction ở Main 5 và Alt 2a.3, quy trình xuyên suốt giữ khóa từ trước kiểm tra đến commit ở Main 9-10; làm rõ điều kiện là có ít nhất 1 biến thể tồn tại (không bắt buộc biến thể ACTIVE); bổ sung AC-24 (chặn thêm size mới chưa có giá khi parent ACTIVE) và AC-25 (sửa giữ nguyên tên chính nó và cạnh tranh đổi tên), nâng tổng số AC lên 26 AC (AC-1..AC-3, AC-3b, AC-4..AC-25) mà không renumber.
- v11 (2026-11-23): rà soát logic vòng 3 (phát hiện #2): developer phê duyệt chốt dứt điểm UC-14-Q10; bổ sung nhánh xử lý lỗi Redis timeout/mất kết nối sau khi Database Transaction đã commit (ghi log warning, giữ nguyên DB, báo thành công cho nhân viên); làm rõ độ trễ TTL 5 phút chỉ áp dụng dữ liệu cache công khai, các luồng không cache (tìm kiếm, wishlist, mua hàng, khối bán chạy) luôn đọc trạng thái DB mới nhất; làm rõ không tăng version khi DB rollback; thêm Exception E9, AC-26; gỡ bỏ toàn bộ nhãn [GD]; chuyển Status sang ready.
- v12 (2026-11-23): sửa review PR #7 mục 2/4: phân biệt điều kiện mở bán với hiển thị danh sách qua AC-6/AC-6b; bổ sung Hàng mới và Bộ sưu tập vào phạm vi cache và AC-26. Mở UC-14-Q11, giữ draft chờ chốt phạm vi khóa sản phẩm đã nhập kho (mục 3).
- v13 (2026-11-23): developer chốt UC-14-Q11: sau phiếu CONFIRMED chỉ sửa Mô tả; khóa trường khác, gallery, trạng thái, giá và biến thể; thêm E10, AC-27..30 và hợp đồng tuần tự hóa với xác nhận nhập; đồng bộ fixture/điều kiện cũ, khôi phục ready.
- v14 (2026-11-23): xử lý rà soát logic theo yêu cầu developer: taxonomy KEY SHARE trước khóa sản phẩm khi tạo/đặt tham chiếu, thêm AC-31; đồng bộ khóa phiếu/sản phẩm/biến thể với UC-34 và kiểm tra CONFIRMED sau chờ ở READ COMMITTED, không khóa phiếu ngược từ Catalog.
- v15 (2026-11-30): bỏ thuộc tính màu, biến thể theo size.
- v16 (2026-12-03): xóa catalog:products sau commit, xóa thêm catalog:taxa khi đổi nhóm điều hướng. Cập nhật AC và lỗi Redis theo TTL 1 giờ.
- v17 (2026-12-06): giới tính, size cố định theo seed; tạo sản phẩm chọn 1 giới tính và nhiều size, sinh biến thể cùng transaction; bỏ ô Danh mục/Bộ sưu tập khỏi form (gắn tại UC-17); danh mục không bắt buộc (0..N qua `catalog.product.product_category_key`); E10 không chặn liên kết danh mục/bộ sưu tập. Sửa AC-1, AC-2, AC-5, AC-7, AC-16, AC-21, AC-25, AC-27, AC-28; bỏ AC-31; thêm AC-32.
- v18 (2026-12-06): bỏ khóa `FOR KEY SHARE` trên Giới tính/Size khi tạo, sửa sản phẩm (danh sách cố định, dev chốt GD-16); cập nhật Main 5, Alt 2a và ghi chú thứ tự khóa.
- v19 (2026-12-06): bỏ `inventory.stock`; tồn kho đọc trên `catalog.variant.variant_quantity`, biến thể mới có tồn/giá vốn 0 theo DEFAULT cột, không gọi inventory khởi tạo/dọn tồn kho. Sửa Main 5, Alt xóa sản phẩm, E5, E6 (dữ liệu liên kết), AC-15 (điểm lỗi chuyển sang Service shopping), AC-16 (dữ liệu con), AC-32, Internal Services, Giả định.
- v20 (2026-12-09): chỉ sản phẩm có trạng thái bán. Cho đổi trạng thái bất cứ lúc nào, kể cả sau xác nhận nhập kho. Bỏ xóa sản phẩm và biến thể trong portal.
- v21 (2026-12-09): cập nhật E10 và AC-28 để Nhân viên có thể đặt/sửa giá bán theo UC-16 sau xác nhận nhập kho.

- v22 (2026-12-09): ảnh sản phẩm tải lên Cloudflare R2 với tên UUID hex theo mã sản phẩm. Bổ sung AC-33 đến AC-35.
- v23 (2026-12-10): Bắt buộc danh mục, tải size theo loại, tạo biến thể Free size tự động và kiểm tra khi đổi danh mục. Thay thế quyết định 06/12/2026 về sản phẩm thuộc 0..N danh mục.
- v24 (2026-12-10): Bắt buộc giá ban đầu theo size và cho sắp xếp bộ ảnh trước khi lưu. Cập nhật AC-1, AC-3, AC-21, AC-33, AC-34, AC-37 và thêm AC-38.
