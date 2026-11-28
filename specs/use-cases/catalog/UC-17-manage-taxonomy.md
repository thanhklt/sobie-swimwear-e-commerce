# UC-17: Quản lý danh mục, bộ sưu tập và thuộc tính

## Metadata
- **ID:** UC-17
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** ready

## Actor
Nhân viên

## Trigger
Nhân viên mở mục Danh mục, Bộ sưu tập, Giới tính, Size trong khu vực quản trị.

## Preconditions
- Nhân viên đã đăng nhập vào portal quản trị với vai trò Nhân viên (UC-02).

## Main Flow
1. Nhân viên chọn loại cần quản lý: Danh mục, Bộ sưu tập, Giới tính, Size.
2. Hệ thống hiển thị danh sách hiện có của loại đó (tên mục và số lượng sản phẩm hoặc biến thể đang liên kết).
3. Nhân viên chọn thêm mới và nhập tên mục (ví dụ Giới tính: Nữ, Nam; Size: S, M, L).
4. Hệ thống chuẩn hóa tên (cắt khoảng trắng đầu/cuối - trim, gom nhiều khoảng trắng liên tiếp bên trong thành một khoảng trắng đơn) và kiểm tra dữ liệu:
   - Tên không được để trống (xem E1).
   - Độ dài tên không vượt quá quy định: tối đa 255 ký tự với Danh mục và Bộ sưu tập; tối đa 50 ký tự với Giới tính, Size (xem E1).
   - Tên không trùng lặp (so sánh không phân biệt hoa/thường - case-insensitive) với các mục đã có trong cùng loại (xem E1).
5. Hệ thống lưu bản ghi mới vào cơ sở dữ liệu PostgreSQL trong một transaction:
   - Việc kiểm tra trùng tên trên chuỗi đã chuẩn hóa (không phân biệt hoa/thường) phải được đảm bảo nguyên tử khi ghi (kể cả khi có thao tác đồng thời tạo mục cùng tên). Nếu trùng tên hoặc lỗi kết nối, transaction rollback, hệ thống dừng xử lý, không tăng phiên bản cache, chuyển sang E1 hoặc báo lỗi hệ thống.
   - Sau khi cơ sở dữ liệu commit thành công: hệ thống gửi lệnh tăng số phiên bản catalog (`catalog_version`) tới Redis để làm mới cache storefront. Nếu Redis gặp sự cố, hệ thống xử lý theo E4.
6. Hệ thống hiển thị thông báo thêm thành công và cập nhật danh sách hiển thị.

## Alternative Flows
- **3a. Sửa tên mục:**
  1. Tại danh sách của loại đang chọn, Nhân viên chọn sửa một mục và nhập tên mới.
  2. Hệ thống chuẩn hóa (cắt khoảng trắng thừa đầu/cuối và gom khoảng trắng nội bộ) và kiểm tra tên mới như bước 4 của Main Flow (không trống, đúng giới hạn độ dài, không trùng với các mục khác trong cùng loại).
  3. Trong một Database Transaction, hệ thống khóa mục taxonomy `FOR UPDATE`, xác định và khóa các sản phẩm liên quan theo `product_key ASC` (Danh mục/Giới tính/Bộ sưu tập qua liên kết sản phẩm; Size qua biến thể). UC-14/15 phải lấy đủ khóa taxonomy `FOR KEY SHARE` trước khóa sản phẩm khi tạo/đặt tham chiếu, không giữ khóa sản phẩm rồi chờ mục này. Sau khi chờ khóa, đọc lại các liên kết hiện hành và gọi Service công khai inventory cùng transaction kiểm tra phiếu `CONFIRMED` của mọi sản phẩm còn liên quan; nếu ít nhất một sản phẩm đã nhập thì chặn toàn bộ đổi tên theo E5. Không chỉ kiểm tra riêng biến thể dùng size đó. Khi hợp lệ, cập nhật tên mới:
     - Đối với Size, hệ thống chỉ đổi tên hiển thị, giữ nguyên mã SKU (`variant_id`) bất biến của các biến thể đã tạo trước đó; các màn hình hiển thị tự động cập nhật tên mới qua liên kết khóa ngoại.
     - Việc kiểm tra trùng tên không phân biệt hoa/thường trên chuỗi đã chuẩn hóa được đảm bảo nguyên tử khi ghi. Nếu cập nhật cơ sở dữ liệu thất bại (kể cả do thao tác đồng thời dẫn đến trùng tên): transaction rollback, dừng xử lý, chuyển sang E1 hoặc báo lỗi hệ thống.
  4. Sau khi cơ sở dữ liệu commit thành công, hệ thống gửi lệnh tăng số phiên bản catalog (`catalog_version`) tới Redis để làm mới cache storefront (nếu Redis lỗi, xem E4).
  5. Hệ thống hiển thị thông báo sửa thành công và cập nhật lại danh sách.
- **3b. Xóa mục chưa được sử dụng:**
  1. Nhân viên chọn xóa một mục hiển thị chưa có sản phẩm hoặc biến thể nào liên kết.
  2. Hệ thống hiển thị hộp thoại yêu cầu xác nhận xóa.
  3. Nhân viên xác nhận xóa.
  4. Hệ thống thực hiện xóa bản ghi trong cơ sở dữ liệu PostgreSQL:
     - Lấy khóa mục taxonomy `FOR UPDATE` trước kiểm tra/xóa, thống nhất thứ tự taxonomy trước sản phẩm; các request tạo liên kết UC-14/15 phải chờ mục này trước khi giữ khóa sản phẩm.
     - Tại thời điểm xóa, cơ sở dữ liệu kiểm tra ràng buộc toàn vẹn khóa ngoại (`ON DELETE RESTRICT`). Nếu có sản phẩm hoặc biến thể liên kết phát sinh đồng thời từ request khác, cơ sở dữ liệu từ chối xóa, transaction rollback và chuyển sang E2.
  5. Sau khi cơ sở dữ liệu commit xóa thành công, hệ thống gửi lệnh tăng số phiên bản catalog (`catalog_version`) tới Redis để làm mới cache storefront (nếu Redis lỗi, xem E4).
  6. Hệ thống hiển thị thông báo xóa thành công và loại bỏ mục khỏi danh sách hiển thị.
- **3c. Xóa mục đang được sản phẩm hoặc biến thể sử dụng:** xem E2.
- **1a. Người dùng không có quyền truy cập:** xem E3.

## Exceptions
- **E5. Không đổi tên taxonomy làm thay đổi sản phẩm đã nhập kho:** Nếu mục đang liên kết trực tiếp hoặc qua biến thể với bất kỳ sản phẩm nào có phiếu `CONFIRMED`, từ chối toàn bộ request đổi tên; báo "Thuộc tính đang dùng cho sản phẩm đã nhập kho, không thể đổi tên". Không đổi tên, không tạo mục thay thế hoặc tự tách liên kết, không đổi SKU, không tăng catalog_version. Áp dụng cả Danh mục/Bộ sưu tập/Giới tính/Size, request trực tiếp và form cũ. Phiếu DRAFT/CANCELLED chưa kích hoạt khóa này, tồn kho về 0 không gỡ khóa.
- **E1. Tên không hợp lệ (trống, vượt quá độ dài hoặc trùng tên):**
  - Tên để trống sau khi chuẩn hóa: hệ thống báo lỗi "Tên không được để trống".
  - Tên vượt quá độ dài tối đa (256 ký tự trở lên với Danh mục/Bộ sưu tập; 51 ký tự trở lên với Giới tính/Size): hệ thống báo lỗi "Tên vượt quá độ dài cho phép".
  - Tên trùng (so sánh không phân biệt hoa/thường trên chuỗi đã chuẩn hóa, được đảm bảo nguyên tử khi ghi kể cả khi có thao tác đồng thời): hệ thống không lưu và báo lỗi "Tên đã tồn tại".
  - Cơ sở dữ liệu không lưu thay đổi; hệ thống giữ nguyên dữ liệu đang nhập để Nhân viên chỉnh sửa.
- **E2. Xóa mục đang được sử dụng (phát hiện trước hoặc tại thời điểm xóa trong DB):**
  - Đối với Danh mục, Bộ sưu tập, Giới tính: Nếu đang có ít nhất 1 sản phẩm liên kết (kể cả liên kết mới tạo đồng thời), hệ thống từ chối xóa, rollback dữ liệu và báo lỗi: "Đang có {N} sản phẩm thuộc danh mục này, không thể xóa" (hoặc "Đang có {N} sản phẩm gắn bộ sưu tập này, không thể xóa", "Đang có {N} sản phẩm thuộc giới tính này, không thể xóa").
  - Đối với Size: Nếu đang có ít nhất 1 biến thể liên kết, hệ thống từ chối xóa, rollback dữ liệu và báo lỗi: "Đang có {N} biến thể đang sử dụng mục này, không thể xóa".
  - Dữ liệu trong cơ sở dữ liệu được bảo toàn nguyên vẹn.
- **E3. Sai vai trò hoặc chưa đăng nhập:**
  - Người dùng có vai trò Admin truy cập chức năng: hệ thống từ chối truy cập và báo "Chức năng chỉ dành cho Nhân viên" (HTTP 403).
  - Người dùng chưa đăng nhập hoặc có vai trò Khách hàng: hệ thống chuyển hướng về trang đăng nhập của portal quản trị (UC-02).
- **E4. Lỗi kết nối Redis khi làm mới cache:**
  - Cơ sở dữ liệu đã commit thành công nhưng việc gửi lệnh tăng `catalog_version` tới Redis thất bại (mất kết nối hoặc timeout): hệ thống ghi log cảnh báo (warning log), không rollback cơ sở dữ liệu, vẫn trả về thông báo thành công cho Nhân viên. Dữ liệu cache cũ trên storefront sẽ tự động làm mới khi hết hạn TTL dự phòng 5 phút hoặc ở lần cập nhật catalog thành công tiếp theo.

## Postconditions
- Mục Danh mục, Bộ sưu tập, Giới tính, Size được tạo mới, cập nhật tên hoặc xóa thành công khỏi cơ sở dữ liệu PostgreSQL.
- Khi cập nhật Redis thành công: số phiên bản catalog (`catalog_version`) trong Redis được tăng lên, làm mới cache dữ liệu công khai trên storefront (dữ liệu mới hiển thị ngay trên menu, bộ lọc và trang sản phẩm storefront).
- Khi Redis gặp sự cố: xử lý theo ngoại lệ E4 (cơ sở dữ liệu đã commit thành công, giao diện báo thành công cho Nhân viên; dữ liệu cache cũ trên storefront sẽ tự động làm mới khi hết hạn TTL dự phòng 5 phút khi Redis còn truy xuất được).
- Khi đổi tên Size: các biến thể cũ giữ nguyên mã SKU (`variant_id`).
- Dữ liệu mới/cập nhật được dùng ngay khi tạo/sửa sản phẩm (UC-14), biến thể (UC-15) trong portal quản trị.

## Acceptance Criteria

### AC-1: Thêm danh mục thành công
Given: chưa có danh mục "Đồ bơi liền thân"
When: Nhân viên nhập "Đồ bơi liền thân" và bấm lưu
Then: danh mục được lưu thành công vào cơ sở dữ liệu, hiển thị trong danh sách quản trị và xuất hiện trong menu danh mục của storefront

### AC-2: Chặn thêm trùng tên (không phân biệt hoa/thường)
Given: đã có danh mục "Bikini"
When: Nhân viên thêm danh mục "bikini" (chữ thường)
Then: hệ thống không lưu vào cơ sở dữ liệu và báo lỗi "Tên đã tồn tại"

### AC-3: Chuẩn hóa khoảng trắng đầu/cuối và gom khoảng trắng nội bộ
Given: chưa có bộ sưu tập "Hè 2026"
When: Nhân viên nhập tên "  Hè     2026   " (có khoảng trắng thừa ở đầu, cuối và giữa) và bấm lưu
Then: bộ sưu tập được lưu vào cơ sở dữ liệu với tên chuẩn hóa chính xác là "Hè 2026"

### AC-4: Chặn tên để trống
Given: Nhân viên đang thêm mới mục Size
When: Nhân viên để trống ô tên (hoặc chỉ nhập khoảng trắng) và bấm lưu
Then: hệ thống không lưu vào cơ sở dữ liệu và báo lỗi "Tên không được để trống"

### AC-5: Thêm bộ sưu tập thành công
Given: Nhân viên đang ở mục Bộ sưu tập
When: Nhân viên thêm bộ sưu tập "Hè 2026"
Then: bộ sưu tập "Hè 2026" xuất hiện trong danh sách và chọn được khi tạo hoặc sửa sản phẩm (UC-14)

### AC-6: Ngừng áp dụng từ 28/11/2026
Kịch bản thêm màu đã bị loại bỏ cùng catalog.color. Giữ mã AC để bảo toàn tham chiếu lịch sử; không dùng làm tiêu chí triển khai hoặc sinh test mới.

### AC-7: Thêm giới tính thành công
Given: Nhân viên đang ở mục Giới tính
When: Nhân viên thêm giới tính "Trẻ em"
Then: giới tính "Trẻ em" xuất hiện trong danh sách, chọn được khi tạo sản phẩm (UC-14) và xuất hiện trong bộ lọc (UC-10)

### AC-8: Thêm size thành công
Given: Nhân viên đang ở mục Size
When: Nhân viên thêm size "XL"
Then: size "XL" xuất hiện trong danh sách, chọn được khi tạo biến thể (UC-15) và xuất hiện trong bộ lọc (UC-10)

### AC-9: Sửa tên danh mục thành công
Given: danh mục "Bikini" đang có 3 sản phẩm, chưa sản phẩm nào có phiếu CONFIRMED
When: Nhân viên đổi tên thành "Đồ bơi hai mảnh" và lưu
Then: danh mục được cập nhật tên mới trong cơ sở dữ liệu và danh sách quản trị
And: 3 sản phẩm đang gắn danh mục này tự động hiển thị tên danh mục mới trên storefront

### AC-10: Chặn sửa tên trùng với mục khác cùng loại
Given: có size M và L
When: Nhân viên sửa L thành m
Then: hệ thống không lưu và báo "Tên đã tồn tại"

### AC-11: Sửa tên size giữ nguyên SKU cũ
Given: SP-0001 có biến thể SP-0001-M gắn size M; mọi sản phẩm dùng size này chưa có phiếu CONFIRMED
When: Nhân viên đổi tên M thành Medium
Then: tên hiển thị cập nhật thành Medium qua khóa ngoại, SKU SP-0001-M giữ nguyên

### AC-12: Chặn xóa danh mục đang có sản phẩm
Given: danh mục "Bikini" đang có 3 sản phẩm liên kết
When: Nhân viên xóa danh mục "Bikini"
Then: hệ thống từ chối xóa và báo lỗi "Đang có 3 sản phẩm thuộc danh mục này, không thể xóa"
And: danh mục "Bikini" và 3 sản phẩm liên quan được giữ nguyên trong cơ sở dữ liệu

### AC-13: Chặn xóa bộ sưu tập đang có sản phẩm
Given: bộ sưu tập "Hè 2026" đang gắn với 2 sản phẩm
When: Nhân viên xóa bộ sưu tập "Hè 2026"
Then: hệ thống từ chối xóa và báo lỗi "Đang có 2 sản phẩm gắn bộ sưu tập này, không thể xóa"

### AC-14: Chặn xóa giới tính đang có sản phẩm
Given: giới tính "Nữ" đang gắn với 5 sản phẩm
When: Nhân viên xóa giới tính "Nữ"
Then: hệ thống từ chối xóa và báo lỗi "Đang có 5 sản phẩm thuộc giới tính này, không thể xóa"

### AC-15: Ngừng áp dụng từ 28/11/2026
Kịch bản xóa màu đã bị loại bỏ cùng catalog.color. Kiểm tra xóa size đang dùng tiếp tục theo AC-16; giữ mã AC-15 cho tham chiếu lịch sử.

### AC-16: Chặn xóa size đang có biến thể
Given: size "M" đang được 6 biến thể sử dụng
When: Nhân viên xóa size "M"
Then: hệ thống từ chối xóa và báo lỗi "Đang có 6 biến thể đang sử dụng mục này, không thể xóa"

### AC-17: Xóa mục chưa được sử dụng
Given: bộ sưu tập "Thu 2026" chưa gắn với sản phẩm nào
When: Nhân viên xác nhận xóa "Thu 2026"
Then: bộ sưu tập bị xóa khỏi cơ sở dữ liệu và biến mất khỏi danh sách quản trị

### AC-18: Phân quyền - Chặn Admin truy cập
Given: người dùng đang đăng nhập với vai trò Admin
When: người dùng truy cập trang quản lý danh mục/thuộc tính
Then: hệ thống từ chối truy cập và hiển thị thông báo "Chức năng chỉ dành cho Nhân viên"

### AC-19: Phân quyền - Chặn người dùng chưa đăng nhập hoặc Khách hàng
Given: người dùng chưa đăng nhập hoặc đăng nhập với vai trò Khách hàng
When: người dùng truy cập đường dẫn quản lý danh mục/thuộc tính
Then: hệ thống chuyển hướng người dùng về trang đăng nhập của portal quản trị

### AC-20: Tăng phiên bản catalog làm mới cache storefront khi cập nhật
Given: người dùng đang xem menu danh mục trên storefront từ cache Redis
When: Nhân viên thêm thành công danh mục "Phụ kiện bơi"
Then: cơ sở dữ liệu lưu thành công và hệ thống tăng số phiên bản `catalog_version` trong Redis
And: người dùng tải lại trang storefront sẽ thấy ngay danh mục "Phụ kiện bơi"

### AC-21: Chặn tên Danh mục/Bộ sưu tập vượt quá 255 ký tự
Given: Nhân viên đang thêm mới Danh mục
When: Nhân viên nhập tên danh mục dài 256 ký tự và bấm lưu
Then: hệ thống từ chối lưu vào cơ sở dữ liệu và báo lỗi "Tên vượt quá độ dài cho phép"

### AC-22: Chặn tên Giới tính/Size vượt quá 50 ký tự
Given: Nhân viên đang thêm mới Size
When: Nhân viên nhập tên size dài 51 ký tự và bấm lưu
Then: hệ thống từ chối lưu vào cơ sở dữ liệu và báo lỗi "Tên vượt quá độ dài cho phép"

### AC-23: Chặn xóa khi có liên kết phát sinh đồng thời
Given: danh mục "Phụ kiện" ban đầu chưa có sản phẩm nào
When: Nhân viên bấm xác nhận xóa "Phụ kiện", nhưng ngay trước thời điểm xóa có một sản phẩm mới được tạo gắn vào danh mục này
Then: cơ sở dữ liệu từ chối xóa do vi phạm ràng buộc khóa ngoại
And: hệ thống rollback transaction và hiển thị thông báo lỗi "Đang có 1 sản phẩm thuộc danh mục này, không thể xóa"

### AC-24: Xử lý lỗi Redis sau khi cơ sở dữ liệu đã commit thành công
Given: kết nối Redis gặp sự cố (mất kết nối hoặc timeout)
When: Nhân viên thêm danh mục "Kính bơi" và cơ sở dữ liệu đã commit thành công
Then: hệ thống ghi log cảnh báo lỗi Redis và vẫn trả về thông báo thêm thành công cho Nhân viên
And: dữ liệu "Kính bơi" đã được lưu vĩnh viễn trong cơ sở dữ liệu; storefront sẽ nhận dữ liệu mới khi hết hạn TTL 5 phút của Redis

### AC-25: Khóa đổi tên taxonomy liên quan sản phẩm đã nhập
Given: A và B dùng chung danh mục, giới tính, bộ sưu tập, size M; A có phiếu CONFIRMED dù tồn đã về 0, B chưa nhập
When: Nhân viên yêu cầu đổi tên từng mục dùng chung, gồm M thành Medium
Then: mọi yêu cầu bị chặn theo E5 trong transaction có khóa; tên, liên kết, SKU SP-0001-M giữ nguyên, không tăng catalog_version
And: không sao chép taxonomy hoặc đổi liên kết B để thực hiện một phần; chỉ cần biến thể khác của A đã nhập thì size dùng bởi biến thể chưa nhập của A cũng bị khóa

### AC-26: Mục chưa dùng cho sản phẩm nhập xác nhận vẫn đổi tên được
Given: size XL chỉ dùng bởi sản phẩm có phiếu DRAFT/CANCELLED hoặc chưa có phiếu; tên mới hợp lệ, không trùng
When: Nhân viên đổi XL thành Extra Large
Then: cập nhật theo flow 3a, SKU cũ giữ nguyên; cache xử lý sau commit

### AC-27: Form đổi tên cũ không vượt khóa nhập kho
Given: form đổi tên size M của A mở trước xác nhận; transaction đổi tên đã khóa size và chờ khóa A do transaction xác nhận nhập giữ
When: xác nhận nhập commit CONFIRMED và transaction đổi tên nhận được khóa A
Then: server đọc lại CONFIRMED qua Service inventory, từ chối theo E5; tên M, liên kết và SKU giữ nguyên, không tăng catalog_version

### AC-28: Đổi tên size và tạo biến thể không chờ khóa vòng
Given: A đang INACTIVE, chưa có CONFIRMED; size M chưa có biến thể của A; đồng thời tạo M và đổi tên M thành Medium, không có SKU xung đột
When: chạy độc lập hai thứ tự cấp khóa taxonomy
Then: nếu UC-15 lấy KEY SHARE trên size trước, đổi tên chờ trước khóa A; UC-15 tạo SP-0001-M và commit, sau đó đổi tên, giữ SKU đã cấp
And: nếu đổi tên lấy FOR UPDATE trên size trước, UC-15 chờ trước khóa A; sau đổi tên commit, UC-15 đọc Medium và tạo SP-0001-MEDIUM
And: cả hai request hoàn tất không có vòng chờ taxonomy–sản phẩm; SKU đã cấp không đổi, cache chỉ tăng sau commit ghi thành công

## Dependencies
- **Internal Services:** inventory kiểm tra phiếu CONFIRMED của sản phẩm liên quan qua Service công khai dùng cùng transaction, theo hợp đồng khóa tại Notes UC-14.
- **Upstream UC:** UC-02 Đăng nhập
- **Downstream UC:** UC-09 Xem trang chủ, UC-10 Xem sản phẩm theo danh mục, UC-11 Tìm kiếm sản phẩm, UC-12 Xem chi tiết sản phẩm, UC-14 Quản lý sản phẩm, UC-15 Quản lý biến thể size
- **External Systems:** Redis (cache `catalog_version`)

## Notes
- Đồng bộ ngày 28/11/2026 theo yêu cầu developer: biến thể sản phẩm × size, UNIQUE(product, size), SKU `<mã SP>-<SIZE>`; quyết định này thay thế các quy tắc cũ phụ thuộc màu. Giữ mã AC để bảo toàn tham chiếu.
- Thứ tự khóa chung: UC-14/15 lấy đủ taxonomy `FOR KEY SHARE` (tên bảng rồi UUID tăng dần) trước khóa/ghi sản phẩm; UC-17 sửa/xóa mục lấy `FOR UPDATE` trước sản phẩm. Không luồng nào giữ khóa sản phẩm rồi chờ khóa taxonomy. Luồng chỉ sửa giá/trạng thái/Mô tả và UC-34 không tạo tham chiếu taxonomy, nên không cần lấy khóa taxonomy. Đây là thứ tự thực thi của các khóa hiện có, không thêm khóa toàn bộ Catalog.
- UC-17-Q7 đồng bộ UC-14-Q11 (developer chốt tại Codex 23/11/2026): chỉ sửa Mô tả khi sản phẩm có phiếu CONFIRMED; đổi tên taxonomy không được đi vòng quy tắc này. Q3 giữ SKU bất biến chỉ cho phép đổi tên khi không tác động sản phẩm đã nhập; kiểm tra qua Service inventory và hợp đồng khóa với xác nhận nhập kho tại Notes UC-14. Màn hình khóa nút sửa với mục đã bị ràng buộc, server vẫn kiểm tra lại trong transaction.
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung): Danh mục và thuộc tính sản phẩm công khai được cache ở Redis theo `catalog_version`. Mọi thao tác thêm, sửa, xóa thành công đều commit DB trước rồi mới gửi lệnh tăng `catalog_version` để làm mới cache trên storefront.
- Trình tự xử lý lỗi hạ tầng: SQL commit thành công là nguồn sự thật duy nhất (source of truth). Nếu Redis lỗi sau khi DB đã commit, không rollback DB mà dựa vào TTL 5 phút của Redis để tự khôi phục dữ liệu cache.
- Out of Scope (BR-GIAIDOAN1): Mega menu, danh mục phân cấp nhiều tầng (chỉ dùng danh mục 1 cấp).

### Quyết định đã chốt
- UC-17-Q7 (23/11/2026): theo UC-14-Q11 đã được developer chốt tại Codex, chặn đổi tên bất kỳ loại taxonomy nếu tác động sản phẩm có phiếu CONFIRMED; việc giữ SKU không tạo ngoại lệ. Các quyền đổi tên trước đây chỉ áp dụng khi không có sản phẩm bị khóa.
- Phân loại gồm 4 loại: danh mục, bộ sưu tập, giới tính, size; mỗi loại là một danh sách tên (theo ERD, đã chốt 15/11/2026).
- Thuộc tính sản phẩm gồm giới tính, size (theo ERD, đã chốt 15/11/2026).
- Mỗi sản phẩm thuộc 1 danh mục, 1 giới tính và nhiều bộ sưu tập; biến thể = size (theo ERD, đã chốt 15/11/2026).
- Danh mục một cấp, không có danh mục con (đã chốt 22/11/2026).
- Quy tắc chặn xóa mục đang dùng: Danh mục, Bộ sưu tập, Giới tính bị chặn khi có sản phẩm đang liên kết; Size bị chặn khi có biến thể đang liên kết; thông báo cụ thể số lượng đang sử dụng (đã chốt 22/11/2026, UC-17-Q1).
- Chuẩn hóa tên: tự động trim khoảng trắng thừa đầu/cuối và gom khoảng trắng liên tiếp bên trong; so sánh trùng tên không phân biệt hoa/thường (case-insensitive); độ dài tối đa 255 ký tự với Danh mục/Bộ sưu tập, 50 ký tự với Giới tính/Size (đã chốt 22/11/2026, UC-17-Q2).
- Đổi tên Size chỉ cập nhật tên hiển thị, giữ nguyên mã SKU (`variant_id`) bất biến của các biến thể đã tạo trước đó (đã chốt 22/11/2026, UC-17-Q3).
- Thêm/sửa/xóa taxonomy thành công sẽ tăng `catalog_version` trong Redis để làm mới cache storefront (đã chốt 22/11/2026, UC-17-Q4).
- Phân quyền: Chỉ tài khoản vai trò Nhân viên được truy cập và thao tác; Admin và Khách hàng bị chặn (đã chốt 22/11/2026, UC-17-Q5).
- Kiểm tra toàn vẹn xóa và trùng tên tại thời điểm thực thi trong DB: xử lý race condition khi xóa bằng ràng buộc khóa ngoại RESTRICT; việc kiểm tra trùng tên không phân biệt hoa/thường trên chuỗi đã chuẩn hóa phải được đảm bảo tính nguyên tử khi ghi (không dựa đơn thuần vào ràng buộc varchar UNIQUE case-sensitive của DB để chống trùng đồng thời Bikini/bikini), bảo toàn hành vi E1 nếu có thao tác đồng thời (chốt 22/11/2026).
- Xử lý lỗi Redis sau khi commit DB: ghi log cảnh báo, không rollback DB, vẫn thông báo thành công cho Nhân viên; cache storefront tự làm mới qua cơ chế TTL dự phòng 5 phút (đã chốt 22/11/2026, UC-17-Q6).

### Giả định [GD]
- Không còn câu hỏi mở. UC-17-Q7 đã chốt theo UC-14-Q11: chặn đổi tên mục liên quan sản phẩm có phiếu CONFIRMED (23/11/2026).

## History
- 2026-11-28: đồng bộ mô hình chỉ có size theo schema SQL trên main và yêu cầu developer; phần lịch sử cũ bên dưới được bảo toàn.

- v1 (2026-11-15): initial
- v2 (2026-11-15): theo ERD — phân loại gồm danh mục, bộ sưu tập, giới tính, màu, size; chốt thuộc tính sản phẩm; thêm AC-5, AC-6
- v3 (2026-11-22): chốt toàn bộ các câu hỏi mở UC-17-Q1 → UC-17-Q5 với developer: quy tắc chặn xóa chi tiết theo sản phẩm/biến thể, chuẩn hóa trim và kiểm tra trùng case-insensitive, giữ nguyên SKU biến thể khi đổi tên màu/size, tăng catalog_version làm mới cache Redis, bổ sung luồng và AC phân quyền.
- v4 (2026-11-22): hoàn thiện xử lý lỗi DB/Redis (tách biệt commit DB trước khi tăng Redis version), kiểm tra ràng buộc concurrency tại thời điểm xóa/sửa trong DB; bổ sung AC-21 (256 ký tự), AC-22 (51 ký tự), AC-23 (concurrency delete) và AC-24 (lỗi Redis); mở câu hỏi UC-17-Q6.
- v5 (2026-11-22): chốt câu hỏi UC-17-Q6 với developer — xử lý lỗi Redis sau khi commit DB bằng cảnh báo log và tận dụng TTL 5 phút, gỡ toàn bộ nhãn [GD] trong UC-17.
- v6 (2026-11-22): làm rõ postconditions theo nhánh thành công/lỗi Redis (E4); chuẩn hóa diễn đạt kiểm tra trùng tên case-insensitive nguyên tử khi ghi; cập nhật Status: ready.
- v7 (2026-11-23): ghi nhận review PR #7 mục 3 và mở UC-17-Q7 phụ thuộc UC-14-Q11 về khóa thuộc tính sản phẩm đã nhập kho; chuyển draft chờ developer xác nhận phạm vi.
- v8 (2026-11-23): chốt UC-17-Q7 theo UC-14-Q11: chặn đổi tên taxonomy tác động sản phẩm có phiếu CONFIRMED, kiểm tra toàn sản phẩm qua Service inventory trong transaction có khóa; thêm E5/AC-25..27, giới hạn fixture AC-9/11 trước nhập, khôi phục ready.
- v9 (2026-11-23): xử lý vòng chờ taxonomy–sản phẩm cùng UC-14/15; sửa/xóa lấy taxonomy FOR UPDATE trước sản phẩm, tạo/đặt tham chiếu lấy KEY SHARE trước sản phẩm; thêm AC-28 kiểm chứng cả hai thứ tự đổi tên/tạo biến thể và bảo toàn SKU cũ.
