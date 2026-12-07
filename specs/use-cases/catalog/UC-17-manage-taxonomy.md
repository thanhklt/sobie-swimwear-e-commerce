# UC-17: Quản lý danh mục và bộ sưu tập

## Metadata
- **ID:** UC-17
- **Module:** catalog
- **Liên quan tới BR:** BR-002
- **Status:** draft

## Actor
Nhân viên

## Trigger
Nhân viên mở mục Danh mục hoặc Bộ sưu tập (nằm ngay dưới mục Sản phẩm, nhóm "Bán hàng") trên sidebar của portal nhân viên.

## Preconditions
- Nhân viên đã đăng nhập vào portal quản trị với vai trò Nhân viên (UC-02).

## Main Flow
1. Nhân viên chọn loại cần quản lý: Danh mục hoặc Bộ sưu tập.
2. Hai tab hiển thị danh sách mục ở khung trái và sản phẩm của mục đang chọn ở khung phải (luồng 2c). Tổng số sản phẩm liên kết tính cả Đang bán và Ngừng bán. Tab Bộ sưu tập hiển thị khối "Hiển thị trên trang chủ (n/5)" ở trên cùng, trước danh sách hai khung. Dòng bộ sưu tập có ảnh banner thu nhỏ và nhãn "Trang chủ #n" nếu bộ đang hiển thị ở vị trí n.
3. Nhân viên chọn thêm mới và nhập tên mục.
   - Hai tab có nút "Thêm danh mục" hoặc "Thêm bộ sưu tập" mở popup: ô tên ở trên, bên dưới là danh sách sản phẩm để tick chọn, có tìm theo tên/mã sản phẩm và lọc theo danh mục hiện tại. Danh sách gồm cả Đang bán và Ngừng bán; lựa chọn được giữ khi thay đổi bộ lọc. Có thể không chọn sản phẩm để tạo mục rỗng như trước.
   - Bộ lọc "Bộ sưu tập" chỉ hiển thị các sản phẩm thuộc bộ đã chọn, kết hợp với từ khóa và bộ lọc danh mục hiện tại. Mặc định "Tất cả bộ sưu tập". Nhân viên tự tick từng sản phẩm; đổi bộ lọc không tự tick hay bỏ tick sản phẩm. Bộ rỗng hiển thị "Không tìm thấy sản phẩm phù hợp." Khi lưu, gắn tất cả sản phẩm đang được tick, kể cả sản phẩm đang bị bộ lọc ẩn.
   - Hai bộ lọc có lựa chọn "Chưa thuộc danh mục nào" và "Chưa thuộc bộ sưu tập nào". Chọn cả hai chỉ hiện sản phẩm không có liên kết với cả hai loại; có thể kết hợp với từ khóa. "Tất cả" vẫn bao gồm cả sản phẩm đã được gắn và chưa được gắn.
   - Khi thêm bộ sưu tập, popup có thêm tệp "Ảnh banner" bắt buộc và "Mô tả banner" tùy chọn, tối đa 300 ký tự, trong biểu mẫu multipart.
4. Hệ thống chuẩn hóa tên (cắt khoảng trắng đầu/cuối - trim, gom nhiều khoảng trắng liên tiếp bên trong thành một khoảng trắng đơn) và kiểm tra dữ liệu:
   - Tên không được để trống (xem E1).
   - Độ dài tên tối đa 255 ký tự (xem E1).
   - Nếu thiếu ảnh khi tạo bộ sưu tập, báo "Vui lòng chọn ảnh banner" tại ô ảnh và giữ tên đã nhập.
   - Ảnh banner tối đa 5 MB, được nhận diện JPEG, PNG hoặc WebP bằng chữ ký tệp. Ảnh hợp lệ được lưu với tên UUID do hệ thống sinh.
   - Tên không trùng lặp (so sánh không phân biệt hoa/thường - case-insensitive) với các mục đã có trong cùng loại (xem E1).
5. Hệ thống lưu bản ghi mới vào cơ sở dữ liệu PostgreSQL trong một transaction:
   - Khi tạo danh mục hoặc bộ sưu tập, kiểm tra mọi sản phẩm đã chọn còn tồn tại, tạo mục và ghi các liên kết `catalog.product_category` hoặc `catalog.product_collection` trong cùng transaction. Khóa sản phẩm trùng trong request chỉ tạo một liên kết. Nếu một sản phẩm không còn tồn tại hoặc ghi liên kết thất bại, rollback toàn bộ, không tạo mục hay liên kết nào và không gửi `DEL`; ảnh banner mới cũng được dọn khi tạo bộ sưu tập thất bại.
   - Việc kiểm tra trùng tên trên chuỗi đã chuẩn hóa (không phân biệt hoa/thường) phải được đảm bảo nguyên tử khi ghi (kể cả khi có thao tác đồng thời tạo mục cùng tên). Nếu trùng tên hoặc lỗi kết nối, transaction rollback, hệ thống dừng xử lý, không gửi `DEL`, chuyển sang E1 hoặc báo lỗi hệ thống.
   - Sau khi cơ sở dữ liệu commit thành công: hệ thống xóa hai key `catalog:taxa` và `catalog:products` bằng `DEL` để làm mới cache storefront. Nếu Redis gặp sự cố, hệ thống xử lý theo E4.
6. Hệ thống báo thêm thành công. Với Danh mục, hệ thống chuyển về trang hai khung với khóa danh mục vừa tạo và giữ các điều kiện lọc của hai khung. Với Bộ sưu tập, hệ thống mở bộ vừa tạo, tính lại trang trái để bộ xuất hiện trong danh sách đang xem và nới điều kiện lọc trái nếu chúng ẩn bộ mới. Khung sản phẩm về trang 1 và giữ từ khóa, trạng thái.
   - Bảng sản phẩm của mục đã có các sản phẩm tick trong popup. Khi biểu mẫu không hợp lệ, popup tự mở lại với thông báo lỗi, giữ tên, mô tả banner và các sản phẩm đã chọn còn tồn tại. Trình duyệt không giữ tệp banner sau khi tải lại biểu mẫu nên cần chọn lại ảnh; popup có hướng dẫn. Đóng bằng Hủy hoặc Escape không ghi dữ liệu.

## Alternative Flows
- **2a. Tìm theo tên:**
  1. Tại danh sách của loại đang chọn, Nhân viên nhập từ khóa vào ô "Tìm theo tên" và bấm Tìm kiếm.
  2. Hệ thống chuẩn hóa từ khóa như bước 4 và chỉ hiển thị các mục có tên chứa từ khóa, không phân biệt hoa/thường. [GD-2] Từ khóa rỗng hiển thị toàn bộ danh sách.
  3. Không có mục nào khớp: hệ thống hiển thị "Không tìm thấy mục phù hợp" và nút Bỏ lọc.
  4. Ô tìm kiếm chỉ lọc bảng danh sách; khối "Hiển thị trên trang chủ" của tab Bộ sưu tập vẫn hiện đủ. [GD-3]
  5. Nhân viên có thể kết hợp từ khóa với ô "Sắp xếp": "Tên A–Z", "Tên Z–A", "Số sản phẩm tăng dần", "Số sản phẩm giảm dần". Khi đổi cách sắp xếp, danh sách tự cập nhật theo từ khóa hiện có, không cần bấm Tìm kiếm. Cả hai tab mặc định "Số sản phẩm giảm dần". So sánh tên theo cùng quy tắc không phân biệt dấu và hoa/thường của danh sách sản phẩm.
  6. Số sản phẩm là tổng số sản phẩm liên kết với từng mục, bao gồm cả Đang bán và Ngừng bán. Khi bằng số lượng, sắp theo tên A–Z rồi theo khóa tăng dần. Sắp xếp chỉ tác động bảng danh sách, không thay đổi vị trí Bộ sưu tập trên trang chủ. Tìm kiếm hoặc lưu đổi tên giữ lựa chọn sắp xếp hiện tại.
  7. Hai tab có bộ lọc "Tất cả", "Có sản phẩm" và "Danh mục trống" hoặc "Bộ sưu tập trống", kết hợp với từ khóa và sắp xếp. Bộ sưu tập có thêm bộ lọc "Trang chủ" với "Mọi vị trí", "Đang hiển thị" và "Chưa hiển thị". Khi có từ khóa, bộ lọc hoặc sắp xếp khác mặc định, hiển thị nút "Bỏ lọc". Nút này khôi phục mặc định của khung trái. Bộ sưu tập lọc và sắp xếp trước khi lấy 7 bộ mỗi trang [GD-8]. Chân khung hiển thị khoảng kết quả đang xem, tổng số bộ sau lọc và phân trang.

- **2b. Sắp xếp bộ sưu tập trên trang chủ:**
  1. Nhân viên kéo để sắp xếp, chèn bộ chưa chọn vào vị trí thả khi có chỗ hoặc thả lên bộ đang hiển thị để hoán đổi khi đủ 5. Có thể dùng các nút Lên, Xuống, Gỡ, Thêm bằng bàn phím. Khi đủ 5, nút Thêm bị khóa và hiển thị gợi ý kéo thả để thay thế.
  2. Hệ thống nhắc khi có thay đổi chưa lưu. Nhân viên bấm "Lưu thứ tự trang chủ" để gửi toàn bộ danh sách (0–5 bộ).
  3. Trong một transaction, khóa các bộ liên quan bằng `FOR UPDATE`, kiểm tra mọi khóa tồn tại, xóa vị trí hiện có rồi gán lại các vị trí liền nhau từ 1. Danh sách rỗng xóa mọi vị trí. Khóa sai, trùng hoặc quá 5 bị từ chối, danh sách đã lưu được giữ nguyên.
  4. Sau commit, làm mới cache storefront và chuyển về tab Bộ sưu tập với thông báo thành công. Lượt tải lại giữ tham số của hai khung, áp dụng các bộ lọc lên dữ liệu mới và cập nhật nhãn "Trang chủ #n". Khi lưu thất bại, chuyển về cùng trạng thái với thông báo lỗi. Khi xóa một bộ sưu tập đang hiển thị, vị trí của bộ đó được giải phóng và các bộ còn lại giữ nguyên số vị trí đã lưu (luồng 3c).

- **2c. Xem sản phẩm của một mục:**
  1. Nhân viên bấm tên danh mục hoặc bộ sưu tập để mở sản phẩm ở khung phải. Nếu chưa chọn hoặc mục đã chọn không còn trong kết quả lọc, hệ thống chọn danh mục đầu tiên của danh sách [GD-6] hoặc bộ sưu tập đầu tiên của trang trái hiện tại [GD-8]. Nếu bộ đang chọn vẫn khớp bộ lọc sau khi thứ tự thay đổi, khung trái hiển thị trang có bộ đó. Khi Nhân viên bấm chuyển trang trái, hệ thống mở bộ đầu tiên của trang vừa chọn.
  2. Khung phải hiển thị tên và tổng số thành viên của mục, kể cả khi đang lọc sản phẩm. Bộ sưu tập đang hiển thị có nhãn "Trang chủ #n" cạnh tên. Nhân viên tìm theo tên hoặc mã `SP-xxxx` và lọc "Tất cả", "Đang bán" hoặc "Ngừng bán". Bảng gồm checkbox, mã, tên, giá bán theo quy tắc trang Sản phẩm, trạng thái và liên kết "Chi tiết →" tới màn hình sửa sản phẩm của Nhân viên. Chân bảng hiển thị khoảng kết quả đang xem, tổng sau lọc và điều khiển phân trang.
  3. Khung phải mặc định "Tất cả" và hiển thị 10 sản phẩm mỗi trang [GD-7] [GD-8]. Đổi mục đang chọn hoặc đổi bộ lọc sản phẩm đưa khung phải về trang 1. Hai khung giữ điều kiện lọc độc lập.
  4. Khi danh sách trái rỗng, khung phải hướng dẫn chọn mục. Khung trái phân biệt chưa có mục và không tìm được mục phù hợp. Với mục đã chọn, khung phải phân biệt chưa có thành viên và bộ lọc sản phẩm không có kết quả. Trên màn hình hẹp, khung trái nằm phía trên khung sản phẩm.
  5. Liên kết chi tiết cũ chuyển hướng 303 về trang hai khung theo khóa mục trên đường dẫn, chuyển `q` cũ sang `product_q` và giữ `page`.

- **2d. Thêm sản phẩm vào mục:**
  1. Nhân viên bấm "+ Chọn sản phẩm" ở khung sản phẩm. Hệ thống mở ngăn chọn, liệt kê các sản phẩm chưa thuộc mục này (cả Đang bán và Ngừng bán), kể cả sản phẩm đã thuộc mục khác. Có thể tìm theo tên hoặc mã `SP-xxxx` và lọc theo danh mục. Mỗi dòng ghi các danh mục sản phẩm đang thuộc, hoặc "Chưa thuộc danh mục nào".
  2. Nhân viên chọn một hoặc nhiều sản phẩm rồi bấm "Thêm n sản phẩm".
  3. Trong một transaction, hệ thống khóa dòng mục bằng `FOR KEY SHARE` (kiểm tra mục còn tồn tại), kiểm tra mọi sản phẩm còn tồn tại rồi ghi liên kết vào `catalog.product_category` hoặc `catalog.product_collection`. Liên kết đã có thì bỏ qua, không báo lỗi.
  4. Việc thêm không phụ thuộc phiếu nhập: sản phẩm đã có phiếu `CONFIRMED` vẫn thêm được. Các liên kết ở mục khác được giữ nguyên.
  5. Sau commit, xóa `catalog:taxa` và `catalog:products` (lỗi Redis xử lý theo E4). Hệ thống báo "Đã thêm n sản phẩm vào …" và quay về trang hai khung với mục đang thao tác cùng các điều kiện lọc. Hệ thống cập nhật số lượng, thứ tự và phân trang theo dữ liệu mới, đồng thời áp dụng luồng 2c nếu mục không còn khớp bộ lọc.

- **2e. Gỡ sản phẩm khỏi mục:**
  1. Trong khung sản phẩm, Nhân viên tick từng dòng hoặc dùng checkbox đầu bảng để chọn cả trang đang xem. Thanh thao tác hiển thị số đã chọn, "Bỏ chọn" và "Gỡ khỏi danh mục" hoặc "Gỡ khỏi bộ sưu tập". Nhân viên bấm gỡ rồi xác nhận. Đổi trang, đổi mục hoặc đổi bộ lọc sản phẩm xóa lựa chọn cũ.
  2. Trong một transaction, hệ thống xóa các liên kết tương ứng. Sản phẩm không bị xóa và vẫn thuộc các mục khác. Sản phẩm có thể còn 0 danh mục: vẫn bán và tìm được, chỉ không hiện ở trang danh mục nào.
  3. Việc gỡ không phụ thuộc phiếu nhập và không phụ thuộc trạng thái sản phẩm.
  4. Sau commit, xóa `catalog:taxa` và `catalog:products` (lỗi Redis xử lý theo E4), báo "Đã gỡ n sản phẩm khỏi …". Trang hai khung giữ các bộ lọc, cập nhật số lượng và thứ tự, rồi hiển thị trang sản phẩm cuối còn hợp lệ nếu trang đã xem vượt số trang mới. Nếu mục vừa gỡ không còn khớp bộ lọc, áp dụng luồng 2c.

- **3a. Sửa mục:**
  1. Nhân viên mở menu ⋯ và chọn "Đổi tên" cho Danh mục hoặc "Sửa bộ sưu tập" cho Bộ sưu tập, rồi nhập tên mới.
  2. Hệ thống chuẩn hóa và kiểm tra tên mới như bước 4 của Main Flow (không trống, tối đa 255 ký tự, không trùng với mục khác cùng loại).
  3. Với Bộ sưu tập, biểu mẫu multipart cho phép đổi tên, thay ảnh JPEG, PNG hoặc WebP tối đa 5 MB và sửa mô tả tối đa 300 ký tự. Giữ ảnh cũ khi không chọn tệp mới. Ảnh mới được ghi trước khi lưu DB và được dọn nếu lưu thất bại. Ảnh cũ trong thư mục banner chỉ được dọn sau khi DB commit nếu không còn bộ sưu tập tham chiếu.
  4. Đổi tên Danh mục và Bộ sưu tập không kiểm tra sản phẩm đang liên kết hay phiếu nhập: mục đang có sản phẩm, kể cả sản phẩm đã nhập kho, vẫn đổi tên được. Liên kết sản phẩm được giữ nguyên.
  5. Hệ thống khóa dòng mục `FOR UPDATE` rồi cập nhật. Kiểm tra trùng tên không phân biệt hoa/thường trên chuỗi đã chuẩn hóa được đảm bảo nguyên tử khi ghi; nếu cập nhật thất bại (kể cả do thao tác đồng thời dẫn đến trùng tên): transaction rollback, dừng xử lý, chuyển sang E1 hoặc báo lỗi hệ thống.
  6. Sau khi cơ sở dữ liệu commit thành công, hệ thống xóa `catalog:taxa` và `catalog:products` bằng `DEL` (nếu Redis lỗi, xem E4), báo sửa thành công và cập nhật lại danh sách. URL chuyển hướng giữ khóa mục vừa sửa và điều kiện lọc hai khung. Nếu tên mới không còn thỏa bộ lọc, áp dụng luồng 2c.

- **3b. Xóa danh mục:**
  1. Nhân viên chọn "Xóa danh mục" trong menu ⋯. Hộp xác nhận hiển thị tên danh mục và giải thích rằng các sản phẩm vẫn tồn tại sau khi xóa.
  2. Khi Nhân viên xác nhận, hệ thống khóa danh mục bằng `FOR UPDATE` và xóa cứng bản ghi trong một transaction. Khóa ngoại `ON DELETE CASCADE` dọn các liên kết của danh mục trong `catalog.product_category`. Sản phẩm, biến thể, tồn kho, phiếu nhập và liên kết ở các mục khác được giữ nguyên.
  3. Nếu yêu cầu thêm sản phẩm lấy khóa `FOR KEY SHARE` và commit trước, thao tác xóa dọn cả liên kết vừa tạo. Nếu thao tác xóa commit trước, yêu cầu thêm xử lý theo E5.
  4. Sau commit, hệ thống xóa `catalog:taxa` và `catalog:products` (lỗi Redis xử lý theo E4), báo xóa thành công và hiển thị lại trang hai khung theo bộ lọc hiện tại. Hệ thống bỏ khóa danh mục đã xóa khỏi URL chuyển hướng và áp dụng quy tắc chọn danh mục ở luồng 2c.
- **3c. Xóa bộ sưu tập:**
  1. Nhân viên chọn "Xóa bộ sưu tập" trong menu ⋯ và xác nhận. Hộp xác nhận nêu tên bộ và giải thích rằng các sản phẩm vẫn tồn tại sau khi xóa.
  2. Hệ thống khóa bộ sưu tập bằng `FOR UPDATE` và xóa cứng bản ghi trong một transaction. Khóa ngoại `ON DELETE CASCADE` dọn các liên kết của bộ trong `catalog.product_collection`. Sản phẩm, biến thể, tồn kho, chứng từ và liên kết danh mục hoặc bộ khác được giữ nguyên.
  3. Nếu yêu cầu thêm sản phẩm lấy khóa `FOR KEY SHARE` và commit trước, thao tác xóa dọn cả liên kết vừa tạo. Nếu thao tác xóa commit trước, yêu cầu thêm xử lý theo E5. Xóa bộ đang hiển thị trên trang chủ giải phóng vị trí của bộ và giảm số vị trí đã dùng. Các bộ còn lại giữ nguyên số vị trí đã lưu.
  4. Sau commit, hệ thống xóa `catalog:taxa` và `catalog:products` (lỗi Redis xử lý theo E4) và dọn banner do ứng dụng quản lý nếu hết tham chiếu. Hệ thống báo xóa thành công, tải lại hai khung theo bộ lọc hiện tại và chọn mục còn phù hợp theo luồng 2c.
- **1a. Người dùng không có quyền truy cập:** xem E3.

## Exceptions
- **E1. Tên không hợp lệ (trống, vượt quá độ dài hoặc trùng tên):**
  - Tên để trống sau khi chuẩn hóa: hệ thống báo lỗi "Tên không được để trống".
  - Tên từ 256 ký tự trở lên: hệ thống báo lỗi "Tên vượt quá độ dài cho phép".
  - Tên trùng (so sánh không phân biệt hoa/thường trên chuỗi đã chuẩn hóa, được đảm bảo nguyên tử khi ghi kể cả khi có thao tác đồng thời): hệ thống không lưu và báo lỗi "Tên đã tồn tại".
  - Cơ sở dữ liệu không lưu thay đổi; hệ thống giữ nguyên dữ liệu đang nhập để Nhân viên chỉnh sửa.
- **E3. Sai vai trò hoặc chưa đăng nhập:**
  - Người dùng có vai trò Admin truy cập chức năng: hệ thống từ chối truy cập và báo "Chức năng chỉ dành cho Nhân viên" (HTTP 403).
  - Người dùng chưa đăng nhập hoặc có vai trò Khách hàng: hệ thống chuyển hướng về trang đăng nhập của portal quản trị (UC-02).
- **E4. Lỗi kết nối Redis khi làm mới cache:**
  - Cơ sở dữ liệu đã commit thành công nhưng việc xóa hai key `catalog:taxa` và `catalog:products` bằng `DEL` thất bại (mất kết nối hoặc timeout): hệ thống ghi log cảnh báo (warning log), không rollback cơ sở dữ liệu, vẫn trả về thông báo thành công cho Nhân viên. Dữ liệu cache cũ trên storefront sẽ tự động làm mới khi hết hạn TTL dự phòng 1 giờ hoặc ở lần cập nhật catalog thành công tiếp theo.
- **E5. Mục hoặc sản phẩm không còn tồn tại khi thêm/gỡ:**
  - Mục đã bị xóa bởi request khác: rollback và báo "Không tìm thấy danh mục" hoặc "Không tìm thấy bộ sưu tập". Với Danh mục, chuyển về danh sách, giữ điều kiện lọc hai khung, bỏ khóa đã xóa và đưa khung sản phẩm về trang 1. Với Bộ sưu tập, trả HTTP 404, hiển thị hai khung với cùng bộ lọc và chọn bộ còn phù hợp theo luồng 2c.
  - Có sản phẩm được chọn đã bị xóa: rollback toàn bộ request, không ghi liên kết nào, báo "Có sản phẩm không còn tồn tại, vui lòng tải lại danh sách". [GD-4]

## Postconditions
- Danh mục hoặc Bộ sưu tập được tạo, đổi tên/sửa banner hoặc xóa cứng khỏi PostgreSQL; liên kết sản phẩm ↔ mục được thêm hoặc gỡ.
- Một sản phẩm thuộc 0..N danh mục và 0..N bộ sưu tập.
- Sản phẩm Đang bán còn thuộc danh mục khác tiếp tục xuất hiện ở danh mục đó nếu đáp ứng điều kiện storefront (UC-10). Sản phẩm Đang bán vừa mất danh mục cuối vẫn có thể xuất hiện trong tìm kiếm chung theo các điều kiện thông thường (UC-11).
- Bộ sưu tập đã xóa biến mất khỏi trang chủ (UC-09). Sản phẩm hợp lệ vẫn xuất hiện ở các mục còn liên kết và trong kết quả tìm kiếm chung.
- Khi cập nhật Redis thành công: hai key bị xóa. Lượt tải tiếp theo đọc lại dữ liệu cho menu, bộ lọc, banner và danh sách sản phẩm.
- Khi Redis gặp sự cố: xử lý theo E4.
- Dữ liệu mới/cập nhật hiển thị ngay trên storefront (UC-09, UC-10, UC-11) và trong bộ lọc danh mục của danh sách sản phẩm portal (UC-14) và tồn kho (UC-39).

## Acceptance Criteria

### AC-1: Thêm danh mục thành công
Given: chưa có danh mục "Đồ bơi liền thân"
When: Nhân viên nhập "Đồ bơi liền thân" và bấm lưu
Then: danh mục được lưu thành công vào cơ sở dữ liệu, trang quản trị chuyển về hai khung với khóa danh mục vừa tạo và danh mục xuất hiện trong menu storefront

### AC-2: Chặn thêm trùng tên (không phân biệt hoa/thường)
Given: đã có danh mục "Bikini"
When: Nhân viên thêm danh mục "bikini" (chữ thường)
Then: hệ thống không lưu vào cơ sở dữ liệu và báo lỗi "Tên đã tồn tại"

### AC-3: Chuẩn hóa khoảng trắng đầu/cuối và gom khoảng trắng nội bộ
Given: chưa có bộ sưu tập "Hè 2026"
When: Nhân viên nhập tên "  Hè     2026   " (có khoảng trắng thừa ở đầu, cuối và giữa), chọn ảnh hợp lệ và bấm lưu
Then: bộ sưu tập được lưu vào cơ sở dữ liệu với tên chuẩn hóa chính xác là "Hè 2026"

### AC-4: Chặn tên để trống
Given: Nhân viên đang thêm mới Danh mục
When: Nhân viên để trống ô tên (hoặc chỉ nhập khoảng trắng) và bấm lưu
Then: hệ thống không lưu vào cơ sở dữ liệu và báo lỗi "Tên không được để trống"

### AC-5: Thêm bộ sưu tập thành công
Given: Nhân viên đang ở mục Bộ sưu tập
When: Nhân viên thêm bộ sưu tập "Hè 2026" với ảnh banner hợp lệ
Then: hệ thống chuyển về trang hai khung, mở "Hè 2026" và hiển thị bộ này trong trang trái

### AC-6: (bỏ: không còn thuộc tính màu)

### AC-7: (bỏ: không còn quản lý Giới tính, 06/12/2026)

### AC-8: (bỏ: không còn quản lý Size, 06/12/2026)

### AC-9: Sửa tên danh mục thành công
Given: danh mục "Bikini" đang có 3 sản phẩm, trong đó 1 sản phẩm đã có phiếu nhập CONFIRMED
When: Nhân viên đổi tên thành "Đồ bơi hai mảnh" và lưu
Then: danh mục được cập nhật tên mới trong cơ sở dữ liệu và danh sách quản trị
And: 3 sản phẩm vẫn thuộc danh mục này và hiển thị tên danh mục mới trên storefront

### AC-10: Chặn sửa tên trùng với mục khác cùng loại
Given: đã có danh mục "Bikini" và "Phụ kiện"
When: Nhân viên sửa danh mục "Phụ kiện" thành "bikini"
Then: hệ thống không lưu vào cơ sở dữ liệu và báo lỗi "Tên đã tồn tại"

### AC-11: (bỏ: không còn quản lý Size, 06/12/2026)

### AC-12: Xóa danh mục đang có sản phẩm
Given: danh mục "Bikini" có sản phẩm Đang bán thuộc hai danh mục, có biến thể và phiếu nhập CONFIRMED, và có sản phẩm Đang bán khác chỉ thuộc "Bikini"
When: Nhân viên chọn xóa, thấy hộp xác nhận nêu tên "Bikini" và cho biết sản phẩm vẫn tồn tại, rồi xác nhận
Then: hệ thống xóa danh mục và tất cả liên kết của nó, giữ sản phẩm, biến thể, tồn kho, phiếu nhập và mọi liên kết ở các mục khác
And: sau commit hệ thống xóa `catalog:taxa` và `catalog:products`, báo thành công và tải lại trang hai khung với cùng điều kiện lọc, chọn mục đầu tiên còn phù hợp hoặc hiển thị danh sách rỗng
And: sản phẩm hợp lệ tiếp tục xuất hiện trong các danh mục còn liên kết, sản phẩm hợp lệ vừa mất danh mục cuối vẫn tìm được qua tìm kiếm chung, và liên kết storefront cũ tới "Bikini" áp dụng UC-10 E1

### AC-13: Xóa bộ sưu tập đang có sản phẩm
Given: bộ sưu tập "Hè 2026" có sản phẩm Đang bán thuộc cả bộ khác và một danh mục, có biến thể, tồn kho và phiếu nhập CONFIRMED
When: Nhân viên chọn xóa, thấy hộp xác nhận nêu tên "Hè 2026" và cho biết sản phẩm vẫn tồn tại, rồi xác nhận
Then: hệ thống xóa bộ sưu tập và tất cả liên kết của nó, giữ sản phẩm, biến thể, tồn kho, phiếu nhập và mọi liên kết ở các mục khác
And: sau commit hệ thống xóa `catalog:taxa` và `catalog:products`, báo thành công và tải lại hai khung theo bộ lọc hiện tại
And: sản phẩm hợp lệ tiếp tục xuất hiện ở nhóm còn liên kết và trong tìm kiếm chung

### AC-14: (bỏ: không còn quản lý Giới tính, 06/12/2026)

### AC-15: (bỏ: không còn thuộc tính màu)

### AC-16: (bỏ: không còn quản lý Size, 06/12/2026)

### AC-17: Xóa mục chưa được sử dụng
Given: bộ sưu tập "Thu 2026" chưa gắn với sản phẩm nào
When: Nhân viên xác nhận xóa "Thu 2026"
Then: bộ sưu tập bị xóa khỏi cơ sở dữ liệu và biến mất khỏi danh sách quản trị

### AC-18: Phân quyền - Chặn Admin truy cập
Given: người dùng đang đăng nhập với vai trò Admin
When: người dùng truy cập trang quản lý danh mục hoặc bộ sưu tập
Then: hệ thống từ chối truy cập và hiển thị thông báo "Chức năng chỉ dành cho Nhân viên"

### AC-19: Phân quyền - Chặn người dùng chưa đăng nhập hoặc Khách hàng
Given: người dùng chưa đăng nhập hoặc đăng nhập với vai trò Khách hàng
When: người dùng truy cập đường dẫn quản lý danh mục hoặc bộ sưu tập
Then: hệ thống chuyển hướng người dùng về trang đăng nhập của portal quản trị

### AC-20: Xóa cache storefront sau commit cập nhật phân loại
Given: người dùng đang xem menu danh mục trên storefront từ cache Redis
When: Nhân viên thêm thành công danh mục "Phụ kiện bơi"
Then: cơ sở dữ liệu lưu thành công và hệ thống gửi `DEL catalog:taxa catalog:products` sau commit
And: người dùng tải lại trang storefront sẽ thấy ngay danh mục "Phụ kiện bơi"

### AC-21: Chặn tên Danh mục/Bộ sưu tập vượt quá 255 ký tự
Given: Nhân viên đang thêm mới Danh mục
When: Nhân viên nhập tên danh mục dài 256 ký tự và bấm lưu
Then: hệ thống từ chối lưu vào cơ sở dữ liệu và báo lỗi "Tên vượt quá độ dài cho phép"

### AC-22: (bỏ: không còn quản lý Giới tính/Size, 06/12/2026)

### AC-23: Thêm sản phẩm đồng thời với xóa danh mục hoặc bộ sưu tập
Given: hai yêu cầu đồng thời thêm sản phẩm vào và xóa cùng một danh mục hoặc bộ sưu tập
When: yêu cầu thêm giữ khóa `FOR KEY SHARE` và commit trước yêu cầu xóa
Then: yêu cầu thêm thành công, sau đó yêu cầu xóa thành công và CASCADE dọn cả liên kết vừa tạo
When: yêu cầu xóa giữ khóa `FOR UPDATE` và commit trước yêu cầu thêm
Then: yêu cầu xóa thành công, yêu cầu thêm rollback và báo "Không tìm thấy danh mục" hoặc "Không tìm thấy bộ sưu tập" (lỗi nghiệp vụ 404), không ghi liên kết
And: với cả hai loại mục và cả hai thứ tự commit, sản phẩm và các liên kết ở mục khác vẫn còn, mọi liên kết tới mục đã xóa đều được dọn

### AC-24: Xử lý lỗi Redis sau khi cơ sở dữ liệu đã commit thành công
Given: kết nối Redis gặp sự cố (mất kết nối hoặc timeout)
When: Nhân viên thêm danh mục "Kính bơi" và cơ sở dữ liệu đã commit thành công
Then: hệ thống ghi log cảnh báo lỗi Redis và vẫn trả về thông báo thêm thành công cho Nhân viên
And: dữ liệu "Kính bơi" đã được lưu vĩnh viễn trong cơ sở dữ liệu; storefront sẽ nhận dữ liệu mới khi hết hạn TTL 1 giờ của Redis

### AC-25: (bỏ: đổi tên danh mục không còn bị chặn theo phiếu nhập, 06/12/2026)

### AC-26: (bỏ: không còn quản lý Size, 06/12/2026)

### AC-27: (bỏ: đổi tên không còn kiểm tra phiếu nhập, 06/12/2026)

### AC-28: (bỏ: không còn quản lý Size, 06/12/2026)

### AC-29: Tạo, thay và giữ ảnh banner bộ sưu tập
Given: Nhân viên mở tab Bộ sưu tập
When: tạo bộ với ảnh JPEG, PNG hoặc WebP tối đa 5 MB và mô tả hợp lệ, thay ảnh rồi lưu lại mà không chọn tệp mới
Then: danh sách hiển thị ảnh xem trước, ảnh cũ hết tham chiếu được dọn sau commit và lần lưu không chọn tệp giữ ảnh hiện có
And: tệp sai chữ ký hoặc lớn hơn 5 MB bị từ chối, dữ liệu đã lưu được giữ nguyên
And: khi xóa bộ sưu tập, banner do ứng dụng quản lý vẫn được giữ nếu còn bộ khác tham chiếu, và được dọn sau commit khi hết tham chiếu

### AC-30: Đổi tên bộ sưu tập đang được sử dụng
Given: một bộ sưu tập có sản phẩm đã có biến thể
When: Nhân viên đổi sang tên hợp lệ chưa dùng
Then: tên được cập nhật và liên kết sản phẩm được giữ nguyên

### AC-31: Chặn thêm bộ sưu tập thiếu ảnh banner
Given: Nhân viên nhập tên mới và chưa chọn ảnh banner
When: gửi form thêm bộ sưu tập
Then: không tạo bộ sưu tập, hiện lỗi "Vui lòng chọn ảnh banner" tại ô ảnh và giữ tên đã nhập

### AC-32: Lưu danh sách và thứ tự bộ sưu tập trên trang chủ
Given: có bộ sưu tập đang hiển thị và các bộ khác có thể chọn
When: Nhân viên lưu thứ tự mới hoặc lưu danh sách rỗng
Then: chỉ các bộ được gửi có vị trí liền nhau từ 1 theo thứ tự gửi. Các bộ còn lại có vị trí NULL. Hệ thống xóa `catalog:taxa` và `catalog:products` sau commit

### AC-33: Từ chối danh sách trang chủ không hợp lệ
Given: thứ tự trang chủ đã được lưu
When: Nhân viên gửi hơn 5 bộ, khóa trùng hoặc khóa không tồn tại
Then: hiển thị thông báo lỗi, giữ nguyên thứ tự đã lưu và không xóa cache

### AC-34: Hoán đổi bộ sưu tập khi đủ 5
Given: đã chọn 5 bộ, còn một bộ khác
When: Nhân viên thả bộ khác lên một bộ đang hiển thị rồi lưu
Then: bộ mới thay đúng vị trí thả, bộ bị thay trở về danh sách khác, các vị trí còn lại không đổi

### AC-35: Tìm danh mục theo tên
Given: có các danh mục "Swim Nam", "Swim Nữ", "Wetsuit Nam"
When: Nhân viên tìm "  swim  " ở tab Danh mục
Then: danh sách chỉ hiển thị "Swim Nam" và "Swim Nữ"
And: tìm "kính lặn" khi không có mục nào khớp thì hiển thị "Không tìm thấy mục phù hợp"

### AC-36: Tìm bộ sưu tập theo tên
Given: có các bộ sưu tập "So Hot", "Seaside Holidays", "Hè 2026"
When: Nhân viên tìm "hot" ở tab Bộ sưu tập
Then: bảng danh sách chỉ hiển thị "So Hot"
And: khối "Hiển thị trên trang chủ" vẫn hiển thị đủ các bộ đã chọn

### AC-37: Thêm nhiều sản phẩm vào danh mục, sản phẩm giữ danh mục cũ
Given: danh mục "Kính bơi" vừa tạo; SP-0041 và SP-0042 đang thuộc danh mục "Phụ kiện"
When: Nhân viên mở khung sản phẩm của "Kính bơi", chọn SP-0041, SP-0042 và bấm "Thêm 2 sản phẩm"
Then: "Kính bơi" có 2 sản phẩm; SP-0041 và SP-0042 thuộc cả "Phụ kiện" và "Kính bơi"
And: hệ thống gửi `DEL catalog:taxa catalog:products` sau commit

### AC-38: Thêm và gỡ sản phẩm đã nhập kho
Given: sản phẩm A đã có phiếu nhập CONFIRMED
When: Nhân viên thêm A vào bộ sưu tập "So Hot" rồi gỡ A khỏi danh mục "Bikini"
Then: cả hai thao tác thành công; phiếu nhập, biến thể và tồn kho của A không đổi

### AC-39: Gỡ sản phẩm khỏi danh mục cuối cùng
Given: sản phẩm B Đang bán và chỉ thuộc danh mục "Phụ kiện"
When: Nhân viên gỡ B khỏi "Phụ kiện"
Then: B không còn thuộc danh mục nào, vẫn Đang bán, vẫn tìm được ở storefront (UC-11) nhưng không xuất hiện ở trang danh mục nào (UC-10)

### AC-40: Gỡ nhiều sản phẩm khỏi bộ sưu tập
Given: bộ sưu tập "So Hot" có 4 sản phẩm
When: Nhân viên chọn 2 sản phẩm trong khung phải, bấm "Gỡ khỏi bộ sưu tập" rồi xác nhận
Then: "So Hot" còn 2 sản phẩm; 2 sản phẩm bị gỡ vẫn tồn tại và giữ nguyên các danh mục, bộ sưu tập khác

### AC-41: Thêm sản phẩm đã có trong mục
Given: SP-0022 đã thuộc danh mục "Bikini"
When: một request thêm SP-0022 và SP-0026 vào "Bikini"
Then: SP-0026 được thêm; liên kết SP-0022 không bị nhân đôi và không có lỗi

### AC-42: Thêm sản phẩm vào mục vừa bị xóa
Given: Nhân viên đang mở ngăn thêm sản phẩm của danh mục "Phụ kiện bơi"
When: người khác xóa "Phụ kiện bơi" trước khi Nhân viên bấm "Thêm"
Then: hệ thống rollback, không ghi liên kết nào và báo "Không tìm thấy danh mục"
And: liên kết chi tiết Danh mục cũ trả 303 về trang hai khung với khóa trên đường dẫn, chuyển `q` thành `product_q` và giữ `page`. Khi khóa không còn trong danh sách, trang hai khung áp dụng quy tắc chọn danh mục của luồng 2c

### AC-43: Sắp xếp tên danh mục và bộ sưu tập
Given: Nhân viên đang xem bảng danh sách Danh mục hoặc Bộ sưu tập
When: chọn "Tên A–Z" hoặc "Tên Z–A"
Then: bảng hiển thị tên theo thứ tự tăng hoặc giảm tương ứng, không phân biệt dấu và hoa/thường
And: mặc định của cả hai tab là "Số sản phẩm giảm dần"

### AC-44: Sắp xếp theo số sản phẩm liên kết
Given: các mục có lần lượt 0, 2 và 5 sản phẩm liên kết
When: Nhân viên chọn "Số sản phẩm tăng dần" hoặc "Số sản phẩm giảm dần"
Then: bảng lần lượt hiển thị số lượng 0, 2, 5 hoặc 5, 2, 0
And: mục có cùng số lượng được sắp theo tên A–Z rồi theo khóa tăng dần; khối Bộ sưu tập trên trang chủ giữ nguyên thứ tự đã lưu

### AC-45: Kết hợp tìm kiếm và sắp xếp
Given: Nhân viên đã chọn cách sắp xếp bảng danh sách
When: tìm theo tên hoặc lưu đổi tên từ bảng
Then: kết quả đúng theo từ khóa và giữ lựa chọn sắp xếp hiện tại, kể cả khi không có kết quả

### AC-46: Đổi sắp xếp tự cập nhật danh sách
Given: Nhân viên đang xem Danh mục hoặc Bộ sưu tập, có thể đã nhập từ khóa tìm kiếm
When: đổi lựa chọn trong ô "Sắp xếp"
Then: danh sách tự cập nhật theo cách sắp xếp mới và từ khóa hiện có, không cần bấm Tìm kiếm

### AC-47: Bỏ lọc và khôi phục sắp xếp mặc định
Given: danh sách có từ khóa tìm kiếm, bộ lọc số sản phẩm, bộ lọc Trang chủ của Bộ sưu tập hoặc cách sắp xếp khác mặc định, kể cả khi không có kết quả
When: Nhân viên bấm "Bỏ lọc"
Then: các điều kiện lọc khung trái được xóa, sắp xếp trở về "Số sản phẩm giảm dần" và nút "Bỏ lọc" được ẩn
And: bộ lọc sản phẩm trong khung phải và thứ tự đã lưu ở khối Trang chủ được giữ nguyên

### AC-48: Popup thêm danh mục có tìm kiếm và bộ lọc sản phẩm
Given: Nhân viên đang ở tab Danh mục
When: bấm "Thêm danh mục"
Then: popup hiện ô tên ở trên, danh sách sản phẩm có checkbox bên dưới và bộ lọc theo tên/mã, danh mục hiện tại
And: có thể chọn sản phẩm thuộc nhiều danh mục, gồm cả Đang bán và Ngừng bán; thay bộ lọc không làm mất lựa chọn; Hủy hoặc Escape đóng popup và không lưu dữ liệu

### AC-49: Tạo danh mục cùng các sản phẩm đã chọn
Given: popup có tên hợp lệ và nhiều sản phẩm đã tick, kể cả sản phẩm đã nhập kho
When: Nhân viên bấm "Tạo danh mục"
Then: danh mục và tất cả liên kết được lưu trong cùng transaction, mỗi sản phẩm chỉ có một liên kết; các danh mục cũ của sản phẩm được giữ nguyên
And: sau commit mới xóa cache và chuyển đến trang hai khung với khóa danh mục vừa tạo và điều kiện lọc hiện tại; khung sản phẩm hiển thị các sản phẩm đã gắn khi danh mục được chọn và sản phẩm khớp bộ lọc. Không tick sản phẩm vẫn tạo được danh mục rỗng

### AC-50: Rollback toàn bộ khi sản phẩm hoặc liên kết không hợp lệ
Given: Nhân viên đã chọn nhiều sản phẩm trong popup thêm danh mục
When: một khóa không còn tồn tại hoặc có lỗi khi ghi liên kết
Then: không tạo danh mục, không lưu liên kết nào, không gửi DEL và hiển thị thông báo lỗi trong popup

### AC-51: Giữ dữ liệu khi popup tạo danh mục báo lỗi
Given: Nhân viên đã nhập tên và tick sản phẩm
When: gửi tên trùng, trống hoặc quá dài
Then: không ghi dữ liệu; popup tự mở lại, hiển thị lỗi theo trường và giữ tên cùng các sản phẩm đã chọn còn tồn tại

### AC-52: Lọc sản phẩm theo bộ sưu tập trong popup thêm danh mục
Given: popup có sản phẩm đã tick và nhiều bộ sưu tập, trong đó có bộ trùng sản phẩm hoặc chưa có sản phẩm
When: Nhân viên chọn một bộ tại bộ lọc "Bộ sưu tập"
Then: danh sách chỉ hiện sản phẩm của bộ đã chọn, kết hợp với từ khóa và bộ lọc danh mục; không tự tick hay bỏ tick sản phẩm
And: lựa chọn hiện có và tổng số đã chọn được giữ nguyên khi đổi bộ lọc; chọn bộ rỗng hiển thị "Không tìm thấy sản phẩm phù hợp."; chọn "Tất cả bộ sưu tập" bỏ điều kiện lọc theo bộ
And: bấm "Tạo danh mục" lưu đúng các sản phẩm đang tick, kể cả sản phẩm đang bị ẩn, và giữ các liên kết bộ sưu tập hiện có

### AC-53: Lọc sản phẩm chưa thuộc danh mục hoặc bộ sưu tập
Given: popup có sản phẩm thuộc cả hai loại, chỉ thuộc danh mục, chỉ thuộc bộ sưu tập hoặc chưa thuộc cả hai
When: Nhân viên chọn "Chưa thuộc danh mục nào" hoặc "Chưa thuộc bộ sưu tập nào"
Then: danh sách chỉ hiện sản phẩm chưa có liên kết tương ứng, kết hợp với từ khóa và điều kiện lọc còn lại
And: chọn đồng thời cả hai chỉ hiện sản phẩm chưa thuộc cả hai loại; chuyển về "Tất cả" bỏ điều kiện tương ứng; các checkbox đã chọn vẫn được giữ, không tự tick thêm

### AC-54: Popup thêm bộ sưu tập có banner và bộ lọc sản phẩm
Given: Nhân viên đang ở tab Bộ sưu tập
When: bấm "Thêm bộ sưu tập"
Then: popup có tên và ảnh banner bắt buộc cùng một hàng trên màn hình rộng; ô mô tả nhiều dòng rộng toàn hàng ở dưới, tối đa 300 ký tự; bên dưới là danh sách sản phẩm để tick
And: tìm theo tên/mã, lọc danh mục/bộ sưu tập và các lựa chọn Chưa thuộc... hoạt động như popup Danh mục, giữ checkbox khi đổi bộ lọc; Hủy hoặc Escape không lưu dữ liệu

### AC-55: Tạo bộ sưu tập cùng các sản phẩm đã chọn
Given: tên và banner hợp lệ, có thể đã tick nhiều sản phẩm
When: Nhân viên bấm "Tạo bộ sưu tập"
Then: bộ sưu tập và các liên kết sản phẩm được lưu trong cùng transaction, không trùng liên kết và không thay đổi danh mục/bộ sưu tập cũ của sản phẩm
And: sau commit mới gửi DEL. Khung phải mở bộ vừa tạo với các sản phẩm đã chọn khớp bộ lọc hiện tại. Nếu không tick sản phẩm, hệ thống tạo bộ rỗng với vị trí trang chủ mặc định để trống

### AC-56: Xử lý lỗi popup tạo bộ sưu tập
Given: Nhân viên đang nhập tên, mô tả, banner và tick sản phẩm
When: tên trùng, banner thiếu/không hợp lệ, sản phẩm không còn tồn tại hoặc ghi liên kết thất bại
Then: không lưu bộ sưu tập hay liên kết mới, ảnh vừa ghi được dọn và không gửi DEL
And: popup tự mở lại với lỗi, giữ tên/mô tả và checkbox còn hợp lệ, yêu cầu chọn lại banner khi cần

### AC-57: Xem trước ảnh banner ngay trong ô chọn tệp
Given: Nhân viên đang ở popup Thêm bộ sưu tập
When: chọn một ảnh banner
Then: ảnh thu nhỏ hiển thị ngay trong ô chọn tệp, cùng tên tệp và nút chọn ảnh ở bên phải
And: đổi ảnh cập nhật bản xem trước; xóa lựa chọn ẩn ảnh cũ; tệp không đọc được không hiển thị ảnh lỗi hoặc giữ ảnh cũ; chọn tệp không tự gửi lên server

### AC-58: Danh mục mở mặc định theo số sản phẩm giảm dần
Given: có danh mục với 97, 31, 26 hoặc 0 thành viên và có các danh mục bằng số lượng
When: Nhân viên mở trang Danh mục không truyền cách sắp xếp
Then: tổng số thành viên tính cả sản phẩm Đang bán và Ngừng bán, các dòng hiển thị theo số lượng giảm dần, tiếp theo là tên A–Z không phân biệt dấu và hoa/thường, rồi khóa tăng dần
And: nếu chưa chọn danh mục hoặc danh mục đã chọn không còn trong kết quả lọc, khung phải mở danh mục đầu tiên của kết quả hiện tại

### AC-59: Lọc hai khung Danh mục độc lập
Given: có danh mục trống, danh mục chứa sản phẩm và các sản phẩm ở cả hai trạng thái
When: Nhân viên tìm tên danh mục, chọn "Tất cả", "Có sản phẩm" hoặc "Danh mục trống", hoặc đổi sắp xếp
Then: khung trái chỉ hiện các danh mục thỏa điều kiện. Tìm kiếm và trạng thái sản phẩm vẫn được giữ ở khung phải
When: Nhân viên chọn danh mục, tìm theo tên hoặc mã sản phẩm, hoặc chọn "Tất cả", "Đang bán" hoặc "Ngừng bán"
Then: khung phải chỉ hiện sản phẩm trong danh mục đang chọn thỏa điều kiện, giữ từ khóa, bộ lọc và cách sắp xếp của khung trái, đồng thời về trang 1
And: số ở tiêu đề là tổng thành viên của danh mục, số ở chân bảng là tổng kết quả sau lọc. Trang phân biệt danh sách danh mục rỗng, danh mục chưa có thành viên và bộ lọc sản phẩm không có kết quả

### AC-60: Phân trang sản phẩm trong danh mục
Given: danh mục đang chọn có hơn 10 sản phẩm khớp bộ lọc
When: Nhân viên dùng điều khiển chuyển trang
Then: mỗi trang có tối đa 10 sản phẩm, chân bảng hiển thị khoảng đang xem trong tổng kết quả sau lọc, và các liên kết phân trang giữ khóa danh mục cùng bộ lọc hai khung
And: nếu gỡ hết dòng trên trang cuối khiến trang đó không còn, bảng hiển thị trang cuối còn hợp lệ

### AC-61: Chọn và gỡ nhiều sản phẩm trong danh mục
Given: khung sản phẩm của danh mục đang hiển thị nhiều kết quả
When: Nhân viên chọn từng dòng hoặc bấm checkbox đầu bảng
Then: checkbox đầu bảng chỉ áp dụng cho trang hiện tại và hiển thị dấu − khi đã chọn một phần. Dòng được chọn nổi bật, thanh thao tác hiển thị số đã chọn và nút "Bỏ chọn". Đổi danh mục, bộ lọc sản phẩm hoặc trang xóa lựa chọn cũ
When: Nhân viên bấm "Gỡ khỏi danh mục" và xác nhận
Then: hệ thống chỉ xóa liên kết được chọn, giữ sản phẩm và liên kết ở các mục khác, rồi tải lại số lượng, thứ tự và kết quả ở cả hai khung với điều kiện lọc hiện tại

### AC-62: Lọc và sắp xếp danh sách bộ sưu tập
Given: có bộ sưu tập trống, có sản phẩm hoặc đang hiển thị trên trang chủ, trong đó có các bộ có cùng số thành viên
When: Nhân viên mở trang Bộ sưu tập rồi kết hợp từ khóa, chip số sản phẩm, bộ lọc Trang chủ hoặc đổi sắp xếp
Then: khung trái tính tổng thành viên cả Đang bán và Ngừng bán, mặc định sắp theo số lượng giảm dần, kế đến tên A–Z gấp dấu và khóa tăng dần, trước khi chia trang
And: chỉ các bộ thỏa điều kiện xuất hiện ở khung trái. Khối "Hiển thị trên trang chủ" giữ nguyên nội dung đã lưu
And: dòng bộ có ảnh thu nhỏ. Bộ đang hiển thị có nhãn "Trang chủ #n" ở dòng và cạnh tên nếu được chọn

### AC-63: Lọc độc lập và phân trang hai khung Bộ sưu tập
Given: hơn 7 bộ sưu tập khớp điều kiện khung trái và một bộ có hơn 10 sản phẩm khớp điều kiện khung phải
When: Nhân viên tìm theo tên hoặc mã, lọc trạng thái bán ở khung phải hoặc chuyển trang ở một khung
Then: tối đa 7 bộ và 10 sản phẩm xuất hiện mỗi trang [GD-8]. Chân mỗi khung hiển thị khoảng đang xem và tổng của kết quả sau lọc, còn tiêu đề khung phải hiển thị tổng số thành viên của bộ
And: đổi bộ hoặc bộ lọc sản phẩm về trang sản phẩm 1. Các bộ lọc của khung còn lại được giữ. Khi chưa chọn hoặc bộ đang chọn không còn khớp, mở bộ đầu tiên của trang trái hiện tại [GD-8]
And: trang phân biệt danh sách bộ trống, lọc không tìm thấy bộ, bộ được chọn chưa có sản phẩm và lọc sản phẩm không có kết quả

### AC-64: Chuyển hướng liên kết chi tiết Bộ sưu tập cũ
Given: liên kết `GET /api/v1/catalog/staff/taxonomy/collections/{key}` có thể kèm `q` và `page`
When: Nhân viên mở liên kết
Then: hệ thống trả 303 về `/api/v1/catalog/staff/taxonomy/collections` với `collection_key` lấy từ đường dẫn, `q` chuyển thành `product_q` và giữ `page`
And: khi khóa còn khớp bộ lọc, khung phải mở đúng bộ và khung trái hiển thị trang có bộ đó. Khi khóa không còn khớp, áp dụng luồng 2c

### AC-65: Chọn và gỡ nhiều sản phẩm trong bộ sưu tập
Given: khung sản phẩm trong bộ đang hiển thị nhiều kết quả
When: Nhân viên tick từng dòng hoặc dùng checkbox đầu bảng
Then: checkbox đầu bảng chỉ chọn trang hiện tại và hiển thị dấu − khi chọn một phần. Dòng được chọn nổi bật, thanh thao tác hiển thị số đã chọn và nút "Bỏ chọn". Đổi bộ, bộ lọc sản phẩm hoặc trang xóa lựa chọn cũ
When: Nhân viên bấm "Gỡ khỏi bộ sưu tập" rồi xác nhận
Then: hệ thống chỉ xóa các liên kết đã chọn, giữ sản phẩm và liên kết khác, cập nhật số lượng, thứ tự và phân trang của hai khung

### AC-66: Mở bộ sưu tập hợp lệ sau khi ghi
Given: Nhân viên đang xem trang Bộ sưu tập với bộ lọc hoặc trang ở một hoặc cả hai khung
When: Nhân viên tạo bộ mới
Then: hệ thống chọn bộ mới, tính trang trái tương ứng với thứ tự hiện tại và nới bộ lọc trái nếu bộ mới bị ẩn. Khung phải giữ từ khóa, trạng thái và về trang 1
When: Nhân viên sửa, thêm sản phẩm, gỡ sản phẩm hoặc xóa bộ
Then: trang hai khung tải dữ liệu mới với cùng điều kiện lọc. Hệ thống chọn bộ vừa thao tác nếu còn khớp hoặc bộ đầu tiên còn phù hợp [GD-8]. Sau thêm/gỡ, nếu trang sản phẩm cũ vượt số trang còn lại, hệ thống dùng trang cuối còn hợp lệ

### AC-67: Giữ trạng thái hai khung khi lưu Trang chủ và giải phóng vị trí khi xóa bộ
Given: khung trái đang lọc và khối "Hiển thị trên trang chủ" có nhiều bộ đã lưu
When: Nhân viên lưu thứ tự Trang chủ
Then: URL chuyển hướng giữ trạng thái hai khung và nhãn "Trang chủ #n" được cập nhật theo thứ tự vừa lưu
When: Nhân viên xóa một bộ đang hiển thị trên trang chủ
Then: vị trí của bộ đó được giải phóng, số vị trí đã dùng giảm một, các bộ còn lại giữ nguyên số vị trí đã lưu và banner của bộ đã xóa biến mất khỏi trang chủ storefront

## Dependencies
- **Upstream UC:** UC-02 Đăng nhập, UC-14 Quản lý sản phẩm (cung cấp danh sách sản phẩm để chọn)
- **Downstream UC:** UC-09 Xem trang chủ, UC-10 Xem sản phẩm theo danh mục, UC-11 Tìm kiếm sản phẩm, UC-12 Xem chi tiết sản phẩm, UC-14 Quản lý sản phẩm (bộ lọc danh mục), UC-39 Xem tồn kho (bộ lọc danh mục)
- **External Systems:** Redis (key `catalog:taxa` và `catalog:products`)

## Notes
- Giao diện: hai mục "Danh mục" và "Bộ sưu tập" nằm ngay dưới "Sản phẩm" trong sidebar chung của portal nhân viên. Danh mục dùng hai khung theo mẫu B. Bộ sưu tập dùng hai khung theo mẫu A dưới khối "Hiển thị trên trang chủ". Đầu trang Bộ sưu tập có tiêu đề, mô tả và nút vàng "+ Thêm bộ sưu tập". Chọn mục, menu ⋯, bộ lọc, biểu mẫu và hộp xác nhận dùng được bằng bàn phím.
- `GET /api/v1/catalog/staff/taxonomy/categories` dùng `q`, `availability` (`all`, `with_products`, `empty`) và `sort` (mặc định `count_desc`) cho khung trái. Khung phải dùng `category_key`, `product_q`, `product_status` (`all`, `active`, `inactive`) và `page`. Mặc định cả hai bộ lọc chip là `all` và `page=1`.
- `GET /api/v1/catalog/staff/taxonomy/collections` dùng `q`, `availability`, `sort` như Danh mục, thêm `home` (`all`, `shown`, `hidden`) và `collection_page` cho khung trái. Khung phải dùng `collection_key`, `product_q`, `product_status` và `page`. Mặc định `home=all`, `collection_page=1` và `page=1`.
- Các endpoint ghi hiện có giữ nguyên đường dẫn. Tạo, đổi tên, thêm và gỡ thành công chuyển về trang hai khung với khóa danh mục được thao tác và các tham số lọc. Tạo, xóa hoặc đổi danh mục đang mở hiển thị trang sản phẩm 1. Thêm hoặc gỡ giữ trang yêu cầu và số trang được giới hạn theo kết quả mới.
- Với Bộ sưu tập, các thao tác ghi chuyển về trang hai khung theo luồng tương ứng. Form lưu Trang chủ vẫn gửi các khóa được xếp thứ tự trong body và gửi trạng thái hai khung qua query của form.
- Giới tính và Size là danh sách cố định, không có trang quản lý trên portal. Nhân viên chọn giới tính và size khi tạo sản phẩm (UC-14); thêm hoặc đổi giá trị chỉ qua dữ liệu seed.
- Liên kết sản phẩm ↔ danh mục lưu trong `catalog.product_category`, sản phẩm ↔ bộ sưu tập trong `catalog.product_collection`. Khóa ngoại của các bảng liên kết tới sản phẩm, danh mục và bộ sưu tập dùng `ON DELETE CASCADE`.
- Thêm/gỡ/đổi tên không lấy khóa sản phẩm và không gọi inventory: quản lý danh mục, bộ sưu tập không phụ thuộc phiếu nhập.
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung): danh mục, bộ sưu tập công khai được cache ở Redis trong `catalog:taxa`, tên danh mục/bộ sưu tập đi kèm sản phẩm trong `catalog:products`. Mọi thao tác ghi thành công đều commit DB trước rồi mới gửi `DEL catalog:taxa catalog:products`.
- Trình tự xử lý lỗi hạ tầng: SQL commit thành công là nguồn sự thật duy nhất. Nếu Redis lỗi sau khi DB đã commit, không rollback DB mà dựa vào TTL 1 giờ của Redis.
- Out of Scope (BR-GIAIDOAN1): Mega menu, danh mục phân cấp nhiều tầng (chỉ dùng danh mục 1 cấp).

### Quyết định đã chốt
- Dev chốt 07/12/2026: Danh mục dùng bố cục hai khung mẫu B, mặc định sắp theo số sản phẩm giảm dần và cho phép xóa danh mục còn thành viên.
- Dev chốt 07/12/2026: Bộ sưu tập dùng bố cục hai khung mẫu A dưới khối "Hiển thị trên trang chủ" hiện có, mặc định sắp theo số sản phẩm giảm dần và cho phép xóa bộ còn thành viên.
- Dev yêu cầu 07/12/2026: đổi Thêm bộ sưu tập thành popup có tên, banner, mô tả và chọn/lọc sản phẩm tương tự Danh mục.
- Dev yêu cầu 07/12/2026: thêm lọc sản phẩm chưa thuộc danh mục hoặc bộ sưu tập trong popup Thêm danh mục.
- Dev chốt 07/12/2026: trong popup Thêm danh mục, thay chọn cả bộ bằng bộ lọc Bộ sưu tập; Nhân viên tự tick sản phẩm.
- Dev yêu cầu 07/12/2026: thay khối thêm Danh mục bằng nút mở popup nhập tên và chọn sản phẩm, có tìm kiếm và bộ lọc.
- Dev yêu cầu 07/12/2026: thêm sắp xếp danh sách theo tên A–Z/Z–A và số sản phẩm tăng/giảm dần.
- Dev yêu cầu 07/12/2026: tự cập nhật khi đổi sắp xếp; nút "Bỏ lọc" khôi phục sắp xếp mặc định của loại mục.
- Dev chốt 06/12/2026:
  - Bỏ quản lý Giới tính và Size trên portal; Giới tính và Size được chọn khi tạo sản phẩm (UC-14), hệ thống tạo biến thể theo size đã chọn.
  - Mỗi sản phẩm thuộc nhiều danh mục và nhiều bộ sưu tập, không bắt buộc có danh mục.
  - Thêm sản phẩm vào danh mục/bộ sưu tập làm tại tab Danh mục/Bộ sưu tập. Phiếu nhập chỉ có thông tin phiếu và biến thể.
  - Quản lý danh mục, bộ sưu tập không phụ thuộc phiếu nhập: sản phẩm đã nhập kho vẫn thêm/gỡ được, đổi tên danh mục không còn bị chặn (bỏ E5 cũ và AC-25..28).
  - Dùng xóa cứng.
  - Hai tab có tìm kiếm theo tên.
- Bộ sưu tập bắt buộc có ảnh banner. Mô tả banner tùy chọn. Nhân viên có thể chọn tối đa 5 bộ lên trang chủ theo thứ tự (06/12/2026).
- Danh mục một cấp, không có danh mục con (đã chốt 22/11/2026).
- Chuẩn hóa tên: tự động trim khoảng trắng thừa đầu/cuối và gom khoảng trắng liên tiếp bên trong; so sánh trùng tên không phân biệt hoa/thường; độ dài tối đa 255 ký tự (đã chốt 22/11/2026, UC-17-Q2).
- Thêm/sửa/xóa phân loại và liên kết sản phẩm thành công gửi `DEL catalog:taxa catalog:products` sau commit (dev đổi 03/12/2026, Lượt D).
- Phân quyền: Chỉ tài khoản vai trò Nhân viên được truy cập và thao tác; Admin và Khách hàng bị chặn (đã chốt 22/11/2026, UC-17-Q5).
- Kiểm tra toàn vẹn xóa và trùng tên tại thời điểm thực thi trong DB. Khóa ngoại CASCADE dọn các liên kết khi xóa mục. Kiểm tra trùng tên không phân biệt hoa/thường trên chuỗi đã chuẩn hóa phải nguyên tử khi ghi (chốt 22/11/2026).
- Xử lý lỗi Redis sau khi commit DB: ghi log cảnh báo, không rollback DB, vẫn thông báo thành công (đã chốt 22/11/2026, UC-17-Q6).

### Giả định [GD]
- [GD-2] Tìm theo tên là tìm chuỗi con, không phân biệt hoa/thường, trên tên đã chuẩn hóa khoảng trắng. Danh sách Danh mục không phân trang.
- [GD-3] Ô tìm ở tab Bộ sưu tập chỉ lọc bảng danh sách, không lọc khối "Hiển thị trên trang chủ".
- [GD-4] Thêm/gỡ nhiều sản phẩm là một transaction: một sản phẩm lỗi thì không ghi liên kết nào.
- [GD-5] Ngăn "Thêm sản phẩm" liệt kê cả sản phẩm Đang bán và Ngừng bán, có lọc theo danh mục.
- [GD-6] Khi chưa chọn danh mục hoặc danh mục đang chọn không còn trong kết quả lọc, chọn mục đầu tiên của danh sách hiện tại. Khi danh sách rỗng, khung phải hướng dẫn chọn danh mục.
- [GD-7] Khung sản phẩm của Danh mục mặc định trạng thái "Tất cả" và 10 sản phẩm mỗi trang. Đổi danh mục hoặc bộ lọc sản phẩm đưa trang về 1.
- [GD-8] Khung trái Bộ sưu tập có 7 bộ mỗi trang, khung phải có 10 sản phẩm mỗi trang. Nếu chưa chọn hoặc bộ đang chọn không còn trong kết quả lọc, mở bộ đầu tiên của trang trái hiện tại.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): theo ERD — phân loại gồm danh mục, bộ sưu tập, giới tính, màu, size; chốt thuộc tính sản phẩm; thêm AC-5, AC-6
- v3 (2026-11-22): chốt toàn bộ các câu hỏi mở UC-17-Q1 → UC-17-Q5 với developer: quy tắc chặn xóa chi tiết theo sản phẩm/biến thể, chuẩn hóa trim và kiểm tra trùng case-insensitive, giữ nguyên SKU biến thể khi đổi tên màu/size, tăng catalog_version làm mới cache Redis, bổ sung luồng và AC phân quyền.
- v4 (2026-11-22): hoàn thiện xử lý lỗi DB/Redis (tách biệt commit DB trước khi tăng Redis version), kiểm tra ràng buộc concurrency tại thời điểm xóa/sửa trong DB; bổ sung AC-21 (256 ký tự), AC-22 (51 ký tự), AC-23 (concurrency delete) và AC-24 (lỗi Redis); mở câu hỏi UC-17-Q6.
- v5 (2026-11-22): chốt câu hỏi UC-17-Q6 với developer — xử lý lỗi Redis sau khi commit DB bằng cảnh báo log và tận dụng TTL 5 phút, gỡ toàn bộ nhãn [GD] trong UC-17.
- v6 (2026-11-22): làm rõ postconditions theo nhánh thành công/lỗi Redis (E4); chuẩn hóa diễn đạt kiểm tra trùng tên case-insensitive nguyên tử khi ghi; cập nhật Status: ready.
- v7 (2026-11-23): ghi nhận review PR #7 mục 3 và mở UC-17-Q7 phụ thuộc UC-14-Q11 về khóa thuộc tính sản phẩm đã nhập kho; chuyển draft chờ developer xác nhận phạm vi.
- v8 (2026-11-23): chốt UC-17-Q7 theo UC-14-Q11: chặn đổi tên taxonomy tác động sản phẩm có phiếu CONFIRMED, kiểm tra toàn sản phẩm qua Service inventory trong transaction có khóa; thêm E5/AC-25..27, giới hạn fixture AC-9/11 trước nhập, khôi phục ready.
- v9 (2026-11-23): xử lý vòng chờ taxonomy–sản phẩm cùng UC-14/15; sửa/xóa lấy taxonomy FOR UPDATE trước sản phẩm, tạo/đặt tham chiếu lấy KEY SHARE trước sản phẩm; thêm AC-28 kiểm chứng cả hai thứ tự đổi tên/tạo biến thể và bảo toàn SKU cũ.
- v10 (2026-11-30): bỏ thuộc tính màu, biến thể theo size.
- v11 (2026-12-03): thêm ảnh và mô tả banner tùy chọn cho bộ sưu tập. Giới hạn E5 cho Danh mục, Giới tính và Size theo C-Q6. Thêm AC-29 và AC-30.
- v12 (2026-12-03): xóa catalog:taxa và catalog:products sau commit thay đổi phân loại hoặc banner. Cập nhật AC-20 và AC-24.
- v13 (2026-12-06): bắt buộc có ảnh banner và thêm luồng lưu thứ tự tối đa 5 bộ trên trang chủ. Cập nhật AC-3, AC-5, AC-29 và thêm AC-31–34.
- v14 (2026-12-06): theo dev chốt — đổi tên UC thành "Quản lý danh mục và bộ sưu tập"; bỏ quản lý Giới tính/Size (AC-7, 8, 11, 14, 16, 22, 26, 28 bỏ); sản phẩm thuộc nhiều danh mục; thêm luồng tìm theo tên (2a), xem/thêm/gỡ sản phẩm của mục (2c–2e); bỏ khóa đổi tên theo phiếu nhập (E5 cũ, AC-25, 27); E5 mới cho mục/sản phẩm không còn tồn tại; sửa AC-4, 5, 9, 10, 12, 23; thêm AC-35–42; chuyển Status về draft chờ dev duyệt [GD-1..5].
- v15 (2026-12-07): thêm sắp xếp bảng danh sách theo tên và số sản phẩm, kết hợp tìm kiếm; bổ sung AC-43–45.
- v16 (2026-12-07): tự gửi biểu mẫu khi đổi sắp xếp; thay "Xóa tìm kiếm" bằng "Bỏ lọc" để xóa từ khóa và khôi phục Tên A–Z; bổ sung AC-46–47.
- v17 (2026-12-07): popup tạo danh mục kèm tick sản phẩm và bộ lọc; tạo danh mục cùng liên kết trong một transaction; bổ sung AC-48–51.
- v18 (2026-12-07): thêm chọn cả bộ sưu tập để tick các sản phẩm trong popup Danh mục; bổ sung AC-52.
- v19 (2026-12-07): theo yêu cầu mới, thay chọn cả bộ bằng bộ lọc Bộ sưu tập và cập nhật AC-52; đổi bộ lọc chỉ thay danh sách hiển thị, giữ nguyên checkbox.
- v20 (2026-12-07): thêm lựa chọn Chưa thuộc danh mục nào/Chưa thuộc bộ sưu tập nào và AC-53.
- v21 (2026-12-07): dùng popup chung cho Danh mục/Bộ sưu tập; giữ upload banner và tạo bộ sưu tập cùng liên kết sản phẩm trong một transaction; bổ sung AC-54–56.
- v22 (2026-12-07): đặt tên và banner cùng hàng, đổi mô tả thành ô nhiều dòng rộng phía dưới trong popup Bộ sưu tập; giữ nội dung xuống dòng khi mở lại để sửa.
- v23 (2026-12-07): hiển thị ảnh banner thu nhỏ trong ô chọn tệp, cập nhật khi đổi/xóa lựa chọn; bổ sung AC-57.
- v24 (2026-12-07): bố cục Danh mục hai khung theo mẫu B, mặc định sắp theo số sản phẩm giảm dần và xóa danh mục bằng CASCADE. Cập nhật AC-12, AC-23, AC-42–47 và bổ sung AC-58–61.
- v25 (2026-12-07): bố cục Bộ sưu tập hai khung theo mẫu A, giữ khối Hiển thị trên trang chủ, chuyển hướng liên kết chi tiết cũ và xóa bộ sưu tập bằng CASCADE. Cập nhật các AC bị ảnh hưởng và bổ sung AC-62–67.
