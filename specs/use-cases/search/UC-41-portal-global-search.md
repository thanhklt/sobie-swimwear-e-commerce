# UC-41 – Tìm kiếm toàn cục trên portal

## Metadata
- **ID:** UC-41
- **Module:** search
- **Liên quan tới BR:** BR-001, BR-002, BR-003
- **Status:** draft

## Actor
Nhân viên, Admin.

## Trigger
Người dùng bấm vào ô tìm kiếm trên header hoặc nhấn Ctrl/⌘ + K rồi nhập từ khóa.

## Preconditions
Có phiên portal hợp lệ.

## Main Flow
1. Hệ thống bỏ khoảng trắng thừa, gộp khoảng trắng liên tiếp và lấy tối đa 100 ký tự. Từ khóa chứa ký tự NUL được coi là rỗng.
2. Sau 250 ms ngừng nhập, nếu đủ hai ký tự, hệ thống tìm theo vai trò trong phiên. Nhân viên tìm Đơn hàng, Sản phẩm, Khách hàng theo thứ tự này. Admin chỉ tìm Tài khoản của cả ba vai trò.
3. Mỗi nhóm có kết quả hiện tổng số và tối đa 5 dòng theo thứ tự mặc định của danh sách tương ứng. Chỉ phản hồi mới nhất được hiển thị.
4. Bấm một dòng hoặc dùng ↑/↓ rồi Enter để mở chi tiết đơn, sửa sản phẩm, chi tiết khách hàng hoặc sửa tài khoản tương ứng.

## Alternative Flows
- **1a.** Enter khi chưa chọn dòng hoặc bấm “Xem tất cả kết quả” mở trang kết quả giữ nguyên từ khóa, tối đa 10 dòng mỗi nhóm. Enter vẫn dùng được khi tắt JavaScript.
- **1b.** Chọn “Xem tất cả” của một nhóm để mở danh sách tương ứng với cùng từ khóa và phân trang sẵn có.
- **1c.** Bấm ngoài hoặc Esc để đóng. Esc lần hai xóa từ khóa.

## Exceptions
- **E1.** Dưới hai ký tự, đóng gợi ý và không truy vấn. Trang kết quả nhắc nhập ít nhất 2 ký tự.
- **E2.** Mọi nhóm đều rỗng, hiển thị “Không tìm thấy kết quả” kèm từ khóa.
- **E3.** Không có phiên portal hợp lệ, yêu cầu đăng nhập. Từ chối vai trò không được phép.
- **E4.** Nếu một nhóm lỗi, báo lỗi tải gợi ý cho cả lần tìm. Enter vẫn mở trang kết quả.

## Postconditions
Dữ liệu nghiệp vụ giữ nguyên. Không cache kết quả.

## Acceptance Criteria

### AC-1 – Tìm đơn
Given: Nhân viên có mã đơn đã tồn tại
When: nhập mã đơn
Then: nhóm Đơn hàng có liên kết tới chi tiết đơn, trạng thái và tổng tiền.

### AC-2 – Tìm khách
Given: đơn hàng và tài khoản khách khớp thông tin liên hệ
When: Nhân viên tìm theo tên hoặc điện thoại
Then: kết quả từng nhóm khớp danh sách tương ứng. Đơn hàng bỏ dấu, tài khoản phân biệt dấu và có thể tìm qua email. Chỉ trả tài khoản khách, kể cả bị khóa, có nhãn trạng thái khi bị khóa.

### AC-3 – Tìm sản phẩm
Given: có sản phẩm đang bán và ngừng bán
When: Nhân viên nhập mã hoặc tên sản phẩm, có dấu hoặc không dấu
Then: hiện cả hai trạng thái nếu khớp, kèm liên kết sửa sản phẩm.

### AC-4 – Giới hạn gợi ý
Given: một nhóm có hơn 5 kết quả
When: mở gợi ý
Then: nhóm có 5 dòng và tổng đúng bằng danh sách cùng từ khóa. Ẩn nhóm rỗng.

### AC-5 – Quyền Admin
Given: từ khóa khớp nhiều loại dữ liệu
When: Admin tìm ở cả hai giao diện kết quả
Then: chỉ tìm và trả tài khoản mọi vai trò với liên kết sửa, bất kể tham số vai trò do người dùng gửi.

### AC-6 – Từ khóa ngắn
Given: từ khóa sau chuẩn hóa dưới 2 ký tự
When: yêu cầu gợi ý hoặc mở kết quả
Then: không truy vấn dữ liệu, không gợi ý và trang kết quả hiện hướng dẫn.

### AC-7 – Không tìm thấy
Given: từ khóa hợp lệ
When: không có dòng nào khớp
Then: hiện thông báo kèm từ khóa dưới dạng văn bản an toàn.

### AC-8 – Xem tất cả
Given: có hơn 10 kết quả trong một nhóm
When: mở trang kết quả
Then: hiện 10 dòng, giữ từ khóa trên header và chuyển đúng từ khóa sang danh sách của nhóm.

### AC-9 – Phiên và bộ nhớ đệm
Given: người dùng gọi một trong hai endpoint
When: thiếu phiên portal hoặc chỉ có phiên khách hàng
Then: không trả dữ liệu tìm kiếm. Phản hồi kết quả của phiên hợp lệ có Cache-Control no-store.

## Notes
Đã chốt 12/12/2026. Giữ cách khớp từ khóa của từng danh sách. Không mở rộng phạm vi sang hóa đơn, kho, nhà cung cấp, phiếu nhập, khuyến mãi và danh sách nhân viên của portal Nhân viên.
