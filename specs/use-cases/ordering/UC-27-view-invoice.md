# UC-27: Xem hóa đơn

## Metadata
- **ID:** UC-27
- **Module:** ordering
- **Liên quan tới BR:** BR-003
- **Status:** draft

## Actor
Khách hàng, Nhân viên

## Trigger
- Khách hàng bấm "Xem hóa đơn" trong chi tiết đơn đã giao thành công.
- Nhân viên mở danh sách hóa đơn tại `/portal/ordering/invoices` hoặc bấm mã hóa đơn trong chi tiết đơn.

## Preconditions
- Người xem đã đăng nhập.
- Đơn đã có hóa đơn (UC-26).

## Main Flow
1. Người xem mở hóa đơn.
2. Hệ thống kiểm tra quyền xem: Khách hàng chỉ xem hóa đơn của đơn mình; Nhân viên xem mọi hóa đơn.
3. Hệ thống hiển thị hóa đơn: mã hóa đơn, mã đơn, thời điểm xuất (giờ Asia/Ho_Chi_Minh), thông tin khách và nhận hàng, các dòng hàng (tên, phân loại/size, ảnh nếu snapshot có, số lượng, đơn giá, giảm giá, thành tiền), tạm tính, mức giảm, phí vận chuyển, tổng thanh toán, phương thức thanh toán, trạng thái thanh toán.
4. Hóa đơn chỉ đọc; không có thao tác sửa hoặc xóa.

## Alternative Flows
- **1a. Nhân viên xem danh sách hóa đơn:** hệ thống hiển thị danh sách hóa đơn của mọi khách, sắp xếp theo ngày xuất giảm dần, có phân trang. Mỗi dòng gồm: mã hóa đơn, mã đơn, khách, ngày xuất, tổng thanh toán, phương thức thanh toán. Nhân viên tìm bằng một ô tìm kiếm chung (partial match, không phân biệt hoa thường, trim từ khóa, mã đơn có hoặc không có dấu `#`): mã hóa đơn **hoặc** mã đơn **hoặc** tên khách **hoặc** số điện thoại. Nhân viên lọc đồng thời (AND với từ khóa) theo phương thức thanh toán (Tất cả / COD ở giai đoạn 1, thêm Chuyển khoản QR ở giai đoạn 2), theo khoảng thời gian ngày xuất hóa đơn (Tất cả / Hôm nay / 7 ngày / 30 ngày / 90 ngày / Tháng này / Tháng trước / Tùy chỉnh Từ–Đến; múi giờ `Asia/Ho_Chi_Minh`, bao gồm cả ngày kết thúc), và theo tổng thanh toán đã lưu trong snapshot hóa đơn (Tất cả / dưới 500.000đ / 500.000đ–dưới 1.000.000đ / 1.000.000đ–dưới 2.000.000đ / 2.000.000đ–dưới 5.000.000đ / từ 5.000.000đ / Tùy chỉnh Giá trị từ–đến; số nguyên VND không âm, min ≤ max, khoảng tùy chỉnh gồm cả hai biên; khoảng không hợp lệ không gửi yêu cầu). Đổi từ khóa hoặc bộ lọc hợp lệ thì về trang 1 và tự lọc phía server. Không có kết quả thì báo "Không tìm thấy hóa đơn phù hợp". Nhân viên chọn một hóa đơn để xem chi tiết.
  - **Bố cục bộ lọc:** hàng chính ổn định gồm ô tìm, Phương thức, Thời gian, Giá trị hóa đơn, nút Đặt lại bộ lọc (gọn). Vùng tùy chỉnh nằm **dưới** hàng chính: nhóm Từ ngày / Đến ngày chỉ khi Thời gian = Tùy chỉnh; nhóm Giá trị từ / Giá trị đến chỉ khi Giá trị = Tùy chỉnh; hai nhóm độc lập; không chọn Tùy chỉnh thì ẩn hết vùng phụ (không khoảng trắng thừa); không chèn field tùy chỉnh vào hàng chính.
  - **Clear khi rời Tùy chỉnh:** ẩn nhóm tương ứng; xóa giá trị và lỗi; không gửi `date_*` / `amount_*` tương ứng; Backend bỏ qua tham số tùy chỉnh sót khi preset ≠ `custom`.
  - **Ngày tùy chỉnh:** Từ ngày ≤ Đến ngày; cấm ngày tương lai (`Asia/Ho_Chi_Minh`); UI **DD/MM/YYYY**; query vẫn **YYYY-MM-DD**; chỉ lọc khi đủ và hợp lệ. Lỗi dưới nhóm ngày: `"Vui lòng nhập ngày theo định dạng DD/MM/YYYY."`; `"Từ ngày không được lớn hơn Đến ngày."`; `"Không được chọn ngày trong tương lai."`
  - **Giá trị tùy chỉnh:** số nguyên VND ≥ 0; từ ≤ đến. Cách nhập: gõ chữ số hoặc dán có dấu chấm nghìn kiểu Việt (ví dụ `1.500.000`); không nhập `đ`/thập phân trong ô; blur thì format lại nghìn Việt; `đ` là suffix bên phải ô. Placeholder cả hai ô: `VD: 500.000`. Backend nhận int thuần; debounce 300ms ô tiền và ô tìm. Lỗi dưới nhóm tiền: `"Giá trị không được là số âm."`; `"Vui lòng nhập số tiền nguyên hợp lệ."`; `"Giá trị từ không được lớn hơn Giá trị đến."`
  - **Đặt lại bộ lọc:** chỉ tab hóa đơn — xóa từ khóa/lọc/ngày/tiền/lỗi; ẩn vùng tùy chỉnh; xóa query param; trang 1; tải danh sách mặc định (`/portal/ordering/invoices`). Không reset tab danh sách đơn.
  - **Query của `GET /portal/ordering/invoices`:** `q`, `payment`, `preset`, `date_from`/`date_to` (YYYY-MM-DD), `amount_preset`, `amount_from`/`amount_to` (int), `sort`, `page`, `selected` (mã hóa đơn hoặc mã đơn).
  - Khi lọc, sắp xếp hoặc đổi trang, giữ hóa đơn đang xem nếu còn trên trang kết quả. Nếu không, chọn hóa đơn đầu trang. Nếu trang rỗng, để trống khung chi tiết. Liên kết trực tiếp có `selected` và không có `page` mở trang chứa hóa đơn, bỏ bộ lọc đang che hóa đơn nếu cần.

## Exceptions
- **E1. Khách xem hóa đơn của người khác:** hệ thống từ chối, báo không tìm thấy hóa đơn.
- **E2. Đơn chưa có hóa đơn:** hệ thống báo "Đơn chưa có hóa đơn"; nút "Xem hóa đơn" không hiển thị cho đơn chưa giao thành công.

## Postconditions
- Không thay đổi dữ liệu.

## Acceptance Criteria

### AC-1: Khách xem hóa đơn của mình
Given: đơn 7K3M9Q2X của khách A đã giao thành công và có hóa đơn
When: khách A bấm "Xem hóa đơn"
Then: hệ thống hiển thị hóa đơn với đủ thông tin như bước 3

### AC-2: Khách không xem được hóa đơn của người khác
Given: hóa đơn của đơn 4HZP8W1N thuộc khách B
When: khách A mở hóa đơn đó
Then: hệ thống báo không tìm thấy hóa đơn

### AC-3: Nhân viên xem mọi hóa đơn
Given: có hóa đơn của khách A và khách B
When: Nhân viên mở danh sách hóa đơn
Then: thấy hóa đơn của cả hai khách

### AC-4: Không có thao tác sửa
Given: người xem đang mở hóa đơn
When: người xem gửi yêu cầu sửa hoặc xóa hóa đơn
Then: hệ thống từ chối; hóa đơn không đổi

### AC-5: Đơn chưa giao thành công
Given: đơn B6TQ2R5D đang "Đang giao"
When: khách mở chi tiết B6TQ2R5D
Then: không có nút "Xem hóa đơn"

### AC-6: Tìm kiếm danh sách hóa đơn theo nhiều trường
Given: có hóa đơn HD-7K3M9Q2X của khách "Nguyễn Văn A" SĐT 0901234567 và hóa đơn HD-4HZP8W1N của khách khác
When: Nhân viên nhập từ khóa "0901234567" hoặc "Nguyễn" hoặc "7K3M9Q2X" hoặc "HD-7K3M9Q2X" trên danh sách hóa đơn
Then: danh sách chỉ còn hóa đơn khớp ít nhất một trong các trường mã hóa đơn, mã đơn, tên khách, SĐT

### AC-7: Lọc danh sách hóa đơn theo PTTT, thời gian xuất và tổng snapshot
Given: có nhiều hóa đơn COD với ngày xuất và tổng thanh toán snapshot khác nhau
When: Nhân viên chọn COD, khoảng thời gian "30 ngày gần đây" và khoảng tổng "1.000.000đ đến dưới 2.000.000đ"
Then: chỉ hiện hóa đơn thỏa đồng thời cả ba điều kiện; tổng dùng để lọc lấy từ snapshot hóa đơn, không tính lại từ giá catalog hiện tại
And: ở giai đoạn 2, áp dụng cùng quy tắc với hóa đơn QR
And: nếu hóa đơn đang mở rời kết quả, khung chi tiết chọn hóa đơn đầu trang hoặc để trống khi trang rỗng
And: khoảng tùy chỉnh không hợp lệ (âm, min > max, không phải số nguyên VND) không được gửi yêu cầu lọc

### AC-8: Vùng tùy chỉnh danh sách hóa đơn ẩn mặc định và độc lập
Given: Nhân viên mở danh sách hóa đơn với dropdown không phải Tùy chỉnh
When: trang tải
Then: không hiện nhóm ngày và nhóm tiền; hàng bộ lọc chính không bị thu hẹp
When: chọn Tùy chỉnh thời gian và/hoặc giá trị
Then: chỉ hiện nhóm tương ứng dưới hàng chính
When: rời Tùy chỉnh
Then: ẩn và xóa dữ liệu/lỗi/param của nhóm đó

### AC-9: Validation khoảng ngày và giá trị tùy chỉnh trên danh sách hóa đơn
Given: Nhân viên đang ở tab danh sách hóa đơn với Tùy chỉnh thời gian hoặc giá trị
When: Từ ngày > Đến ngày hoặc chọn ngày tương lai theo `Asia/Ho_Chi_Minh`
Then: hiện đúng thông báo dưới nhóm ngày và không gửi request lọc
When: nhập tiền âm, không nguyên, hoặc từ > đến
Then: hiện đúng thông báo dưới nhóm tiền và không gửi request lọc
And: ngày UI DD/MM/YYYY (API YYYY-MM-DD); tiền placeholder `VD: 500.000`, nhập chữ số/dán chấm nghìn, hiển thị Việt + suffix `đ`; Backend nhận int; debounce 300ms ô tiền

### AC-10: Đặt lại bộ lọc danh sách hóa đơn
Given: Nhân viên đã nhập từ khóa/lọc/khoảng tùy chỉnh trên tab hóa đơn
When: bấm Đặt lại bộ lọc
Then: về mặc định tab hóa đơn (ẩn vùng tùy chỉnh, trang 1) và tải lại danh sách mặc định
And: không đổi bộ lọc tab danh sách đơn

## Dependencies
- **Upstream UC:** UC-26 Tự xuất hóa đơn, UC-21 Theo dõi đơn hàng
- **Downstream UC:** Không có
- **External Systems:** Không có

## Notes
- BR-GIAIDOAN1: khách và nhân viên chỉ xem hóa đơn (đã chốt 20/11/2026).
- Áp dụng constraint cache danh sách (BR-GIAIDOAN1, Constraints chung) cho danh sách hóa đơn của Nhân viên: portal danh sách hóa đơn trả `Cache-Control: no-store`; tìm kiếm, lọc, sắp xếp và phân trang thực hiện phía server, không tải toàn bộ hóa đơn về trình duyệt để lọc.
- Portal Nhân viên: trang chi tiết hóa đơn dùng Base Layout quản trị; dữ liệu chỉ đọc từ snapshot UC-26 (không lấy giá/ảnh/địa chỉ/trạng thái thanh toán hiện tại của catalog hoặc đơn).
- Danh sách hóa đơn không có bộ lọc trạng thái đơn hàng hoặc trạng thái thanh toán (mọi hóa đơn thuộc đơn đã giao thành công).

### Quyết định đã chốt
- Admin chỉ quản lý tài khoản và gán vai trò cho tài khoản; mọi thao tác vận hành cửa hàng do Nhân viên thực hiện (đã chốt 15/11/2026). Admin không xem hóa đơn.
- Snapshot hóa đơn gồm trạng thái thanh toán và URL ảnh từng dòng (nếu có) tại lúc xuất (đồng bộ UC-26).
- Nhân viên có trang danh sách hóa đơn: mới nhất trước, phân trang; mỗi dòng có mã hóa đơn, mã đơn, khách, ngày xuất, tổng thanh toán, phương thức thanh toán; tìm OR theo mã hóa đơn, mã đơn, tên khách, SĐT; lọc AND theo phương thức thanh toán, ngày xuất (`invoice_created_date`, `Asia/Ho_Chi_Minh`) và tổng thanh toán trong snapshot hóa đơn (đã chốt 01/12/2026).
- UI bộ lọc danh sách hóa đơn đồng bộ danh sách đơn về vùng tùy chỉnh thời gian/giá trị: hàng chính + vùng tùy chỉnh bên dưới; clear khi rời Tùy chỉnh; cấm ngày tương lai; DD/MM/YYYY UI / YYYY-MM-DD API; format tiền Việt + `đ`; debounce 300ms ô tìm và ô tiền; copy lỗi thống nhất; Đặt lại chỉ tab hóa đơn; contract query không đổi (đã chốt 01/12/2026).
- Danh sách hóa đơn **không** dùng dropdown Thanh toán kết hợp (method+status) của UC-23; lọc phương thức theo phạm vi từng giai đoạn như 1a; không lọc `payment_status` trên list HĐ (đã chốt 01/12/2026).
- Panel chi tiết hóa đơn của Nhân viên: mỗi dòng hàng có ảnh thu nhỏ 40×40 bên trái tên, lấy từ URL ảnh trong snapshot. Snapshot không có ảnh hoặc ảnh tải lỗi thì hiện ô placeholder 40×40. Ảnh và placeholder ẩn khi in hóa đơn (đã chốt 07/12/2026).

### Giả định [GD]
- Cách kỹ thuật hiển thị DD/MM/YYYY (ví dụ dual-input text + `type=date` ẩn, không thư viện date picker mới) do triển khai chọn, miễn AC-9 đạt.

## History
- v1 (2026-11-15): initial
- v2 (2026-11-15): chốt Admin không xem hóa đơn
- v3 (2026-11-20): đồng bộ BR-GIAIDOAN1 — chốt khách và Nhân viên chỉ xem hóa đơn; mã đơn ví dụ theo định dạng Crockford Base32
- v4 (2026-12-01): hiển thị trạng thái thanh toán và ảnh dòng hàng từ snapshot; làm rõ portal Nhân viên chỉ đọc snapshot.
- v5 (2026-12-01): chốt 1a — tìm OR mã HĐ/mã đơn/tên/SĐT; lọc AND PTTT, thời gian xuất, tổng snapshot; thêm AC-6, AC-7.
- v6 (2026-12-01): danh sách hóa đơn hiển thị thêm cột phương thức thanh toán.
- v7 (2026-12-01): UI bộ lọc 2 tầng; clear khi rời Tùy chỉnh; cấm ngày tương lai; DD/MM/YYYY UI; format tiền + debounce; copy lỗi; AC-8 → AC-10.
- v7.1 (2026-12-01): làm rõ cách nhập tiền và placeholder `VD: 500.000`.
- v7.2 (2026-12-01): ghi rõ list HĐ không dùng dropdown Thanh toán kết hợp UC-23; không lọc payment_status trên list.
- v8 (2026-12-07): panel chi tiết hóa đơn Nhân viên hiện ảnh thu nhỏ 40×40 từ snapshot, placeholder 40×40 khi không có ảnh hoặc ảnh lỗi; ẩn ảnh khi in.
- v9 (2026-12-08): dùng `/admin/invoices` cho danh sách và đồng bộ khung chi tiết với trang kết quả.
- v10 (2026-12-09): nghiệm thu hóa đơn COD ở giai đoạn 1, bổ sung ca lọc và xem hóa đơn QR ở giai đoạn 2.
