# UC-07: Sửa tài khoản

## Metadata
- **ID:** UC-07
- **Module:** identity
- **Liên quan tới BR:** BR-001
- **Status:** draft

## Actor
- Admin xem và sửa tài khoản.
- Nhân viên xem và sửa hồ sơ Khách hàng; xem hồ sơ Nhân viên ở chế độ chỉ đọc trong portal Nhân viên riêng.
- Nhân viên và Admin tự xem và sửa hồ sơ của chính mình ở trang Tài khoản của tôi (luồng 1c).

## Trigger
Admin mở khu vực quản lý tài khoản để xem hoặc sửa tài khoản. Nhân viên mở tab Khách hàng để xem hoặc sửa hồ sơ Khách hàng, hoặc tab Nhân viên để xem hồ sơ Nhân viên. Nhân viên hoặc Admin chọn "Tài khoản" trong menu người dùng trên header portal để tự sửa hồ sơ của mình.

## Preconditions
- Admin hoặc Nhân viên đang đăng nhập ở portal quản trị.

## Main Flow
1. Admin mở khu vực quản lý tài khoản.
2. Hệ thống hiển thị danh sách tài khoản có phân trang `[GD]`: họ tên, email, số điện thoại, vai trò, trạng thái.
3. Admin tìm theo họ tên, email hoặc số điện thoại `[GD]` và chọn một tài khoản.
4. Admin sửa họ tên, ngày sinh, địa chỉ, email, số điện thoại. Với tài khoản Nhân viên hoặc Admin, Admin có thể đổi vai trò qua lại giữa Nhân viên và Admin. Tài khoản Khách hàng không có thao tác đổi vai trò.
5. Hệ thống kiểm tra dữ liệu hợp lệ và email, số điện thoại không trùng tài khoản khác.
6. Admin bấm “Lưu” một lần để gửi cả thông tin hồ sơ và vai trò. Hệ thống lưu các thay đổi trong cùng một transaction rồi báo cập nhật thành công. Nếu Admin chỉ đổi vai trò, hồ sơ và mật khẩu hiện có được giữ nguyên.
7. Nếu vai trò được đổi, hệ thống cấp mã tài khoản mới theo vai trò (`NV-...` → `AD-...` hoặc ngược lại; mã cũ không dùng lại) và xóa mọi phiên (`identity.session`) của tài khoản trong cùng transaction ở bước 6, nên mọi phiên đang mở của tài khoản đó kết thúc ngay; vai trò mới có hiệu lực ngay.

## Alternative Flows
- **1a. Nhân viên quản lý Khách hàng:** tab Khách hàng chỉ hiển thị tài khoản Khách hàng, có tìm kiếm và phân trang. Nhân viên xem hồ sơ, bấm Chỉnh sửa và cập nhật họ tên, ngày sinh, địa chỉ và số điện thoại. Email chỉ xem. Hệ thống kiểm tra dữ liệu và số điện thoại trùng trước khi lưu trong một transaction. Nhân viên không đổi vai trò, mã tài khoản hoặc mật khẩu; thao tác Khóa và Mở khóa theo UC-08.
- **1b. Nhân viên xem Nhân viên:** tab Nhân viên chỉ hiển thị tài khoản vai trò Nhân viên, gồm chính mình và Nhân viên khác, có tìm kiếm và phân trang. Danh sách và trang hồ sơ hiển thị mã tài khoản, họ tên, ngày sinh, toàn bộ địa chỉ, email, số điện thoại, vai trò và trạng thái ở chế độ chỉ đọc. Không hiển thị tài khoản Admin.
- **1c. Nhân viên hoặc Admin tự sửa hồ sơ của mình:** Nhân viên hoặc Admin chọn "Tài khoản" trong menu người dùng trên header portal. Trang Tài khoản của tôi hiển thị mã tài khoản, vai trò, trạng thái và email ở chế độ chỉ đọc, cùng biểu mẫu họ tên, ngày sinh, số điện thoại, số nhà, phường/xã, tỉnh/thành phố. Họ tên và ngày sinh bắt buộc. Hệ thống lấy tài khoản cần sửa từ phiên đăng nhập, không từ dữ liệu gửi lên; kiểm tra dữ liệu và số điện thoại trùng tài khoản khác rồi lưu trong một transaction và báo "Đã lưu thông tin tài khoản.". Không đổi email, vai trò, mã tài khoản (kể cả khi đổi họ tên hoặc ngày sinh), mật khẩu, trạng thái; không kết thúc phiên.
- **3a. Không tìm thấy:** từ khóa không khớp tài khoản nào — hệ thống hiển thị danh sách rỗng kèm thông báo "Không tìm thấy tài khoản".
- **4a. Đổi Nhân viên sang Admin hoặc Admin sang Nhân viên:** lịch sử thao tác cũ (ví dụ người đổi trạng thái đơn, người lập phiếu nhập) được giữ nguyên vì gắn với tài khoản.
- **4b. Admin tự đổi vai trò của chính mình (Admin → Nhân viên):** được phép, miễn sau khi đổi hệ thống vẫn còn ít nhất 1 Admin đang hoạt động (E4); đổi xong phiên của Admin đó bị kết thúc như mọi lần đổi vai trò.

## Exceptions
- **E1. Email hoặc số điện thoại trùng tài khoản khác:** hệ thống báo trường bị trùng, không lưu.
- **E2. Dữ liệu không hợp lệ:** thiếu trường bắt buộc hoặc sai định dạng — hệ thống báo lỗi, không lưu.
- **E3. Đổi vai trò giữa Khách hàng và Nhân viên / Admin** (theo bất kỳ chiều nào): hệ thống từ chối. Giao diện không hiển thị thao tác này; nếu có yêu cầu gửi thẳng lên hệ thống thì vẫn bị từ chối.
- **E4. Đổi vai trò làm hệ thống hết Admin đang hoạt động:** nếu vai trò mới làm hệ thống không còn tài khoản Admin ở trạng thái Hoạt động, hệ thống từ chối. Vai trò và các phiên đăng nhập giữ nguyên.
- **E5. Lỗi khi lưu:** hệ thống hủy toàn bộ transaction; thông tin và vai trò giữ nguyên, phiên đăng nhập không bị kết thúc.
- **E6. Nhân viên thao tác ngoài phạm vi:** hệ thống từ chối xem tài khoản Admin, sửa tài khoản Nhân viên/Admin (trừ hồ sơ của chính mình qua luồng 1c), gửi trường email hoặc vai trò khi sửa Khách hàng hoặc truy cập chức năng quản lý tài khoản của Admin. Việc ẩn nút trên giao diện không thay thế kiểm tra quyền phía máy chủ.

## Postconditions
- Khi Admin sửa tài khoản, Nhân viên sửa hồ sơ Khách hàng hoặc Nhân viên/Admin tự sửa hồ sơ của mình thành công, thông tin được cập nhật. Chỉ xem hồ sơ Khách hàng/Nhân viên không thay đổi dữ liệu nghiệp vụ; sửa hồ sơ không đổi vai trò, mã hoặc mật khẩu và không kết thúc phiên.
- Nếu đổi vai trò (chỉ giữa Nhân viên và Admin): tài khoản có vai trò mới, giữ nguyên thông tin cá nhân và thông tin đăng nhập, có mã mới theo vai trò; vai trò mới có hiệu lực ngay; tài khoản đang đăng nhập bị đăng xuất và phải đăng nhập lại với vai trò mới.

## Acceptance Criteria

### AC-1: Xem danh sách tài khoản
Given: có 25 tài khoản trong hệ thống
When: Admin mở khu vực quản lý tài khoản
Then: hệ thống hiển thị danh sách có phân trang gồm họ tên, email, số điện thoại, vai trò, trạng thái

### AC-2: Tìm tài khoản
Given: có tài khoản với email "nv1@example.com"
When: Admin tìm "nv1"
Then: kết quả có tài khoản "nv1@example.com"

### AC-3: Không tìm thấy
Given: không có tài khoản nào khớp "zzz"
When: Admin tìm "zzz"
Then: hệ thống hiển thị "Không tìm thấy tài khoản"

### AC-4: Sửa thông tin thành công
Given: Admin chọn tài khoản Nhân viên "nv1@example.com"
When: Admin đổi họ tên và bấm "Lưu"
Then: hệ thống lưu họ tên mới và báo thành công

### AC-5: Đổi vai trò Nhân viên sang Admin
Given: tài khoản "nv1@example.com" có vai trò Nhân viên, mã `NV-NGUYENVANAN-19990105-0001`
When: Admin đổi vai trò thành Admin và bấm "Lưu"
Then: tài khoản có vai trò Admin, được cấp mã mới dạng `AD-NGUYENVANAN-19990105-<4 số>`
And: họ tên, ngày sinh, địa chỉ, email, số điện thoại không đổi

### AC-6: Email trùng
Given: đã có tài khoản khác dùng email "nv2@example.com"
When: Admin đổi email của "nv1@example.com" thành "nv2@example.com"
Then: hệ thống báo "Email đã được sử dụng"
And: tài khoản giữ nguyên email cũ

### AC-7: Không đổi vai trò của tài khoản Khách hàng
Given: tài khoản "a@example.com" có vai trò Khách hàng
When: Admin mở tài khoản này để sửa
Then: không có thao tác đổi vai trò
And: nếu có yêu cầu đổi vai trò của "a@example.com" thành Nhân viên hoặc Admin gửi lên hệ thống, hệ thống từ chối và vai trò giữ nguyên Khách hàng

### AC-8: Không đổi Nhân viên hoặc Admin sang Khách hàng
Given: tài khoản "nv1@example.com" có vai trò Nhân viên
When: có yêu cầu đổi vai trò của tài khoản này thành Khách hàng
Then: hệ thống từ chối, vai trò giữ nguyên Nhân viên
And: danh sách vai trò có thể chọn cho tài khoản này chỉ gồm Nhân viên và Admin

### AC-9: Giới hạn quyền sửa hồ sơ của Nhân viên
Given: Nhân viên đang đăng nhập
When: Nhân viên truy cập khu vực quản lý toàn bộ tài khoản của Admin hoặc yêu cầu sửa hồ sơ một Nhân viên/Admin khác (trừ hồ sơ của chính mình qua luồng 1c)
Then: hệ thống từ chối yêu cầu và dữ liệu tài khoản giữ nguyên

### AC-10: Đổi vai trò đăng xuất tài khoản đang đăng nhập
Given: tài khoản "nv1@example.com" có vai trò Nhân viên và đang đăng nhập
When: Admin đổi vai trò của tài khoản này thành Admin và bấm "Lưu"
Then: phiên đang mở của "nv1@example.com" bị kết thúc ngay
And: thao tác tiếp theo trên phiên cũ bị chuyển về trang đăng nhập
And: sau khi đăng nhập lại, tài khoản dùng vai trò Admin

### AC-11: Admin tự đổi vai trò của mình
Given: Admin "admin@example.com" đang đăng nhập; hệ thống còn Admin "admin2@example.com" đang hoạt động
When: Admin "admin@example.com" đổi vai trò của chính mình thành Nhân viên và bấm "Lưu"
Then: tài khoản "admin@example.com" có vai trò Nhân viên
And: phiên đang mở của "admin@example.com" bị kết thúc, đăng nhập lại thì dùng vai trò Nhân viên

### AC-12: Lỗi khi lưu
Given: tài khoản "nv1@example.com" có vai trò Nhân viên
When: Admin đổi vai trò thành Admin nhưng việc lưu thất bại
Then: vai trò vẫn là Nhân viên, thông tin không đổi
And: phiên đăng nhập của "nv1@example.com" không bị kết thúc
And: hệ thống báo cập nhật không thành công

### AC-13: Không để hệ thống hết Admin đang hoạt động
Given: "admin@example.com" là Admin đang hoạt động duy nhất (các Admin khác đều bị khóa hoặc không có)
When: có yêu cầu đổi vai trò của "admin@example.com" (kể cả tự đổi) thành Nhân viên
Then: hệ thống từ chối, vai trò giữ nguyên Admin

### AC-14: Nhân viên xem thông tin Khách hàng
Given: Nhân viên đang đăng nhập và hệ thống có tài khoản Khách hàng, Nhân viên và Admin
When: Nhân viên mở "Quản lý khách hàng" và chọn một Khách hàng
Then: danh sách chỉ hiển thị các tài khoản Khách hàng và hệ thống hiển thị hồ sơ, trạng thái tài khoản của Khách hàng đã chọn

### AC-15: Nhân viên không xem được tài khoản Admin hoặc dùng sai nhóm
Given: Nhân viên đang đăng nhập
When: Nhân viên mở tài khoản Admin trong tab Nhân viên, hoặc mở Nhân viên/Admin bằng URL hồ sơ Khách hàng
Then: hệ thống từ chối yêu cầu

### AC-16: Danh sách và hồ sơ Nhân viên chỉ đọc
Given: Nhân viên đăng nhập và hệ thống có tài khoản cả ba vai trò
When: Nhân viên mở tab Nhân viên và chọn một hồ sơ
Then: danh sách chỉ có vai trò Nhân viên, gồm chính mình và Nhân viên khác
And: danh sách và hồ sơ hiển thị mã tài khoản, họ tên, ngày sinh, số nhà, phường/xã, tỉnh/thành phố, email, số điện thoại, vai trò và trạng thái ở chế độ chỉ đọc

### AC-17: Nhân viên sửa hồ sơ Khách hàng
Given: Nhân viên đăng nhập và chọn một Khách hàng
When: Nhân viên sửa thông tin hồ sơ hợp lệ rồi bấm Lưu
Then: hệ thống lưu trong một transaction và báo thành công
And: email, mã tài khoản, vai trò, mật khẩu và các phiên hiện có giữ nguyên

### AC-18: Kiểm tra dữ liệu khi Nhân viên sửa Khách hàng
Given: Nhân viên đang sửa hồ sơ Khách hàng
When: gửi dữ liệu không hợp lệ hoặc số điện thoại trùng tài khoản khác
Then: hệ thống báo lỗi tại trường tương ứng, giữ nội dung đã nhập và không lưu thay đổi

### AC-19: Từ chối sửa ngoài phạm vi bằng yêu cầu trực tiếp
Given: Nhân viên đang đăng nhập
When: gửi yêu cầu sửa tài khoản nội bộ khác (trừ hồ sơ của chính mình qua luồng 1c) hoặc gửi trường email hay vai trò khi sửa Khách hàng
Then: hệ thống từ chối và dữ liệu tài khoản giữ nguyên

### AC-20: Tách giao diện Nhân viên và Admin
Given: Nhân viên và Admin có portal riêng
When: Nhân viên mở portal của mình
Then: sidebar hiện tại có tab Khách hàng và Nhân viên; hai trang không có chức năng tạo tài khoản
And: Admin dùng khu vực quản lý tài khoản riêng, không truy cập hai endpoint danh sách dành cho Nhân viên

### AC-21: Nhân viên tự sửa hồ sơ của mình
Given: Nhân viên "nv1@example.com" đang đăng nhập portal
When: mở "Tài khoản" trong menu người dùng, sửa họ tên và số điện thoại hợp lệ rồi bấm "Lưu"
Then: hệ thống lưu trong một transaction và báo "Đã lưu thông tin tài khoản."
And: email, mã tài khoản, vai trò, mật khẩu và phiên đang mở giữ nguyên

### AC-22: Admin tự sửa hồ sơ của mình
Given: Admin "admin@example.com" đang đăng nhập portal
When: mở "Tài khoản" trong menu người dùng, sửa họ tên và địa chỉ hợp lệ rồi bấm "Lưu"
Then: hệ thống lưu và báo "Đã lưu thông tin tài khoản."
And: email, mã tài khoản, vai trò, mật khẩu và phiên đang mở giữ nguyên

### AC-23: Email chỉ xem khi tự sửa hồ sơ
Given: Nhân viên hoặc Admin mở trang Tài khoản của tôi
When: xem biểu mẫu, hoặc gửi yêu cầu lưu có kèm trường email khác
Then: email hiển thị ở chế độ chỉ xem, không có ô nhập email
And: email trong tài khoản giữ nguyên

### AC-24: Kiểm tra dữ liệu khi tự sửa hồ sơ
Given: Nhân viên hoặc Admin đang sửa trang Tài khoản của tôi
When: bỏ trống họ tên hoặc ngày sinh, nhập sai định dạng, hoặc nhập số điện thoại trùng tài khoản khác rồi bấm "Lưu"
Then: hệ thống báo lỗi tại trường tương ứng, giữ nội dung đã nhập và không lưu thay đổi

### AC-25: Chỉ sửa được hồ sơ của chính mình
Given: Nhân viên "nv1@example.com" đang đăng nhập portal
When: gửi yêu cầu lưu trang Tài khoản của tôi kèm khóa tài khoản hoặc vai trò của tài khoản khác
Then: chỉ tài khoản "nv1@example.com" được cập nhật, tài khoản khác và vai trò giữ nguyên
And: Khách hàng hoặc người chưa đăng nhập portal không mở được trang Tài khoản của tôi

## Dependencies
- **Upstream UC:** UC-02 Đăng nhập, UC-01 Đăng ký tài khoản, UC-06 Admin tạo tài khoản
- **Downstream UC:** UC-08 Khóa và mở khóa tài khoản
- **External Systems:** —

## Notes
- Developer chốt lại trong phiên này: hai trang Khách hàng và Nhân viên chỉ thuộc portal Nhân viên, giữ thiết kế sidebar hiện tại. Admin dùng trang và layout riêng.
- Nhân viên được sửa hồ sơ Khách hàng và chỉ xem tài khoản vai trò Nhân viên khác; không gồm Admin. Quyết định này thay các giới hạn xem/sửa cũ và quyết định trước đó về gộp Nhân viên + Admin.
- Endpoint Nhân viên: `/api/v1/identity/portal/customers` và `/api/v1/identity/portal/employees`, có `q` và `page`. Phạm vi vai trò cố định phía server, không lấy từ query.
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung).
- Admin không đặt lại mật khẩu cho người khác trong UC này (không có trong BR).
- Data model v2 (`specs/entity-model/data_model_v2.dbml`): vai trò lưu ở bảng `identity.role`; `identity.account` có `account_role_key`, mã `account_id` và thông tin cá nhân (không còn bảng hồ sơ riêng theo vai trò, đã chốt 21/11/2026).
- Kết thúc phiên khi đổi vai trò bằng cách xóa các dòng `identity.session` của tài khoản (BR-GIAIDOAN1, Constraints chung — Xác thực; data model v2.15, Q35, đã chốt 21/11/2026). Sửa thông tin mà không đổi vai trò thì không xóa phiên. Lỗi khi lưu (E5) thì transaction bị hủy, các phiên giữ nguyên.

### Quyết định đã chốt
- Dùng một nút Lưu cho hồ sơ và vai trò. Khi gửi cả hai thay đổi, chúng cùng thành công hoặc cùng được hoàn tác (đã chốt 24/11/2026).
- Admin chỉ quản lý tài khoản và gán vai trò cho tài khoản; mọi thao tác vận hành cửa hàng do Nhân viên thực hiện (đã chốt 15/11/2026).
- Nhân viên được xem/sửa hồ sơ Khách hàng với email chỉ xem, khóa và mở khóa Khách hàng theo UC-08 và xem đầy đủ hồ sơ của Nhân viên khác ở chế độ chỉ đọc (bổ sung quyền mở khóa 11/12/2026). Quyền đổi email trong portal và đổi vai trò thuộc Admin.
- Chỉ đổi vai trò qua lại giữa Nhân viên và Admin. Không đổi Khách hàng sang Nhân viên / Admin và không đổi Nhân viên / Admin sang Khách hàng; không tạo vai trò mới hoặc cấu hình quyền (đã chốt 20/11/2026, thay quyết định cho đổi sang mọi vai trò cùng ngày).
- Vai trò mới có hiệu lực ngay khi được đổi; nếu tài khoản đang đăng nhập thì bị đăng xuất (đã chốt 15/11/2026).
- Admin được tự đổi vai trò của mình; ràng buộc duy nhất là hệ thống luôn có ít nhất 1 Admin đang hoạt động (đã chốt 20/11/2026, data model v2, Q23b, Q24).
- Khi đổi một Admin đang Hoạt động thành Nhân viên, kiểm tra E4 trong cùng transaction với cập nhật vai trò và dùng cùng cơ chế khóa các dòng tài khoản Admin như UC-08. Hai luồng phải giữ ràng buộc ngay cả khi khóa và đổi vai trò diễn ra đồng thời (xem UC-08 AC-10).
- Mỗi tài khoản đúng 1 vai trò (đã chốt 20/11/2026, data model v2, Q17).
- Đổi vai trò thì tài khoản được cấp mã mới theo vai trò: `NV-` / `AD-<HỌ TÊN>-<YYYYMMDD ngày sinh>-<4 số>`, bộ đếm riêng cho từng tiền tố; mã cũ không dùng lại. Đây là trường hợp duy nhất mã tài khoản thay đổi (đã chốt 21/11/2026, data model v2, Q16, Q32).

### Giả định [GD]
- Việc xem và tìm danh sách tài khoản gộp vào UC này.
- Danh sách có phân trang; tìm theo họ tên, email hoặc số điện thoại.
- Admin sửa được thông tin mọi tài khoản.

## History
- v16 (2026-12-11): thêm luồng 1c — Nhân viên và Admin tự sửa hồ sơ của mình (trừ email) ở trang Tài khoản của tôi, mở từ menu người dùng trên header portal; thêm AC-21…AC-25; E6, AC-9, AC-19 loại trừ hồ sơ của chính mình (dev chốt 11/12/2026).
- v15 (2026-12-11): đồng bộ quyền Nhân viên mở khóa tài khoản Khách hàng theo UC-08.
- v14 (2026-12-02): Nhân viên được sửa hồ sơ Khách hàng với email chỉ xem và tra cứu đầy đủ hồ sơ Nhân viên ở chế độ chỉ đọc.
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt phạm vi quyền của Admin
- v3 (2026-11-15): chốt Admin chỉ gán vai trò (Nhân viên ↔ Admin), không tạo vai trò mới
- v4 (2026-11-15): chốt vai trò mới có hiệu lực ngay, tài khoản đang đăng nhập bị đăng xuất; thêm AC-9
- v5 (2026-11-15): theo ERD — tách account và hồ sơ theo vai trò; đổi vai trò chuyển hồ sơ giữa Employee và Admin; thêm E4, AC-10
- v6 (2026-11-20): cho đổi sang mọi vai trò (gồm Khách hàng ↔ Nhân viên/Admin); bỏ mô tả chuyển hồ sơ giữa các bảng (không dựa vào data model hiện tại); thêm E4 không để hệ thống hết Admin, AC-7, AC-8, AC-11, AC-12
- v7 (2026-11-20): theo data model v2 — Admin được tự đổi vai trò (4c, AC-11), chỉ chặn khi hết Admin đang hoạt động (E4, AC-13); đổi vai trò cấp mã mới (bước 7); thay E3 bằng yêu cầu ngày sinh khi đổi sang Nhân viên/Admin `[GD]`
- v8 (2026-11-20): chỉ đổi vai trò giữa Nhân viên và Admin — bỏ đổi Khách hàng ↔ Nhân viên/Admin (bước 4, 4a, 4b, E3, AC-7, AC-8 viết lại); bỏ giả định về ngày sinh và mã `KH-` khi đổi vai trò (không còn cần); AC-5 thêm mã mới
- v9 (2026-11-21): theo data model v2 — không còn bảng hồ sơ riêng; đổi vai trò cấp mã mới trên account (bước 7, 4a, Notes)
- v10 (2026-11-21): theo BR-GIAIDOAN1 v20 — kết thúc phiên khi đổi vai trò bằng `account_token_version` (bước 7, Notes)
- v11 (2026-11-21): theo BR-GIAIDOAN1 v21 — kết thúc phiên bằng xóa `identity.session` thay cho `account_token_version` (bước 7, Notes)
- v12 (2026-11-23): thêm quyền Nhân viên xem thông tin Khách hàng và dẫn chiếu thao tác khóa sang UC-08.
- v13 (2026-11-23): đồng bộ kiểm tra Admin hoạt động cuối cùng với UC-08 khi đổi vai trò và khóa đồng thời.
