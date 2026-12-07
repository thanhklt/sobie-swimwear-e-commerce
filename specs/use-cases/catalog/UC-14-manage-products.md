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
- Hệ thống đã có danh sách Giới tính và danh sách Size cố định theo dữ liệu seed để chọn (không có màn hình quản lý giới tính, size). Sản phẩm không bắt buộc thuộc danh mục hay bộ sưu tập nào.
- Với sản phẩm có bất kỳ biến thể nào thuộc phiếu nhập `CONFIRMED`, Nhân viên chỉ được sửa Mô tả. Các thao tác ghi thành công khác và các AC tương ứng bên dưới chỉ áp dụng khi chưa có phiếu `CONFIRMED`; phiếu `DRAFT`/`CANCELLED` không kích hoạt khóa sửa này. Điều kiện xóa vẫn kiểm tra mọi phiếu nhập như Flow 2c. Gắn/gỡ sản phẩm vào danh mục, bộ sưu tập tại UC-17 không bị khóa bởi phiếu nhập.

## Main Flow
1. Hệ thống hiển thị danh sách sản phẩm có phân trang cố định 20 sản phẩm/trang, sắp xếp theo sản phẩm mới tạo nhất lên đầu (`product_created_at` giảm dần). Màn hình hỗ trợ:
   - Tìm kiếm theo Tên sản phẩm hoặc Mã sản phẩm (`SP-xxxx`).
   - Lọc theo Trạng thái (Tất cả / Đang bán / Ngừng bán), Danh mục (sản phẩm thuộc danh mục đã chọn, qua `catalog.product_category`), Giới tính.
   - Mỗi dòng hiển thị: Mã sản phẩm, Ảnh đại diện (ảnh vị trí số 1), Tên sản phẩm, Danh mục (mọi danh mục của sản phẩm, ngăn cách bằng dấu phẩy, "—" nếu chưa thuộc danh mục nào [GD]), Giới tính, Trạng thái (Đang bán / Ngừng bán), Ngày tạo.
2. Nhân viên chọn "Thêm sản phẩm".
3. Nhân viên nhập thông tin sản phẩm:
   - Tên sản phẩm (bắt buộc, tối đa 255 ký tự, không trùng với tên sản phẩm đã có).
   - Mô tả (tùy chọn).
   - Giới tính (bắt buộc, chọn đúng 1 giới tính từ danh sách giới tính cố định).
   - Size (bắt buộc, chọn một hoặc nhiều size từ danh sách size cố định). Mỗi size được chọn sinh một biến thể ở bước 5.
   - Form không có ô Danh mục và Bộ sưu tập. Việc gắn/gỡ sản phẩm vào danh mục, bộ sưu tập chỉ thực hiện tại tab Danh mục / Bộ sưu tập (UC-17) [GD].
   - Bộ ảnh (gallery): có thể tải lên một hoặc nhiều ảnh hoặc để trống thêm sau.
   - Không nhập bảng size: cửa hàng dùng một bảng size chung cố định (BR-002).
4. Nhân viên bấm "Lưu sản phẩm".
5. Trong CÙNG MỘT Database Transaction duy nhất (bảo đảm tính nguyên tử từ bước kiểm tra đến ghi):
   - Không khóa dòng Giới tính và Size: hai danh sách cố định theo seed, không có màn hình sửa hoặc xóa trên portal. Khóa ngoại của CSDL bảo đảm giá trị được chọn còn tồn tại; nếu không tồn tại (form cũ) thì rollback và yêu cầu tải lại form (dev chốt 06/12/2026).
   - Hệ thống chuẩn hóa cắt bỏ khoảng trắng thừa ở đầu và cuối tên sản phẩm (`trim()`).
   - Kiểm tra các trường bắt buộc (Tên sản phẩm, Giới tính, ít nhất một Size) -> nếu thiếu hoặc để trống sau khi trim thì rollback và chuyển sang Exception E1.
   - Kiểm tra độ dài tên sản phẩm không vượt quá 255 ký tự -> nếu vượt quá rollback và chuyển sang Exception E1.
   - Kiểm tra tính duy nhất của tên sản phẩm nguyên tử (yêu cầu cơ chế bảo đảm duy nhất toàn cục như unique index ở database hoặc advisory lock, phân biệt với khóa dòng sản phẩm đơn lẻ): so sánh chuỗi sau khi trim, không phân biệt hoa/thường, không cho phép trùng với bất kỳ sản phẩm nào khác trong hệ thống (kể cả khi có 2 request gửi đồng thời) -> nếu trùng rollback và chuyển sang Exception E1.
   - Tự động cấp mã sản phẩm duy nhất `product_id` theo định dạng `SP-<4 số tăng dần>` (ví dụ SP-0001, không cho sửa).
   - Tạo bản ghi sản phẩm trong bảng `catalog.product` với tên sản phẩm đã trim (giữ nguyên định dạng chữ hoa/thường nhân viên nhập), trạng thái mặc định `INACTIVE` (Ngừng bán), `product_total_score_review = 0`.
   - Với mỗi size đã chọn, tạo một bản ghi `catalog.variant`: SKU `variant_id` sinh theo quy tắc `<mã SP>-<SIZE>` của UC-15, `variant_sell_price = NULL`, `variant_status = ACTIVE` (mặc định của UC-15). Biến thể mới có tồn kho `variant_quantity = 0` và giá vốn `variant_cost_price = 0` theo DEFAULT cột, không tạo dòng tồn kho riêng (developer chốt 06/12/2026). SKU trùng hoặc vượt 60 ký tự thì rollback toàn bộ, không tạo sản phẩm, báo lỗi như UC-15 E4 [GD].
   - Lỗi kỹ thuật khi tạo biến thể: rollback toàn bộ, không lưu sản phẩm hay biến thể nào (AC-32).
   - Không ghi `catalog.product_category` hay `catalog.product_collection` ở bước này; sản phẩm mới thuộc 0 danh mục và 0 bộ sưu tập.
   - Lưu các ảnh vào bảng `catalog.gallery` với `gallery_order_no` đánh số liên tục bắt đầu từ 1 (nếu có).
6. Hệ thống commit Database Transaction thành công, hiển thị thông báo "Thêm sản phẩm thành công" và chuyển đến màn hình chi tiết sản phẩm vừa tạo.
7. Nhân viên tiếp tục cấu hình sản phẩm:
   - Bổ sung ảnh gallery nếu chưa có (Alternative Flow 2d).
   - Thêm/xóa/đổi trạng thái biến thể qua UC-15 nếu cần (các biến thể ban đầu đã được tạo ở bước 5).
   - Gắn sản phẩm vào danh mục, bộ sưu tập tại UC-17 (không bắt buộc).
   - Thiết lập giá bán theo size qua UC-16.
8. Sau khi sản phẩm đã thỏa mãn đủ điều kiện mở bán, Nhân viên bấm "Chuyển sang Đang bán".
9. Trong MỘT Database Transaction XUYÊN SUỐT từ trước kiểm tra đến commit:
   - Khóa dòng sản phẩm cha (`SELECT * FROM catalog.product WHERE product_key = ... FOR UPDATE`) để giữ độc quyền kiểm tra và ghi, chống race condition.
   - Gọi Service công khai `inventory` trong cùng transaction kiểm tra phiếu nhập `CONFIRMED` của mọi biến thể: nếu đã có thì từ chối đổi trạng thái theo E10, không ghi DB hoặc gửi `DEL`.
   - Kiểm tra điều kiện mở bán (xem Exception E3):
     + Sản phẩm phải có ít nhất một biến thể tồn tại trong sản phẩm (UC-15).
     + Mọi size của sản phẩm đều đã được đặt giá bán > 0 (UC-16).
     + Sản phẩm phải có ít nhất một ảnh trong bộ ảnh gallery.
     + Lưu ý: Tồn kho bằng 0 vẫn cho phép mở bán (storefront sẽ hiển thị nhãn "Hết hàng").
   - Nếu không thỏa mãn điều kiện: rollback transaction, giữ nguyên sản phẩm ở trạng thái Ngừng bán và báo lý do theo Exception E3.
   - Nếu thỏa mãn: cập nhật trạng thái sản phẩm sang `ACTIVE` (Đang bán) trong bảng `catalog.product`, cập nhật `product_updated_at = now()`.
   - Commit Database Transaction.
10. Sau khi Database Transaction commit thành công:
    - **Nhánh thông thường:** Hệ thống gửi `DEL catalog:products catalog:taxa` tới Redis để làm mới cache công khai. Ở request tiếp theo, sản phẩm chỉ đủ điều kiện xuất hiện trong danh sách storefront nếu có ít nhất một biến thể `ACTIVE` giá > 0; nếu mọi biến thể đều `INACTIVE`, sản phẩm vẫn mở bán thành công nhưng bị ẩn khỏi danh sách và URL chi tiết xử lý theo UC-12 Alternative Flow 2c. Khách hàng đã mở sẵn trang cần tải lại để thấy dữ liệu mới.
    - **Nhánh lỗi Redis sau commit:** Xử lý theo E9. Tìm kiếm và Khám phá thêm có thể dùng danh sách cũ đến hết TTL 1 giờ hoặc lần `DEL` thành công tiếp theo. Chi tiết, yêu thích, giỏ hàng, checkout và bước lọc khối Bán chạy đọc trạng thái hiện hành trực tiếp từ DB.
    - Lưu ý: Nếu Database Transaction bị rollback (ở bước 9), hệ thống tuyệt đối không gửi `DEL catalog:products`.
11. **Quy tắc bất biến khi sản phẩm ở trạng thái Đang bán (`ACTIVE`):**
    - Các điều kiện mở bán (ít nhất 1 ảnh trong gallery, ít nhất 1 biến thể tồn tại, mọi size có giá bán > 0) là bất biến trong suốt thời gian sản phẩm ở trạng thái `ACTIVE`.
    - Hệ thống chặn mọi thao tác làm mất điều kiện này (xóa ảnh cuối cùng, xóa biến thể cuối cùng, hoặc thêm size mới chưa có giá) và yêu cầu chuyển sản phẩm sang Ngừng bán (`INACTIVE`) trước; hệ thống tuyệt đối không tự động chuyển trạng thái ngầm.
    - Làm rõ: Điều kiện là có ít nhất 1 biến thể tồn tại trong sản phẩm (không bắt buộc biến thể đó phải ở trạng thái ACTIVE hay INACTIVE).
    - Mọi thao tác ghi liên quan (chuyển ACTIVE ở bước 9, sửa gallery ở UC-14, thêm/xóa biến thể ở UC-15, sửa giá size ở UC-16) đều phải giữ khóa dòng sản phẩm cha `catalog.product FOR UPDATE` trong Database Transaction của thao tác đó để chống race condition.

## Alternative Flows

- **1a. Tìm kiếm, lọc và phân trang danh sách:**
  - Điều kiện vào: Nhân viên nhập từ khóa tìm kiếm (theo tên hoặc mã `SP-xxxx`), chọn bộ lọc (trạng thái, danh mục, giới tính) hoặc chuyển trang tại danh sách sản phẩm.
  - Xử lý: Hệ thống truy vấn trực tiếp Database (không cache theo quy định portal quản trị), trả về danh sách sản phẩm thỏa mãn điều kiện tìm kiếm/lọc và phân trang tương ứng (20 sản phẩm/trang). Lọc theo danh mục giữ sản phẩm có liên kết `catalog.product_category` tới danh mục đó; sản phẩm thuộc nhiều danh mục chỉ xuất hiện một lần.

- **2a. Sửa sản phẩm:**
  - Điều kiện vào: Nhân viên chọn sửa một sản phẩm từ danh sách hoặc màn hình chi tiết.
  - Xử lý:
    1. Hệ thống hiển thị form chỉnh sửa gồm: Tên sản phẩm, Mô tả, Giới tính. Form không có ô Danh mục, Bộ sưu tập (gắn tại UC-17) và không sửa size (biến thể quản lý tại UC-15). Mã sản phẩm `product_id` hiển thị ở chế độ chỉ đọc, không cho sửa. Nếu đã có phiếu `CONFIRMED`, chỉ Mô tả cho nhập; các trường và nút ghi khác bị khóa.
    2. Nhân viên sửa thông tin và bấm "Lưu thay đổi".
    3. Trong CÙNG MỘT Database Transaction duy nhất (bảo đảm tính nguyên tử từ kiểm tra đến ghi):
       - Đổi Giới tính không khóa dòng giới tính (danh sách cố định, dev chốt 06/12/2026); khóa ngoại của CSDL bảo đảm giá trị còn tồn tại. Giá trị không hợp lệ thì rollback, yêu cầu tải lại form.
       - Khóa dòng sản phẩm cha `FOR UPDATE`, kiểm tra lại phiếu `CONFIRMED` qua Service công khai `inventory`. Nếu đã nhập kho, so sánh các giá trị yêu cầu với DB: có thay đổi ngoài Mô tả thì từ chối toàn bộ request theo E10, kể cả gửi trực tiếp API hoặc form đã mở trước lúc xác nhận nhập kho. Nếu chỉ sửa Mô tả, chỉ cập nhật `product_description` và dấu thời gian kỹ thuật `product_updated_at`, không ghi lại tên hoặc giới tính; bỏ qua các bước cập nhật trường khác dưới đây.
       - Hệ thống chuẩn hóa cắt khoảng trắng thừa đầu/cuối của tên sản phẩm (`trim()`), kiểm tra độ dài tối đa 255 ký tự, kiểm tra đủ trường bắt buộc.
       - Kiểm tra tính duy nhất tên sản phẩm nguyên tử: cho phép giữ nguyên tên hiện tại của chính sản phẩm đang sửa, nhưng chặn nếu trùng với bất kỳ sản phẩm nào khác trong hệ thống (so sánh chuỗi sau khi trim, không phân biệt hoa/thường). Nếu không hợp lệ -> rollback và chuyển sang Exception E1.
       - Cập nhật thông tin trong bảng `catalog.product` với tên đã trim (giữ nguyên định dạng hoa/thường nhập) và ghi nhận `product_updated_at = now()`.
    4. Sau khi Database Transaction commit thành công:
       - Hệ thống gửi `DEL catalog:products` tới Redis để làm mới cache storefront ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB, cache storefront làm mới sau tối đa TTL 1 giờ hoặc lần `DEL` thành công tiếp theo (Exception E9).
       - Hệ thống hiển thị thông báo "Cập nhật sản phẩm thành công".

- **2b. Ngừng bán sản phẩm:**
  - Điều kiện vào: Sản phẩm đang ở trạng thái `ACTIVE` (Đang bán). Nhân viên bấm "Ngừng bán" và xác nhận.
  - Xử lý:
    1. Trong Database Transaction: khóa dòng sản phẩm (`SELECT ... FOR UPDATE`), kiểm tra phiếu `CONFIRMED` qua Service công khai `inventory`; nếu có thì từ chối theo E10. Nếu chưa có, cập nhật trạng thái sản phẩm sang `INACTIVE` (Ngừng bán) trong bảng `catalog.product`, cập nhật `product_updated_at = now()`.
    2. Sau khi Database Transaction commit thành công:
       - Hệ thống gửi `DEL catalog:products catalog:taxa` tới Redis để làm mới cache công khai ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB, vẫn thông báo thành công cho Nhân viên (Exception E9); độ trễ tối đa TTL 1 giờ chỉ áp dụng cho các dữ liệu đọc từ cache công khai.
    3. Tác động trạng thái Ngừng bán trên hệ thống và storefront:
       - **Đối với dữ liệu đọc trực tiếp từ Database (không qua cache Redis công khai):** Request mới ngay lập tức nhận diện trạng thái `INACTIVE` từ Database kể cả khi Redis báo lỗi xóa key:
         + Trang chi tiết (UC-12) báo không tìm thấy sản phẩm.
         + Danh sách yêu thích của khách hàng đã đăng nhập (UC-38, không cache) lập tức hiển thị nhãn "Ngừng bán" và vô hiệu hóa nút xem chi tiết.
         + Khối Top 5 bán chạy trên trang chủ khi render (UC-09, BR-002) luôn lọc theo trạng thái sản phẩm hiện hành từ Database nên sản phẩm tự động biến mất ngay mà không cần chờ tác vụ định kỳ 10 phút của reporting.
         + Mọi thao tác mua hàng (thêm vào giỏ UC-18, đặt hàng COD UC-19, đặt hàng QR UC-20) luôn đọc trạng thái trực tiếp từ Database và lập tức từ chối khi sản phẩm cha ở trạng thái `INACTIVE`.
       - **Đối với danh sách đọc từ cache công khai (UC-09 Khám phá thêm, UC-10/11 tìm kiếm):**
         + Khi Redis thực hiện `DEL` thành công: lượt tải danh sách tiếp theo đọc DB và loại sản phẩm khỏi kết quả.
         + Khi Redis lỗi sau commit: chỉ các dữ liệu cache công khai này mới có thể trễ tối đa theo TTL dự phòng còn lại (tối đa 1 giờ) hoặc cho đến lần `DEL` thành công tiếp theo.
       - **Lưu ý về client đang mở sẵn:** Khách hàng đang mở sẵn màn hình trên trình duyệt cần tải lại trang (reload) để thấy trạng thái mới; cơ chế hết hạn cache TTL không tự động làm thay đổi giao diện trình duyệt đã nạp sẵn DOM.
    4. Hệ thống hiển thị thông báo "Đã chuyển sản phẩm sang trạng thái Ngừng bán".

- **2c. Xóa sản phẩm:**
  - Điều kiện vào: Nhân viên bấm "Xóa sản phẩm" tại màn hình quản lý. Hệ thống hiển thị hộp thoại cảnh báo và xác nhận xóa.
  - Xử lý:
    1. Nhân viên bấm xác nhận xóa.
    2. Hệ thống mở một Database Transaction duy nhất để kiểm tra và thực hiện xóa toàn vẹn (chống race condition):
       - Khóa bản ghi sản phẩm cần xóa (`SELECT ... FOR UPDATE`).
       - Kiểm tra phát sinh đơn hàng: gọi Service công khai của module `ordering` kiểm tra sản phẩm có bất kỳ biến thể nào đã xuất hiện trong `ordering.order_detail` hay chưa -> Nếu có: rollback transaction và chuyển sang Exception E2.
       - Kiểm tra phát sinh phiếu nhập: gọi Service công khai của module `inventory` kiểm tra sản phẩm có bất kỳ biến thể nào đã xuất hiện trong `inventory.goods_receipt_detail` (kể cả phiếu nhập nháp UC-33) hay chưa -> Nếu có: rollback transaction và chuyển sang Exception E2.
       - Kiểm tra ràng buộc khuyến mãi: gọi Service công khai của module `promotion` kiểm tra sản phẩm đã từng gắn vào chương trình khuyến mãi theo sản phẩm (`promotion.product_promotion`) hay chưa (do ràng buộc DBML `[delete: restrict]`, kể cả khuyến mãi đã kết thúc) -> Nếu có: rollback transaction và chuyển sang Exception E4.
       - Kiểm tra tồn kho: đọc tồn kho mọi biến thể của sản phẩm (`catalog.variant.variant_quantity`) trong module catalog -> Nếu có bất kỳ biến thể nào có số lượng tồn kho > 0: rollback transaction và chuyển sang Exception E5.
       - Nếu thỏa mãn toàn bộ điều kiện trên, hệ thống thực hiện xóa dữ liệu liên kết:
         + Gọi Service công khai của module `shopping` để xóa các bản ghi `wishlist_item` liên kết với sản phẩm.
         + Xóa các bản ghi biến thể `catalog.variant` của sản phẩm (các dòng `cart_item` nếu có sẽ tự động bị xóa theo FK cascade).
         + Xóa các liên kết danh mục trong `catalog.product_category` và liên kết bộ sưu tập trong `catalog.product_collection`.
         + Xóa các bản ghi ảnh trong `catalog.gallery`.
         + Xóa bản ghi sản phẩm trong bảng `catalog.product`.
       - Nếu xảy ra bất kỳ lỗi hệ thống nào trong quá trình gọi Service hoặc xóa dữ liệu: toàn bộ Database Transaction bị rollback, dữ liệu sản phẩm và các module liên quan được bảo toàn nguyên vẹn (chuyển sang Exception E6).
    3. Sau khi Database Transaction commit thành công:
       - Gửi `DEL catalog:products` ở Redis để làm mới cache ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB (Exception E9), cache storefront làm mới sau tối đa TTL 1 giờ.
       - Hệ thống cập nhật lại danh sách và thông báo "Xóa sản phẩm thành công".

- **2d. Quản lý bộ ảnh (gallery):**
  - Điều kiện vào: Nhân viên mở mục Quản lý ảnh của sản phẩm.
  - Xử lý:
    1. Nhân viên có thể thực hiện:
       - Thêm ảnh mới: tải lên một hoặc nhiều ảnh hợp lệ.
       - Đổi thứ tự hiển thị: kéo thả hoặc thay đổi vị trí các ảnh.
       - Xóa ảnh: chọn xóa một hoặc nhiều ảnh khỏi gallery.
    2. Trong Database Transaction: khóa dòng sản phẩm cha (`SELECT ... FOR UPDATE` trên bảng `catalog.product`), kiểm tra phiếu `CONFIRMED` qua Service công khai `inventory`; nếu có thì chặn toàn bộ thao tác thêm/xóa/đổi thứ tự ảnh theo E10.
    3. Kiểm tra điều kiện ràng buộc: Nếu sản phẩm đang ở trạng thái `ACTIVE` (Đang bán) mà thao tác xóa ảnh làm bộ ảnh rỗng (0 ảnh) -> hệ thống từ chối xóa và chuyển sang Exception E7.
    4. Hệ thống tự động chuẩn hóa và đánh lại số thứ tự `gallery_order_no` thành dãy số nguyên liên tục 1, 2, 3... đến N.
       - Ảnh có `gallery_order_no = 1` mặc định là ảnh đại diện (thumbnail) của sản phẩm trên storefront và quản trị.
       - Cập nhật các bản ghi trong bảng `catalog.gallery`.
    5. Sau khi Database Transaction commit thành công:
       - Gửi `DEL catalog:products` ở Redis để làm mới cache ở request tiếp theo.
       - Nếu Redis gặp sự cố hoặc timeout: ghi log cảnh báo, không rollback DB (Exception E9), cache storefront làm mới sau tối đa TTL 1 giờ.
       - Hệ thống thông báo "Cập nhật bộ ảnh thành công".

- **8a. Chuyển Đang bán khi chưa đủ điều kiện:** xem Exception E3.

## Exceptions

- **E10. Sản phẩm đã nhập kho chỉ được sửa Mô tả:**
  - Điều kiện: Service `inventory` xác nhận có ít nhất một dòng phiếu nhập `CONFIRMED` liên quan bất kỳ biến thể nào của sản phẩm, không phụ thuộc tồn kho hiện tại hay trạng thái sản phẩm/biến thể.
  - Chặn đổi tên, giới tính, gallery, trạng thái sản phẩm, giá, thêm/xóa/đổi trạng thái biến thể (UC-15/16). Xóa sản phẩm vẫn bị chặn theo E2. Gắn/gỡ sản phẩm vào danh mục, bộ sưu tập tại UC-17 không thuộc phạm vi khóa này (developer chốt 06/12/2026).
  - Server kiểm tra lại trong transaction; yêu cầu chứa cả Mô tả và thay đổi bị cấm bị từ chối toàn bộ, không lưu riêng Mô tả, không gửi `DEL catalog:products`; báo "Sản phẩm đã nhập kho, chỉ được phép sửa mô tả". Tồn kho về 0 không mở khóa.

- **E1. Thiếu trường bắt buộc, sai định dạng hoặc tên sản phẩm bị trùng:**
  - Thiếu tên sản phẩm hoặc tên chỉ chứa khoảng trắng: hệ thống từ chối lưu và báo "Tên sản phẩm là bắt buộc".
  - Tên sản phẩm vượt quá 255 ký tự: hệ thống từ chối lưu và báo "Tên sản phẩm không được vượt quá 255 ký tự".
  - Chưa chọn giới tính: hệ thống từ chối lưu và báo "Vui lòng chọn giới tính cho sản phẩm".
  - Khi tạo mới mà chưa chọn size nào: hệ thống từ chối lưu và báo "Vui lòng chọn ít nhất một size" [GD].
  - Trùng tên sản phẩm đã có trong hệ thống (so sánh chuỗi sau khi trim, không phân biệt hoa/thường, bao gồm cả trường hợp 2 request cạnh tranh gửi cùng tên đồng thời thì đúng một request thành công và một request bị chặn bởi lỗi này): hệ thống từ chối lưu và báo "Tên sản phẩm đã tồn tại".

- **E2. Chặn xóa sản phẩm đã phát sinh giao dịch:**
  - Điều kiện: Sản phẩm đã có ít nhất một biến thể xuất hiện trong đơn hàng (`ordering.order_detail`) hoặc trong phiếu nhập (`inventory.goods_receipt_detail`, kể cả phiếu nhập nháp).
  - Xử lý: Hệ thống từ chối xóa, rollback transaction nếu đang mở, giữ nguyên dữ liệu và hiển thị thông báo: "Sản phẩm đã phát sinh giao dịch (đơn hàng hoặc phiếu nhập), không thể xóa". Nếu có phiếu CONFIRMED, chỉ được sửa Mô tả; không gợi ý chuyển trạng thái.

- **E3. Chặn chuyển Đang bán khi chưa đủ điều kiện mở bán:**
  - Điều kiện: Sản phẩm đang ở trạng thái Ngừng bán (`INACTIVE`), Nhân viên bấm chuyển sang Đang bán (`ACTIVE`) nhưng vi phạm một trong các điều kiện mở bán:
    - Sản phẩm chưa có biến thể nào: hệ thống từ chối và báo "Sản phẩm cần có ít nhất một biến thể để mở bán".
    - Sản phẩm có size chưa được đặt giá bán: hệ thống từ chối và báo "Size [Tên size] chưa có giá bán" (UC-16).
    - Sản phẩm chưa có ảnh gallery nào: hệ thống từ chối và báo "Sản phẩm cần có ít nhất một ảnh để mở bán".
  - Xử lý: Hệ thống từ chối kích hoạt, giữ nguyên sản phẩm ở trạng thái Ngừng bán.

- **E4. Chặn xóa sản phẩm đã từng gắn khuyến mãi theo sản phẩm:**
  - Điều kiện: Sản phẩm đã từng gắn vào chương trình khuyến mãi theo sản phẩm (`promotion.product_promotion`), do ràng buộc khóa ngoại `[delete: restrict]` tại database (kể cả khuyến mãi đã kết thúc).
  - Xử lý: Hệ thống từ chối xóa, rollback transaction, giữ nguyên dữ liệu và thông báo: "Sản phẩm đã gắn vào chương trình khuyến mãi, không thể xóa. Vui lòng chuyển sang Ngừng bán".

- **E5. Chặn xóa sản phẩm còn tồn kho:**
  - Điều kiện: Sản phẩm có biến thể có số lượng tồn kho `variant_quantity > 0`.
  - Xử lý: Hệ thống từ chối xóa, rollback transaction, thông báo: "Sản phẩm vẫn còn hàng trong kho, không thể xóa".

- **E6. Lỗi hệ thống khi xóa sản phẩm giữa chừng:**
  - Điều kiện: Quá trình gọi Service công khai của `inventory`, `shopping` hoặc xóa dữ liệu cục bộ gặp sự cố kết nối hoặc lỗi runtime.
  - Xử lý: Toàn bộ Database Transaction bị rollback; bản ghi sản phẩm cùng mọi dữ liệu liên kết (`wishlist_item`, `variant`, `gallery`, `product_category`, `product_collection`) được bảo toàn nguyên vẹn; hệ thống thông báo: "Có lỗi xảy ra trong quá trình xóa sản phẩm, toàn bộ dữ liệu đã được hoàn tác. Vui lòng thử lại sau".

- **E7. Chặn xóa ảnh cuối cùng của sản phẩm đang Đang bán:**
  - Điều kiện: Sản phẩm đang ở trạng thái `ACTIVE` (Đang bán), nhân viên thực hiện xóa ảnh khiến số lượng ảnh trong gallery trở về 0.
  - Xử lý: Hệ thống từ chối xóa ảnh và thông báo: "Sản phẩm đang Đang bán, bắt buộc phải có ít nhất một ảnh trong bộ ảnh. Vui lòng chuyển sản phẩm sang Ngừng bán trước hoặc tải ảnh thay thế".

- **E8. Chặn thao tác làm mất bất biến mở bán của sản phẩm đang Đang bán:**
  - Điều kiện: Sản phẩm đang ở trạng thái `ACTIVE` (Đang bán), nhân viên thao tác xóa biến thể cuối cùng của sản phẩm (UC-15) hoặc thêm size mới chưa có giá bán (UC-15, UC-16).
  - Xử lý: Hệ thống từ chối thực hiện thao tác, giữ nguyên trạng thái và dữ liệu trong Database, hiển thị thông báo: "Sản phẩm đang Đang bán, không thể thực hiện thao tác làm mất điều kiện mở bán. Vui lòng chuyển sản phẩm sang Ngừng bán trước".

- **E9. Lỗi xóa key Redis sau khi Database Transaction đã commit:**
  - Điều kiện: Thao tác cập nhật sản phẩm (đổi thông tin, đổi trạng thái Đang bán/Ngừng bán, xóa sản phẩm, sửa gallery) đã commit Database Transaction thành công nhưng lệnh `DEL catalog:products` ở Redis bị lỗi kết nối hoặc timeout.
  - Xử lý:
    + Hệ thống ghi log cảnh báo mức warning kèm chi tiết lỗi Redis để đội ngũ kỹ thuật theo dõi.
    + Tuyệt đối KHÔNG rollback Database Transaction đã commit (Database là nguồn sự thật duy nhất).
    + Vẫn trả về thông báo thành công cho Nhân viên bình thường.
    + Giới hạn độ trễ: Chỉ các dữ liệu thực sự đọc từ cache công khai (Khám phá thêm UC-09 và danh sách UC-10/11) mới có thể phản ánh trễ tối đa trong thời gian TTL dự phòng còn lại (tối đa 1 giờ) hoặc cho đến lần `DEL` thành công tiếp theo. Các nghiệp vụ và truy vấn đọc trực tiếp Database (chi tiết UC-12, wishlist UC-38, giỏ hàng UC-18, đặt hàng UC-19/20, khối bán chạy UC-09) luôn thấy dữ liệu và trạng thái mới nhất ngay sau khi SQL commit.

## Postconditions
- Sản phẩm được tạo, cập nhật, đổi trạng thái hoặc xóa đúng theo thao tác.
- Mã sản phẩm tự nhiên `SP-xxxx` được cấp duy nhất, không thể sửa đổi trong suốt vòng đời sản phẩm.
- Sản phẩm mới tạo có đúng 1 giới tính, một biến thể cho mỗi size đã chọn và chưa thuộc danh mục, bộ sưu tập nào.
- Sau khi DB commit thay đổi sản phẩm hoặc gallery, hệ thống gửi `DEL catalog:products`. Nếu thay đổi ảnh hưởng nhóm điều hướng (đổi trạng thái hoặc xóa), hệ thống xóa thêm `catalog:taxa`.
- Nếu Redis bị lỗi khi gửi `DEL catalog:products` sau khi DB đã commit: hệ thống ghi log cảnh báo mức warning, không rollback DB; độ trễ tối đa TTL 1 giờ chỉ áp dụng cho dữ liệu đọc từ cache công khai, các truy vấn trực tiếp Database luôn thấy trạng thái mới nhất ngay sau khi commit.
- Nếu Database Transaction bị rollback: hệ thống tuyệt đối không gửi `DEL catalog:products`.
- Màn hình quản trị sản phẩm luôn truy vấn trực tiếp Database với `Cache-Control: no-store`.

## Acceptance Criteria

### AC-1: Thêm sản phẩm hợp lệ
Given: Nhân viên đã đăng nhập và danh sách cố định có giới tính "Nữ", size "S", "M"
When: Nhân viên nhập tên "  Bikini Liền Thân Classic  ", chọn giới tính "Nữ", size "S", "M" và lưu
Then: hệ thống tự động cắt khoảng trắng thừa thành "Bikini Liền Thân Classic" và lưu vào DB với đúng định dạng chữ hoa/thường nhập trong cùng một transaction
And: sản phẩm được tạo thành công ở trạng thái Ngừng bán (`INACTIVE`)
And: hệ thống tự cấp mã sản phẩm duy nhất theo định dạng `SP-<4 số>` (ví dụ `SP-0001`)
And: sản phẩm xuất hiện trong danh sách quản trị sản phẩm
And: trong cùng transaction, hệ thống tạo 2 biến thể `<mã SP>-S`, `<mã SP>-M` chưa có giá

### AC-2: Thiếu trường bắt buộc
Given: Nhân viên đang thêm sản phẩm
When: Nhân viên để trống tên sản phẩm hoặc không chọn giới tính hoặc không chọn size nào và bấm lưu
Then: hệ thống từ chối lưu và chỉ rõ trường bắt buộc còn thiếu
And: không có sản phẩm hay biến thể nào được tạo

### AC-3: Trùng tên sản phẩm
Given: hệ thống đã tồn tại sản phẩm có tên "Bikini Liền Thân Classic"
When: Nhân viên tạo một sản phẩm mới với tên "   bikini liền thân classic   "
Then: hệ thống từ chối lưu và báo lỗi "Tên sản phẩm đã tồn tại"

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
Given: sản phẩm A có ít nhất 1 ảnh gallery, ít nhất 1 biến thể `ACTIVE` có giá bán > 0 và mọi size của A đều đã có giá bán > 0 (kể cả khi tồn kho = 0); Redis hoạt động bình thường
When: Nhân viên bấm chuyển A sang Đang bán
Then: hệ thống thực hiện trong một Database Transaction xuyên suốt: khóa dòng sản phẩm A FOR UPDATE, kiểm tra đủ điều kiện và cập nhật A sang trạng thái `ACTIVE`
And: key `catalog:products` được xóa khỏi Redis sau khi commit DB thành công
And: sản phẩm A đủ điều kiện xuất hiện trong danh sách storefront ở request tiếp theo (theo bộ lọc và giới hạn của từng khối/danh sách); khi hết tồn kho vẫn hiển thị nhãn "Hết hàng"

### AC-6b: Mở bán thành công khi mọi biến thể đều Ngừng bán
Given: sản phẩm B có ảnh gallery, ít nhất 1 biến thể tồn tại, mọi size có giá bán > 0 nhưng mọi biến thể đều `INACTIVE`; Redis hoạt động bình thường
When: Nhân viên chuyển sản phẩm B sang Đang bán
Then: hệ thống kiểm tra điều kiện dưới khóa dòng sản phẩm trong cùng transaction và commit `product_status = ACTIVE` thành công, sau đó gửi `DEL catalog:products`
And: B bị loại khỏi danh sách trang chủ, danh mục và tìm kiếm trước khi tính tổng số hoặc giới hạn hiển thị vì không có biến thể `ACTIVE` có giá hợp lệ
And: truy cập URL chi tiết B trả HTTP 200 với tên, mô tả và gallery, không hiển thị giá bán, vô hiệu hóa size/số lượng/thêm giỏ và báo "Sản phẩm tạm ngừng kinh doanh" theo UC-12

### AC-7: Chặn chuyển Đang bán khi chưa có biến thể
Given: sản phẩm A đang Ngừng bán, đã có ảnh gallery nhưng mọi biến thể tạo lúc thêm sản phẩm đã bị xóa tại UC-15 (còn 0 biến thể)
When: Nhân viên bấm chuyển A sang Đang bán
Then: hệ thống từ chối và báo "Sản phẩm cần có ít nhất một biến thể để mở bán"
And: sản phẩm A vẫn ở trạng thái Ngừng bán

### AC-8: Chặn chuyển Đang bán khi có size chưa có giá bán
Given: sản phẩm A có biến thể size S và size L, trong đó size L chưa được thiết lập giá bán
When: Nhân viên bấm chuyển A sang Đang bán
Then: hệ thống từ chối và báo "Size L chưa có giá bán"
And: sản phẩm A vẫn ở trạng thái Ngừng bán

### AC-9: Chặn chuyển Đang bán khi chưa có ảnh gallery
Given: sản phẩm A đã có biến thể và mọi size đã có giá bán nhưng gallery chưa có ảnh nào
When: Nhân viên bấm chuyển A sang Đang bán
Then: hệ thống từ chối và báo "Sản phẩm cần có ít nhất một ảnh để mở bán"
And: sản phẩm A vẫn ở trạng thái Ngừng bán

### AC-10: Ngừng bán sản phẩm
Given: sản phẩm A đang ở trạng thái Đang bán (`ACTIVE`)
When: Nhân viên chuyển A sang Ngừng bán (`INACTIVE`)
Then: trong cùng một transaction: dòng sản phẩm A được khóa FOR UPDATE, cập nhật sang trạng thái `INACTIVE` và commit thành công
And: sau khi commit DB, hệ thống gửi `DEL catalog:products` thành công
And: ở request tiếp theo trên storefront, sản phẩm A không còn xuất hiện ở trang chủ, trang danh mục, kết quả tìm kiếm và không mở được trang chi tiết (khách hàng đã mở sẵn trang cần tải lại trang)
And: sản phẩm A bị loại khỏi khối Top 5 bán chạy trên trang chủ ở request tiếp theo mà không cần chờ tác vụ định kỳ 10 phút

### AC-11: Chặn xóa sản phẩm đã có trong đơn hàng
Given: sản phẩm A đã có ít nhất một biến thể xuất hiện trong đơn hàng
When: Nhân viên bấm xóa sản phẩm A
Then: hệ thống từ chối xóa và hiển thị thông báo "Sản phẩm đã phát sinh giao dịch (đơn hàng hoặc phiếu nhập), không thể xóa"
And: hệ thống tuyệt đối không gửi `DEL catalog:products` khi transaction bị rollback

### AC-12: Chặn xóa sản phẩm đã có trong phiếu nhập
Given: sản phẩm A chưa có đơn hàng nào nhưng đã có biến thể nằm trong phiếu nhập (kể cả phiếu nhập nháp)
When: Nhân viên bấm xóa sản phẩm A
Then: hệ thống từ chối xóa và hiển thị thông báo "Sản phẩm đã phát sinh giao dịch (đơn hàng hoặc phiếu nhập), không thể xóa"
And: hệ thống tuyệt đối không gửi `DEL catalog:products` khi transaction bị rollback

### AC-13: Chặn xóa sản phẩm đã từng gắn khuyến mãi theo sản phẩm
Given: sản phẩm A đã từng gắn vào một chương trình khuyến mãi theo sản phẩm (kể cả đã kết thúc)
When: Nhân viên bấm xóa sản phẩm A
Then: hệ thống từ chối xóa và báo lỗi "Sản phẩm đã gắn vào chương trình khuyến mãi, không thể xóa. Vui lòng chuyển sang Ngừng bán"
And: hệ thống tuyệt đối không gửi `DEL catalog:products` khi transaction bị rollback

### AC-14: Chặn xóa sản phẩm còn tồn kho > 0
Given: sản phẩm A chưa có đơn hàng hay phiếu nhập nhưng có biến thể có tồn kho > 0
When: Nhân viên bấm xóa sản phẩm A
Then: hệ thống từ chối xóa và báo lỗi "Sản phẩm vẫn còn hàng trong kho, không thể xóa"
And: hệ thống tuyệt đối không gửi `DEL catalog:products` khi transaction bị rollback

### AC-15: Toàn vẹn Transaction khi xóa sản phẩm thất bại giữa chừng
Given: sản phẩm B đủ điều kiện xóa nhưng xảy ra lỗi hệ thống khi gọi Service xóa `wishlist_item` ở module shopping
When: Nhân viên thực hiện xóa sản phẩm B
Then: toàn bộ Database Transaction bị rollback
And: bản ghi sản phẩm B, biến thể và các dữ liệu liên kết được bảo toàn nguyên vẹn
And: hệ thống tuyệt đối không gửi `DEL catalog:products` khi transaction bị rollback
And: hệ thống hiển thị thông báo lỗi và yêu cầu thử lại sau

### AC-16: Xóa sản phẩm hợp lệ
Given: sản phẩm B chưa từng có trong đơn hàng hoặc phiếu nhập nào, chưa từng gắn khuyến mãi và tồn kho mọi biến thể = 0
When: Nhân viên xác nhận xóa sản phẩm B
Then: trong cùng một transaction, hệ thống xóa bản ghi sản phẩm B cùng các dữ liệu con liên kết (biến thể, gallery, liên kết danh mục, liên kết bộ sưu tập, wishlist_item)
And: sau khi commit DB thành công, key `catalog:products` được xóa khỏi Redis
And: sản phẩm B biến mất hoàn toàn khỏi danh sách quản trị

### AC-17: Quản lý gallery và ảnh đại diện
Given: sản phẩm A có 3 ảnh với thứ tự hiển thị 1, 2, 3
When: Nhân viên đổi ảnh vị trí số 2 lên vị trí số 1 và lưu
Then: ảnh mới ở vị trí số 1 trở thành ảnh đại diện của sản phẩm A
And: các ảnh còn lại được tự động chuẩn hóa thứ tự liên tục 2, 3
And: key `catalog:products` được xóa khỏi Redis sau khi commit DB

### AC-18: Chặn xóa ảnh cuối cùng khi sản phẩm đang Đang bán
Given: sản phẩm A đang ở trạng thái `ACTIVE` (Đang bán) và chỉ còn đúng 1 ảnh trong gallery
When: Nhân viên thực hiện xóa ảnh đó
Then: hệ thống từ chối xóa ảnh và hiển thị thông báo "Sản phẩm đang Đang bán, bắt buộc phải có ít nhất một ảnh trong bộ ảnh. Vui lòng chuyển sản phẩm sang Ngừng bán trước hoặc tải ảnh thay thế"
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

### AC-21: Tạo sản phẩm với 1 giới tính, nhiều size, chưa thuộc danh mục/bộ sưu tập
Given: danh sách cố định có giới tính "Nữ" và size "S", "M", "L"
When: Nhân viên mở form thêm sản phẩm, chọn giới tính "Nữ", size "S", "M", "L" và lưu
Then: form không có ô Danh mục và Bộ sưu tập
And: trong một Database Transaction, hệ thống tạo sản phẩm với đúng 1 giới tính và 3 biến thể `<mã SP>-S`, `<mã SP>-M`, `<mã SP>-L` có `variant_sell_price = NULL`, `variant_status = ACTIVE`, tồn kho 0
And: sản phẩm có 0 liên kết `catalog.product_category` và 0 liên kết `catalog.product_collection`

### AC-22: Chặn xóa biến thể cuối cùng của sản phẩm đang Đang bán
Given: sản phẩm A đang ở trạng thái `ACTIVE` (Đang bán) và chỉ còn đúng 1 biến thể duy nhất
When: Nhân viên thực hiện xóa biến thể đó (tại UC-15)
Then: hệ thống từ chối xóa và hiển thị thông báo "Sản phẩm đang Đang bán, không thể xóa biến thể cuối cùng. Vui lòng chuyển sản phẩm sang Ngừng bán trước"
And: biến thể đó vẫn được giữ nguyên trong sản phẩm A

### AC-23: Đồng bộ chống cạnh tranh giữa chuyển Đang bán và sửa dữ liệu con
Given: sản phẩm A đang được xử lý chuyển sang Đang bán trong Transaction T1 (đang giữ khóa FOR UPDATE trên dòng A)
When: một thao tác sửa ảnh hoặc biến thể của A được gửi tới trong Transaction T2
Then: T2 phải chờ Transaction T1 hoàn tất để kiểm tra tính toàn vẹn trên trạng thái mới nhất của A, đảm bảo không có tình trạng mở bán với dữ liệu không hợp lệ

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
Given: sản phẩm A đang `ACTIVE`, chưa có phiếu CONFIRMED, có biến thể `ACTIVE` giá hợp lệ; fixture cache danh sách `catalog:products` và top 15 reporting đều chứa A; cache còn TTL không quá 1 giờ và Redis vẫn đọc được
When: Nhân viên Ngừng bán A, Database Transaction đã commit `product_status = INACTIVE` vào PostgreSQL, nhưng lệnh `DEL catalog:products` ở Redis bị timeout hoặc lỗi kết nối
Then: hệ thống ghi nhận log cảnh báo (warning log) kèm chi tiết lỗi Redis
And: toàn bộ thay đổi dữ liệu trong PostgreSQL được giữ nguyên, tuyệt đối KHÔNG rollback Database Transaction đã commit
And: hệ thống vẫn trả về thông báo thao tác thành công cho Nhân viên
And: các truy vấn đọc trực tiếp Database (chi tiết UC-12, wishlist UC-38, giỏ hàng UC-18, đặt hàng UC-19/20, lọc khối bán chạy UC-09) lập tức thấy trạng thái mới nhất từ Database
And: chỉ các dữ liệu đọc từ cache công khai (Khám phá thêm UC-09 và danh sách UC-10/11) chấp nhận có thể cũ (stale cache) tối đa trong thời gian TTL dự phòng còn lại (tối đa 1 giờ) hoặc cho đến lần `DEL` thành công tiếp theo
And: với thao tác Ngừng bán A, request trang chủ ngay sau commit có thể còn thấy A trong Khám phá thêm từ cache cũ, nhưng khối Bán chạy loại A qua kiểm tra trạng thái DB hiện hành, dù cache top 15 của reporting vẫn chứa A
And: khi cache cũ hết TTL hoặc key được xóa thành công, request mới cho Khám phá thêm không còn trả A; TTL không tự thay DOM đã mở trên trình duyệt

### AC-27: Sản phẩm đã nhập kho vẫn được sửa Mô tả
Given: sản phẩm A có biến thể thuộc phiếu nhập `CONFIRMED`, tên/giới tính/giá/trạng thái/gallery đã được lưu
When: Nhân viên chỉ sửa Mô tả của A và lưu
Then: server khóa sản phẩm, kiểm tra lại phiếu xác nhận qua Service inventory trong cùng transaction và chỉ lưu Mô tả cùng dấu thời gian kỹ thuật
And: mọi dữ liệu còn lại giữ nguyên; sau commit làm mới cache theo quy tắc thành công/lỗi Redis hiện có

### AC-28: Khóa mọi thay đổi khác sau nhập kho, kể cả API và request hỗn hợp
Given: A có một phiếu nhập `CONFIRMED`; thực hiện mỗi tình huống độc lập với tồn kho còn hàng hoặc đã về 0
When: Nhân viên lần lượt gửi yêu cầu đổi tên/giới tính, thêm/xóa/đổi thứ tự ảnh, chuyển ACTIVE/INACTIVE, xóa A hoặc sửa đồng thời Mô tả và tên
Then: tất cả thao tác đều bị từ chối; xóa theo E2, các thay đổi khác theo E10
And: toàn bộ DB giữ nguyên, kể cả Mô tả trong request hỗn hợp; không gửi `DEL catalog:products`
And: chặn cả request gửi trực tiếp và form đã mở trước khi phiếu chuyển sang CONFIRMED
And: E10 không áp dụng cho việc gắn/gỡ A vào danh mục, bộ sưu tập tại UC-17

### AC-29: Phiếu nháp/hủy chưa khóa sửa, phiếu xác nhận khóa toàn sản phẩm
Given: A chỉ có phiếu DRAFT và CANCELLED; B có hai biến thể, chỉ một biến thể từng thuộc phiếu CONFIRMED và tồn kho hiện tại của cả hai bằng 0
When: Nhân viên sửa tên A hợp lệ và sửa tên B
Then: A được sửa theo Flow 2a; B bị chặn theo E10, không phụ thuộc biến thể nào đã nhập hay còn hàng
And: việc A chưa bị khóa sửa không thay thế điều kiện chặn xóa khi đã liên kết bất kỳ phiếu nhập nào

### AC-30: Tuần tự hóa khóa sửa với xác nhận nhập kho
Given: A chưa có phiếu CONFIRMED, form sửa tên đã mở; transaction xác nhận nhập và transaction sửa tên dùng cùng khóa cha theo hợp đồng Service công khai
When: thực hiện độc lập hai thứ tự cấp khóa: xác nhận nhập giữ khóa trước, hoặc sửa tên giữ khóa trước
Then: nếu xác nhận nhập commit trước, request sửa tên chờ khóa rồi đọc lại CONFIRMED và bị từ chối theo E10, tên giữ nguyên
And: nếu sửa tên commit trước, thay đổi hợp lệ được giữ; xác nhận nhập sau đó thành công thì mọi request sửa ngoài Mô tả tiếp theo bị khóa
And: không có thay đổi bị cấm nào commit dựa trên kết quả kiểm tra trước xác nhận nhập; nhánh từ chối không gửi `DEL catalog:products`

### AC-31: (bỏ: form sản phẩm không còn đổi danh mục/bộ sưu tập; gắn/gỡ tại UC-17)

### AC-32: Tạo sản phẩm và biến thể nguyên tử
Given: Nhân viên tạo sản phẩm với giới tính "Nữ", size "S" và "M"
When: việc tạo biến thể size M gặp lỗi
Then: toàn bộ Database Transaction bị rollback
And: không có sản phẩm hay biến thể nào được lưu
And: hệ thống báo lỗi và yêu cầu thử lại

## Dependencies
- **Upstream UC:**
  - UC-02 Đăng nhập (xác thực quyền Nhân viên quản trị).
  - Dữ liệu seed danh sách Giới tính và Size cố định (không có UC quản lý).
- **Downstream UC:**
  - UC-09 Xem trang chủ (hiển thị sản phẩm mới, khối bán chạy).
  - UC-10 Xem sản phẩm theo danh mục (lọc và duyệt sản phẩm công khai).
  - UC-11 Tìm kiếm sản phẩm (tìm kiếm sản phẩm công khai).
  - UC-12 Xem chi tiết sản phẩm (hiển thị thông tin chi tiết, gallery, giá và chọn biến thể).
  - UC-15 Quản lý biến thể theo size (thêm/xóa/đổi trạng thái biến thể sau khi tạo sản phẩm; tuân thủ bất biến mở bán của sản phẩm cha).
  - UC-17 Quản lý danh mục và bộ sưu tập (gắn/gỡ sản phẩm vào danh mục, bộ sưu tập).
  - UC-16 Quản lý giá bán theo size (định giá cho từng size của sản phẩm để đủ điều kiện mở bán).
  - UC-28 Quản lý khuyến mãi theo sản phẩm (áp dụng mức giảm giá cho sản phẩm).
  - UC-33 Lập phiếu nhập (nhập hàng theo biến thể của sản phẩm).
  - UC-38 Quản lý danh sách yêu thích (khách hàng thả tim sản phẩm).
- **Internal Services:**
  - Module `inventory`: Service kiểm tra giao dịch phiếu nhập (`goods_receipt_detail`). Tồn kho (`catalog.variant.variant_quantity`) thuộc module catalog nên đọc trực tiếp, không gọi inventory để khởi tạo hay dọn tồn kho (06/12/2026).
  - Module `ordering`: Service kiểm tra giao dịch đơn hàng (`order_detail`).
  - Module `promotion`: Service kiểm tra sản phẩm đã từng gắn khuyến mãi (`product_promotion`).
  - Module `shopping`: Service dọn bản ghi `wishlist_item` khi xóa sản phẩm.
- **External Systems:** không có

## Notes
- **Khóa sau nhập kho (UC-14-Q11, developer chốt tại Codex 23/11/2026):** có phiếu `CONFIRMED` là khóa toàn bộ thay đổi Catalog của sản phẩm ngoài Mô tả, bao gồm giá, trạng thái, biến thể và giới tính; không bao gồm liên kết danh mục, bộ sưu tập (06/12/2026). Quy tắc này ưu tiên hơn quyền sửa trong các quyết định cũ; không tự mở khóa khi tồn kho về 0. Phải cấu hình giá/trạng thái/biến thể mong muốn trước xác nhận nhập; nếu đã xác nhận khi chưa định giá hoặc đang INACTIVE thì không được sửa giá/mở bán để khắc phục bằng các UC này.
- **Hợp đồng với inventory:** kiểm tra phiếu xác nhận qua Service công khai dùng cùng DB transaction sau khóa sản phẩm cha; UC-34 khóa dòng phiếu nhập, rồi gọi Service Catalog khóa tất cả sản phẩm theo `product_key ASC` trước khi khóa biến thể theo `variant_key ASC`. Giữ khóa đến commit/rollback và kiểm tra lại dữ liệu đã commit sau khi chờ. UC-34 đã đồng bộ đặc tả hợp đồng này theo yêu cầu xử lý rà soát tại Codex ngày 23/11/2026; chưa xác nhận triển khai/kiểm thử runtime.
- **Thứ tự khóa:** UC-14/15 không khóa Giới tính/Size vì hai danh sách cố định, không ai sửa hoặc xóa khi hệ thống chạy; khóa ngoại của CSDL bảo đảm tồn tại (dev chốt 06/12/2026). Gắn/gỡ danh mục, bộ sưu tập theo UC-17, không khóa sản phẩm. Sản phẩm khóa theo `product_key ASC`, sau đó mới đến biến thể.
- Service inventory kiểm tra CONFIRMED từ Catalog chỉ đọc trạng thái đã commit, không khóa dòng phiếu nhập sau khi Catalog đã khóa sản phẩm. Khóa sản phẩm chung với UC-34 ngăn một lần xác nhận mới chen vào giữa kiểm tra và ghi; không đảo sang thứ tự sản phẩm → phiếu nhập.
- Giao thức khóa/kiểm tra này dùng isolation `READ COMMITTED`: truy vấn CONFIRMED phải chạy sau khi đã được cấp khóa sản phẩm, không tái sử dụng dữ liệu form, kết quả tải trước hoặc snapshot transaction cũ. Câu lệnh mới sau chờ khóa phải thấy lần xác nhận đã commit.
- **Quy tắc Cache (BR-GIAIDOAN1):** 
  - Thay đổi sản phẩm hoặc gallery: xóa `catalog:products` sau commit. Khi thay đổi ảnh hưởng nhóm điều hướng, xóa thêm `catalog:taxa`.
  - Nếu Database Transaction bị rollback: tuyệt đối không gửi `DEL catalog:products`.
  - Nếu Database Transaction commit thành công nhưng Redis bị lỗi/timeout: hệ thống ghi log warning, không rollback DB, vẫn thông báo thành công cho Nhân viên; độ trễ tối đa TTL 1 giờ chỉ áp dụng cho dữ liệu thực sự đọc từ cache công khai (Khám phá thêm và danh sách tìm kiếm). Các truy vấn trực tiếp Database không cache (chi tiết, wishlist, giỏ hàng, đặt hàng, lọc khối bán chạy) luôn nhận trạng thái mới nhất từ DB. Cache TTL không tự động làm mới giao diện trình duyệt của khách hàng nếu khách hàng không tải lại trang.
  - Màn hình quản trị sản phẩm tuyệt đối không cache, luôn đọc Database trực tiếp với `Cache-Control: no-store`.
- **Ranh giới Modular Monolith (AGENTS.md):** Module `catalog` không truy cập trực tiếp các bảng của `ordering`, `inventory`, `promotion` hay `shopping`. Việc kiểm tra ràng buộc giao dịch hoặc dọn dữ liệu liên quan được thực hiện qua Service công khai của các module đó.
- **Toàn vẹn Transaction & Đồng bộ chống cạnh tranh (AGENTS.md):** 
  - Mọi thao tác kiểm tra giao dịch/tồn kho và xóa dữ liệu liên quan khi xóa sản phẩm, cũng như thao tác chuyển Đang bán và các thao tác sửa dữ liệu con (ảnh, biến thể, giá), phải chạy trong Database Transaction có khóa dòng sản phẩm cha `catalog.product FOR UPDATE` để chống race condition và bảo toàn tính toàn vẹn trạng thái/giá.
  - Lưu ý quan trọng: Khóa dòng sản phẩm đơn lẻ này (`FOR UPDATE`) chỉ bảo vệ tính nhất quán dữ liệu của chính sản phẩm đó; nó không thể thay thế cho cơ chế bảo đảm tính duy nhất toàn cục của tên sản phẩm (uniqueness giữa các sản phẩm khác nhau). Cơ chế bảo đảm tính duy nhất nguyên tử tên sản phẩm cần giải pháp toàn cục riêng (unique constraint ở database hoặc cơ chế khóa toàn cục tương đương).

### Quyết định đã chốt
- UC-14-Q11 (23/11/2026, developer trả lời tại Codex): "chỉ được phép sửa mô tả" và "Có phiếu nhập đã xác nhận (CONFIRMED)". Khóa cả giá, trạng thái, biến thể và các thuộc tính liên quan (trừ liên kết danh mục, bộ sưu tập theo quyết định 06/12/2026); các quyết định sửa/mở bán bên dưới chỉ áp dụng trước mốc này.
- Admin chỉ quản lý tài khoản và gán vai trò cho tài khoản; mọi thao tác vận hành cửa hàng do Nhân viên thực hiện (đã chốt 15/11/2026).
- Sản phẩm gồm: mã tự nhiên `product_id`, tên, mô tả, trạng thái, 1 giới tính, 0..N danh mục, 0..N bộ sưu tập, bộ ảnh (gallery) gắn theo sản phẩm có thứ tự hiển thị (đã chốt 15/11/2026 theo ERD; danh mục chuyển sang 0..N ngày 06/12/2026).
- Developer chốt 06/12/2026: Giới tính và Size là danh sách cố định theo seed, portal không có màn hình quản lý. Tạo sản phẩm chọn đúng 1 giới tính và ít nhất 1 size; hệ thống tạo một biến thể cho mỗi size trong cùng transaction với sản phẩm. Danh mục không còn bắt buộc; sản phẩm thuộc 0..N danh mục qua `catalog.product_category`. Liên kết danh mục, bộ sưu tập độc lập với phiếu nhập.
- Đánh giá sản phẩm (review) để giai đoạn 2, không làm trong MVP; `product_total_score_review` mặc định 0 (đã chốt 15/11/2026).
- Bảng size không phải trường của sản phẩm; cả cửa hàng dùng một bảng size chung, nội dung cố định (hard-code như trang thông tin) (đã chốt 15/11/2026).
- Sản phẩm có 2 trạng thái: Đang bán (`ACTIVE`) và Ngừng bán (`INACTIVE`). Sản phẩm mới tạo ở trạng thái Ngừng bán. Mã sản phẩm dạng `SP-<4 số tăng dần>` do hệ thống cấp, không cho sửa (đã chốt 22/11/2026, UC-14-Q1).
- Điều kiện mở bán (chuyển sang Đang bán): phải có ít nhất 1 ảnh trong gallery, ít nhất 1 biến thể và mọi size đã được đặt giá bán > 0; tồn kho = 0 vẫn cho phép mở bán (storefront hiển thị "Hết hàng") (đã chốt 22/11/2026, UC-14-Q1).
- Tên sản phẩm là duy nhất trong toàn hệ thống (so sánh không phân biệt hoa/thường dựa trên chuỗi đã trim). Tên lưu trong DB là tên đã được trim, giữ nguyên định dạng chữ hoa/thường người dùng nhập (đã chốt 22/11/2026, UC-14-Q3).
- Bộ ảnh (gallery) có thứ tự liên tục từ 1..N. Ảnh có thứ tự = 1 mặc định là ảnh đại diện trên storefront và quản trị. Đổi vị trí hoặc xóa ảnh sẽ tự động chuẩn hóa lại thứ tự trong Database Transaction (đã chốt 22/11/2026, UC-14-Q4).
- Danh sách quản trị phân trang cố định 20 sản phẩm/trang, sắp xếp mới nhất lên đầu (`product_created_at` DESC), hỗ trợ tìm theo tên hoặc mã SP, lọc kết hợp theo trạng thái, danh mục, giới tính (đã chốt 22/11/2026, UC-14-Q5, UC-14-Q5a).
- Chặn xóa mọi sản phẩm đã từng gắn vào chương trình khuyến mãi theo sản phẩm (`promotion.product_promotion`), kể cả đã kết thúc, do ràng buộc khóa ngoại `[delete: restrict]` tại DBML để bảo toàn lịch sử khuyến mãi; nếu không kinh doanh thì chuyển sang Ngừng bán (đã chốt 22/11/2026, UC-14-Q6).
- Chặn xóa ảnh cuối cùng trong bộ ảnh (gallery) nếu sản phẩm đang ở trạng thái `ACTIVE` (Đang bán) để bảo đảm điều kiện mở bán; không tự động chuyển trạng thái ngầm (đã chốt 22/11/2026, UC-14-Q7).
- Điều kiện mở bán (ít nhất 1 ảnh, ít nhất 1 biến thể tồn tại, mọi size có giá bán > 0) là bất biến trong suốt thời gian sản phẩm ở trạng thái ACTIVE. Hệ thống chặn mọi thao tác làm mất điều kiện mở bán (chặn xóa ảnh cuối cùng, chặn xóa biến thể cuối cùng, chặn thêm biến thể có size mới chưa có giá bán khi sản phẩm đang ACTIVE), yêu cầu nhân viên chuyển sang Ngừng bán trước; hệ thống tuyệt đối không tự động chuyển trạng thái ngầm. Dùng chung cơ chế khóa dòng sản phẩm cha `catalog.product FOR UPDATE` giữa UC-14, UC-15, UC-16 khi ghi để chống race condition (đã chốt 23/11/2026, UC-14-Q8).
- Bảo đảm tính duy nhất nguyên tử của tên sản phẩm lúc ghi trong cùng một Database Transaction (phân biệt tạo mới và sửa giữ nguyên tên chính nó; 2 request gửi đồng thời thì đúng một request thành công và một request báo lỗi E1) (đã chốt 23/11/2026, UC-14-Q9).
- Sau khi DB commit, gửi `DEL` key theo quy tắc cache. Redis lỗi thì ghi log cảnh báo và báo thành công. Dữ liệu cũ tồn tại tối đa đến hết TTL 1 giờ hoặc lần xóa thành công tiếp theo. Khi DB rollback, bỏ qua `DEL` (dev đổi 03/12/2026).

### Giả định [GD]
- UC-14-Q11 đã chốt: chỉ sửa Mô tả sau phiếu CONFIRMED; bao gồm khóa giá/trạng thái/biến thể và giới tính (23/11/2026, phạm vi cập nhật 06/12/2026).
- [GD] Danh sách giới tính và size cố định theo dữ liệu seed, thêm giá trị mới chỉ qua seed.
- [GD] Form sản phẩm bỏ ô Danh mục/Bộ sưu tập, chỉ gắn tại UC-17.
- [GD] Biến thể tạo cùng sản phẩm dùng mặc định UC-15: `variant_status = ACTIVE`, giá NULL; tồn kho và giá vốn = 0 theo DEFAULT cột `catalog.variant` (phần tồn kho đã chốt 06/12/2026).
- [GD] SKU trùng hoặc vượt 60 ký tự khi tạo sản phẩm thì rollback cả sản phẩm, dùng thông báo của UC-15 E4.
- [GD] Thiếu size khi tạo mới dùng thông báo "Vui lòng chọn ít nhất một size" như UC-15 E1.
- [GD] Cột Danh mục ở danh sách quản trị liệt kê mọi danh mục, ngăn cách bằng dấu phẩy, "—" khi không có.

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
- v17 (2026-12-06): giới tính, size cố định theo seed; tạo sản phẩm chọn 1 giới tính và nhiều size, sinh biến thể cùng transaction; bỏ ô Danh mục/Bộ sưu tập khỏi form (gắn tại UC-17); danh mục không bắt buộc (0..N qua `catalog.product_category`); E10 không chặn liên kết danh mục/bộ sưu tập. Sửa AC-1, AC-2, AC-5, AC-7, AC-16, AC-21, AC-25, AC-27, AC-28; bỏ AC-31; thêm AC-32.
- v18 (2026-12-06): bỏ khóa `FOR KEY SHARE` trên Giới tính/Size khi tạo, sửa sản phẩm (danh sách cố định, dev chốt GD-16); cập nhật Main 5, Alt 2a và ghi chú thứ tự khóa.
- v19 (2026-12-06): bỏ `inventory.stock`; tồn kho đọc trên `catalog.variant.variant_quantity`, biến thể mới có tồn/giá vốn 0 theo DEFAULT cột, không gọi inventory khởi tạo/dọn tồn kho. Sửa Main 5, Alt xóa sản phẩm, E5, E6 (dữ liệu liên kết), AC-15 (điểm lỗi chuyển sang Service shopping), AC-16 (dữ liệu con), AC-32, Internal Services, Giả định.
