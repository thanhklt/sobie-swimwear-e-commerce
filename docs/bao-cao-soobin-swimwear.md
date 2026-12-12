# BÁO CÁO ĐỒ ÁN

## HỌC PHẦN: CÔNG NGHỆ PHẦN MỀM

### ĐỀ TÀI: XÂY DỰNG WEBSITE THƯƠNG MẠI ĐIỆN TỬ BÁN ĐỒ BƠI SOBIE

**TRƯỜNG ĐẠI HỌC SÀI GÒN**  
**KHOA CÔNG NGHỆ THÔNG TIN**

**Giảng viên hướng dẫn:** ........................................................  
**Sinh viên thực hiện:**  
........................................................................................  
........................................................................................  
........................................................................................

TP. Hồ Chí Minh, năm 2026

---

# LỜI CAM ĐOAN

Chúng em xin cam đoan báo cáo đồ án “Xây dựng website thương mại điện tử bán đồ bơi Sobie” được thực hiện trong quá trình học tập học phần Công nghệ phần mềm. Nội dung mô tả hệ thống được tổng hợp từ đặc tả nghiệp vụ, mã nguồn, mô hình dữ liệu và tài liệu kỹ thuật của dự án. Các thông tin về nhóm thực hiện và giảng viên hướng dẫn sẽ được bổ sung trước khi nộp.

Nhóm thực hiện đề tài

---

# MỤC LỤC

> Mục lục tự động lấy từ các tiêu đề Heading 1–3. Trong Word, chọn toàn bộ mục lục và nhấn F9 để cập nhật số trang sau khi chỉnh sửa.

# DANH MỤC HÌNH

Danh mục này liệt kê các hình mockup được nhúng. Các sơ đồ nghiệp vụ và kiến trúc trong nội dung hiện được giữ ở dạng mã Mermaid để có thể hiệu chỉnh từ nguồn; cần kết xuất thành ảnh khi cần bản in hoàn thiện.

1. Hình 4.1. Mockup trang chủ storefront Sobie
2. Hình 4.2. Mockup đăng nhập và các bước đăng ký
3. Hình 4.3. Mockup trang chi tiết sản phẩm
4. Hình 4.4. Mockup quản lý danh mục ở portal Nhân viên

# DANH MỤC BẢNG

Các bảng nội dung được đánh số theo chương và mục đích sử dụng như sau:

1. Bảng 2.1. Hoạt động chính của cửa hàng trong phạm vi hệ thống
2. Bảng 2.2. Vai trò và trách nhiệm người dùng
3. Bảng 3.1. Yêu cầu chức năng theo nhóm nghiệp vụ
4. Bảng 4.1. Nhóm bảng dữ liệu tiêu biểu
5. Bảng 4.2. Module và trách nhiệm chính
6. Bảng 5.1. Công nghệ sử dụng

# DANH MỤC TỪ VIẾT TẮT

| Từ viết tắt | Giải thích |
|---|---|
| API | Application Programming Interface – giao diện lập trình ứng dụng |
| BR | Business Requirement – yêu cầu nghiệp vụ |
| COD | Cash on Delivery – thanh toán khi nhận hàng |
| ERD | Entity Relationship Diagram – sơ đồ thực thể liên kết |
| FR | Functional Requirement – yêu cầu chức năng |
| HTMX | Thư viện hỗ trợ tương tác HTML qua HTTP |
| ORM | Object-Relational Mapping – ánh xạ đối tượng và quan hệ dữ liệu |
| PostgreSQL | Hệ quản trị cơ sở dữ liệu quan hệ mã nguồn mở |
| SSR | Server-Side Rendering – kết xuất giao diện tại máy chủ |
| UC | Use Case – ca sử dụng |
| VND | Việt Nam đồng |

---

# CHƯƠNG 1: TỔNG QUAN BÀI TOÁN

## 1.1. Giới thiệu

Thương mại điện tử giúp cửa hàng giới thiệu sản phẩm, tiếp nhận đơn đặt hàng và quản lý các hoạt động bán hàng trên một nền tảng trực tuyến. Với sản phẩm đồ bơi, khách hàng cần xem hình ảnh, thông tin, bảng size, giá và tình trạng tồn theo từng size trước khi quyết định mua. Cửa hàng đồng thời cần quản lý danh mục sản phẩm, khuyến mãi, tồn kho, đơn hàng và trạng thái giao nhận một cách nhất quán.

Đề tài “Xây dựng website thương mại điện tử bán đồ bơi Sobie” xây dựng một ứng dụng web hỗ trợ hoạt động bán hàng trực tuyến cho một cửa hàng giả định. Hệ thống cung cấp storefront cho khách hàng và portal nghiệp vụ cho Nhân viên, cùng khu vực quản trị tài khoản dành cho Admin. Các nghiệp vụ được tổ chức thành các module độc lập trong một ứng dụng modular monolith.

## 1.2. Mục tiêu và phạm vi đề tài

### 1.2.1. Mục tiêu

- Xây dựng website cho phép khách xem, tìm kiếm và chọn sản phẩm đồ bơi theo size.
- Hỗ trợ giỏ hàng, tính khuyến mãi và đặt hàng COD.
- Hỗ trợ Nhân viên quản lý sản phẩm, khuyến mãi, nhà cung cấp, nhập kho, đơn hàng và giao nhận mô phỏng.
- Hỗ trợ Admin quản lý tài khoản và phân quyền theo ba vai trò cố định.
- Tập trung dữ liệu nghiệp vụ trong PostgreSQL, bảo đảm các thay đổi tồn kho và đơn hàng được thực hiện nhất quán.
- Cung cấp dashboard giúp Nhân viên theo dõi doanh thu, lợi nhuận gộp, đơn hàng và tồn kho.

### 1.2.2. Phạm vi đề tài

Hệ thống hướng đến mô hình một cửa hàng, một kho và một kênh bán trực tuyến. Các nhóm người dùng gồm Khách hàng, Nhân viên và Admin. Khách vãng lai có thể duyệt sản phẩm và dùng giỏ tạm; cần đăng nhập để đặt hàng.

**Chức năng thuộc giai đoạn 1:**

- Đăng ký khách hàng bằng email OTP hoặc Google; đăng nhập, đăng xuất, quản lý hồ sơ và phiên đăng nhập.
- Hiển thị trang chủ, danh mục, tìm kiếm, chi tiết sản phẩm và các trang thông tin.
- Quản lý sản phẩm, biến thể theo size, giá bán theo size, danh mục, bộ sưu tập và thư viện ảnh.
- Quản lý giỏ hàng và danh sách yêu thích.
- Tạo đơn COD, theo dõi/hủy đơn theo điều kiện nghiệp vụ, xác nhận đơn, bàn giao cho vận chuyển mô phỏng và xuất hóa đơn khi giao thành công.
- Quản lý khuyến mãi theo sản phẩm, theo hóa đơn và voucher.
- Quản lý nhà cung cấp, phiếu nhập, tồn kho và giá vốn.
- Dashboard và báo cáo dành cho Nhân viên.

**Ngoài phạm vi giai đoạn 1 hoặc dành cho giai đoạn sau:**

- Đặt đơn thanh toán QR, VietQR, đối soát giao dịch SePay và tự hủy đơn QR quá hạn.
- Đánh giá sản phẩm, quên mật khẩu, email marketing, chatbot AI.
- Đổi/trả hàng theo yêu cầu khách, hoàn tiền điện tử, hóa đơn VAT và kết nối hãng vận chuyển thật.
- Nhiều kho/chi nhánh, POS, bán trên sàn thương mại điện tử, đa ngôn ngữ.
- Tạo vai trò tùy chỉnh và cấu hình quyền linh hoạt.

## 1.3. Kết chương 1

Chương này xác định đề tài là website thương mại điện tử cho cửa hàng đồ bơi giả định Sobie. Phạm vi giai đoạn 1 tập trung vào trải nghiệm mua hàng COD, quản lý sản phẩm và khuyến mãi, vận hành kho, xử lý đơn và giao hàng mô phỏng. Một số chức năng thanh toán và mở rộng được tách sang giai đoạn sau để giữ phạm vi đồ án rõ ràng.

---

# CHƯƠNG 2: GIỚI THIỆU DOANH NGHIỆP

## 2.1. Giới thiệu chung về doanh nghiệp

### 2.1.1. Giới thiệu Sobie

Sobie là cửa hàng đồ bơi trực tuyến giả định được dùng làm bối cảnh nghiệp vụ cho đồ án. Trong phạm vi hệ thống, cửa hàng kinh doanh sản phẩm đồ bơi có nhiều size, tổ chức sản phẩm theo danh mục và bộ sưu tập, áp dụng khuyến mãi, tiếp nhận đơn trực tuyến và quản lý hàng hóa tại một kho.

Thông tin pháp lý, địa chỉ kinh doanh, quy mô nhân sự thực tế và lịch sử thành lập chưa được nêu trong tài liệu dự án; báo cáo không giả định các thông tin này.

### 2.1.2. Các hoạt động chính

| Hoạt động | Nội dung |
|---|---|
| Trưng bày sản phẩm | Hiển thị sản phẩm, ảnh, size, giá, tình trạng hàng và nội dung tư vấn/chính sách. |
| Tiếp nhận đơn | Khách chọn biến thể, thêm vào giỏ, nhập thông tin nhận hàng và đặt COD. |
| Quản lý khuyến mãi | Nhân viên tạo chương trình theo sản phẩm, hóa đơn hoặc voucher. |
| Quản lý kho | Quản lý nhà cung cấp, lập và xác nhận phiếu nhập, theo dõi số lượng tồn và giá vốn theo biến thể. |
| Xử lý đơn hàng | Nhân viên xác nhận, hủy khi đủ điều kiện và bàn giao đơn cho trang giả lập vận chuyển. |
| Giao nhận | Simulator cập nhật nhận hàng, giao thành công hoặc giao không thành công; hệ thống phản ánh lại trạng thái đơn. |
| Báo cáo | Dashboard tổng hợp doanh thu, lợi nhuận gộp, trạng thái đơn, sản phẩm bán chạy, tồn thấp và tiền nhập hàng. |

### 2.1.3. Mô hình tổ chức trong phạm vi đề tài

Mô hình tổ chức dưới đây là mô hình nghiệp vụ phục vụ đồ án, không phải sơ đồ nhân sự pháp lý của một doanh nghiệp có thật.

```mermaid
flowchart TD
    A[Admin] -->|Quản lý tài khoản, phân quyền| S[Website Sobie]
    E[Nhân viên] -->|Vận hành sản phẩm, kho, đơn, khuyến mãi, báo cáo| S
    C[Khách hàng] -->|Duyệt, mua hàng, theo dõi đơn| S
    S -->|Cập nhật trạng thái qua HTTP và token| SH[Shipping Simulator]
```

### 2.1.4. Vai trò và trách nhiệm

| Nhóm người dùng | Trách nhiệm trong hệ thống |
|---|---|
| Admin | Tạo tài khoản, sửa thông tin, gán vai trò Nhân viên/Admin, khóa hoặc mở khóa tài khoản theo quy tắc. |
| Nhân viên | Quản lý khách hàng, sản phẩm, biến thể, taxonomy, khuyến mãi, nhà cung cấp, phiếu nhập, đơn hàng, giao nhận và dashboard. |
| Khách hàng | Đăng ký, quản lý hồ sơ, duyệt sản phẩm, sử dụng giỏ hàng/wishlist, đặt COD, theo dõi đơn và xem hóa đơn. |
| Khách vãng lai | Duyệt sản phẩm và dùng giỏ cục bộ; đăng nhập trước khi đặt hàng. |
| Shipping Simulator | Nhận danh sách đơn cần xử lý và gửi trạng thái giao hàng về website; không cần đăng nhập người dùng. |

## 2.2. Kết chương 2

Sobie được mô hình hóa như một cửa hàng trực tuyến quy mô đơn giản. Hệ thống phân tách quyền Admin, Nhân viên và Khách hàng, đồng thời mô phỏng một phần tương tác với đơn vị giao nhận để trình diễn vòng đời đơn hàng.

---

# CHƯƠNG 3: PHÂN TÍCH HỆ THỐNG THÔNG TIN

## 3.1. Mô tả bài toán nghiệp vụ

Một giao dịch mua hàng bắt đầu khi khách xem sản phẩm và lựa chọn size. Hệ thống cần kiểm tra trạng thái bán, giá và tồn của biến thể để tránh đặt sản phẩm không còn hợp lệ. Trong checkout, hệ thống tính giá sau khuyến mãi sản phẩm, sau đó so sánh ưu đãi theo hóa đơn với voucher để chọn mức giảm phù hợp. Phí vận chuyển được cấu hình cố định.

Khách đặt hàng bằng COD trong giai đoạn 1. Khi xác nhận đặt, hệ thống kiểm tra lại giỏ, dữ liệu sản phẩm, tồn kho và báo giá trong transaction. Nếu hợp lệ, đơn được tạo và lượng hàng tương ứng được trừ khỏi kho. Nhân viên xử lý đơn, bàn giao cho simulator. Giao thành công làm phát sinh hóa đơn; giao thất bại khiến hàng được cộng lại kho theo quy tắc hệ thống.

Ở nghiệp vụ nhập kho, Nhân viên lập phiếu nhập nháp gồm nhà cung cấp, biến thể, số lượng và giá nhập. Khi xác nhận, hệ thống cập nhật tồn và giá vốn bình quân gia quyền theo biến thể. Dashboard sử dụng các dữ liệu giao dịch đã ghi nhận để tổng hợp kết quả hoạt động.

## 3.2. Sơ đồ hoạt động

### 3.2.1. Luồng đặt hàng COD

```mermaid
flowchart TD
    A([Khách mở cửa hàng]) --> B[Xem/tìm sản phẩm]
    B --> C[Chọn size và thêm giỏ]
    C --> D{Đã đăng nhập?}
    D -- Chưa --> E[Đăng nhập hoặc đăng ký]
    D -- Rồi --> F[Mở checkout]
    E --> F
    F --> G[Nhập thông tin nhận hàng]
    G --> H[Hệ thống tính giá và ưu đãi]
    H --> I{Dữ liệu và tồn còn hợp lệ?}
    I -- Không --> J[Thông báo và cập nhật giỏ/báo giá]
    J --> B
    I -- Có --> K[Tạo đơn COD trong transaction]
    K --> L[Trừ tồn, lưu đơn và lịch sử]
    L --> M([Hiển thị đặt hàng thành công])
```

### 3.2.2. Luồng xử lý và giao đơn

```mermaid
flowchart LR
    A[Chưa xử lý] -->|Nhân viên xác nhận| B[Đã xác nhận]
    B -->|Bàn giao| C[Chờ lấy hàng]
    C -->|Simulator nhận hàng| D[Đang giao]
    D -->|Đã giao| E[Giao thành công]
    E --> F[Tự xuất hóa đơn]
    D -->|Giao thất bại| G[Giao không thành công]
    G --> H[Cộng lại tồn kho]
    A -->|Khách/Nhân viên hủy đủ điều kiện| X[Đã hủy]
    B -->|Nhân viên hủy| X
    C -->|Nhân viên hủy trước khi lấy hàng| X
    X --> H
```

### 3.2.3. Luồng nhập hàng

```mermaid
flowchart TD
    A[Nhân viên chọn nhà cung cấp] --> B[Lập phiếu nhập nháp]
    B --> C[Thêm biến thể, số lượng, giá nhập]
    C --> D{Xác nhận nhập?}
    D -- Không --> E[Giữ phiếu nháp, tồn không đổi]
    D -- Có --> F[Kiểm tra phiếu và dữ liệu hiện hành]
    F --> G{Hợp lệ?}
    G -- Không --> H[Trả lỗi, không ghi nhận]
    G -- Có --> I[Transaction cập nhật phiếu, tồn và giá vốn]
    I --> J([Phiếu đã xác nhận])
```

## 3.3. Sơ đồ phân rã chức năng

```mermaid
flowchart TD
    A[Sobie E-commerce]
    A --> B[Định danh và tài khoản]
    A --> C[Catalog và storefront]
    A --> D[Giỏ hàng và wishlist]
    A --> E[Đơn hàng và hóa đơn]
    A --> F[Khuyến mãi]
    A --> G[Kho và nhà cung cấp]
    A --> H[Vận chuyển mô phỏng]
    A --> I[Dashboard và báo cáo]
    B --> B1[Đăng ký/đăng nhập]
    B --> B2[Hồ sơ/phiên]
    B --> B3[Quản lý tài khoản]
    C --> C1[Trang chủ/tìm kiếm/chi tiết]
    C --> C2[Sản phẩm/biến thể/giá]
    C --> C3[Danh mục/bộ sưu tập]
    E --> E1[Checkout COD]
    E --> E2[Theo dõi/hủy/xác nhận]
    E --> E3[Bàn giao/giao hàng/hóa đơn]
```

## 3.4. Kết chương 3

Phân tích nghiệp vụ cho thấy trọng tâm của hệ thống là liên kết trải nghiệm mua hàng với tồn kho, khuyến mãi và xử lý đơn. Các thao tác thay đổi dữ liệu quan trọng được ràng buộc bằng transaction để tránh tình trạng đơn hàng, số lượng tồn hoặc ưu đãi không khớp nhau.

---

# CHƯƠNG 4: PHÂN TÍCH THIẾT KẾ HỆ THỐNG

## 4.1. Mô hình dữ liệu

### 4.1.1. Sơ đồ thực thể liên kết (ERD)

Mô hình dữ liệu được tổ chức theo các schema PostgreSQL tương ứng với module. Khóa chính sử dụng UUID; các bảng nghiệp vụ có mã tự nhiên do hệ thống cấp. Tiền lưu theo numeric nguyên VND và được ánh xạ sang Decimal; thời gian lưu theo timestamptz UTC.

Các nhóm thực thể chính:

- **identity:** role, account, session.
- **catalog:** category, collection, gender, size, product, product_collection, variant, gallery. Tồn kho và giá vốn hiện được lưu trên variant thuộc catalog.
- **shopping:** cart, cart_item, cart_merge, wishlist, wishlist_item.
- **ordering:** payment method, order, order_detail, order_status_history, invoice, invoice_job.
- **promotion:** promotion và các liên kết theo sản phẩm, hóa đơn, voucher.
- **inventory:** supplier, goods_receipt, goods_receipt_detail.
- **payment:** bank_transaction dành cho giai đoạn thanh toán chuyển khoản.

Nguồn mô hình quan hệ chuẩn của dự án là [data_model_v2.dbml](../specs/entity-model/data_model_v2.dbml). Bản báo cáo này trình bày các nhóm bảng trong bảng từ điển dữ liệu tóm tắt; chưa nhúng hình ERD kết xuất từ DBML.

### 4.1.2. Từ điển dữ liệu tóm tắt

| Nhóm bảng | Bảng tiêu biểu | Mục đích |
|---|---|---|
| Tài khoản | identity.account, identity.role, identity.session | Lưu vai trò, thông tin tài khoản và phiên đăng nhập. |
| Sản phẩm | catalog.product, catalog.variant, catalog.gallery | Lưu thông tin sản phẩm, size, giá bán, ảnh, tồn và giá vốn. |
| Mua sắm | shopping.cart, cart_item, wishlist, wishlist_item | Lưu giỏ đã đăng nhập, dòng giỏ và sản phẩm yêu thích. |
| Đơn hàng | ordering.order, order_detail, order_status_history, invoice | Lưu đơn, snapshot giá/địa chỉ, lịch sử trạng thái và hóa đơn. |
| Khuyến mãi | promotion.promotion, product_promotion, order_promotion, code_promotion | Lưu chương trình giảm giá và voucher. |
| Kho | inventory.supplier, goods_receipt, goods_receipt_detail | Lưu nhà cung cấp và chứng từ nhập; tồn/giá vốn trên biến thể catalog. |

## 4.2. Yêu cầu hệ thống

### 4.2.1. Yêu cầu chức năng

| Mã nhóm | Yêu cầu |
|---|---|
| FR-01 | Đăng ký khách hàng qua email OTP hoặc Google; đăng nhập/đăng xuất và quản lý phiên. |
| FR-02 | Quản lý hồ sơ khách hàng, đổi mật khẩu và quản lý tài khoản theo quyền. |
| FR-03 | Hiển thị trang chủ, danh mục, tìm kiếm, chi tiết và trang thông tin. |
| FR-04 | Quản lý sản phẩm, biến thể size, giá bán, danh mục, bộ sưu tập và ảnh. |
| FR-05 | Quản lý giỏ hàng khách vãng lai/đăng nhập và wishlist. |
| FR-06 | Tính ưu đãi sản phẩm, hóa đơn và voucher theo quy tắc chọn mức giảm tốt nhất. |
| FR-07 | Tạo đơn COD, theo dõi, hủy, xác nhận, giao nhận mô phỏng và hóa đơn. |
| FR-08 | Quản lý nhà cung cấp, phiếu nhập, tồn kho và giá vốn biến thể. |
| FR-09 | Cung cấp dashboard và thống kê cho Nhân viên. |
| FR-10 | Gửi email phục vụ đăng ký; hỗ trợ ứng dụng simulator vận chuyển qua HTTP. |

### 4.2.2. Yêu cầu phi chức năng

- **Kiến trúc:** luồng xử lý theo Route → Service → Repository → Database; modular monolith với ranh giới module.
- **Bảo mật:** cấu hình và secret lấy từ biến môi trường; session cookie HttpOnly, Secure, SameSite=Lax; kiểm tra Origin trên request ghi; giới hạn truy cập theo vai trò.
- **Toàn vẹn dữ liệu:** tạo đơn, áp ưu đãi và cập nhật tồn kho trong transaction; tồn không âm.
- **Tiền tệ:** số nguyên VND/Decimal, làm tròn ROUND_HALF_UP; không dùng float cho phép tính tài chính.
- **Thời gian:** lưu UTC bằng timestamptz; định dạng múi giờ Việt Nam khi hiển thị/báo cáo.
- **Cache:** chỉ cache một số dữ liệu catalog công khai ở Redis; dữ liệu riêng theo phiên không cache; fallback PostgreSQL khi cache lỗi.
- **Giao diện:** HTML render phía server với FastAPI, Jinja và HTMX; file CSS/JavaScript được phục vụ tĩnh.

## 4.3. Kiến trúc hệ thống

### 4.3.1. Kiến trúc tổng quát

```mermaid
flowchart LR
    U[Trình duyệt] -->|HTTP/HTML, HTMX| R[FastAPI Routes]
    R --> S[Services]
    S --> P[Repositories]
    P --> DB[(PostgreSQL 16)]
    S --> C[(Redis)]
    S --> M[SMTP / Google OAuth / Cloudflare R2]
    SH[Shipping Simulator] -->|HTTP + token| R
    R --> T[Jinja templates]
    T --> U
```

### 4.3.2. Phân tầng và module

| Module | Trách nhiệm chính |
|---|---|
| identity | Tài khoản, vai trò, đăng ký, xác thực và phiên. |
| catalog | Trang bán hàng, sản phẩm, biến thể, taxonomy, giá, tồn và giá vốn. |
| shopping | Giỏ hàng và danh sách yêu thích. |
| ordering | Checkout, đơn hàng, trạng thái, hủy và hóa đơn. |
| payment | Hỗ trợ đối soát chuyển khoản thuộc giai đoạn 2. |
| promotion | Khuyến mãi, voucher và tính giảm giá. |
| inventory | Nhà cung cấp, phiếu nhập và nghiệp vụ nhập kho. |
| shipping | Bàn giao và tích hợp simulator vận chuyển. |
| reporting | Dashboard, báo cáo và dữ liệu bán chạy trang chủ. |
| notification | Gửi email, không có bảng nghiệp vụ riêng. |

Các module không truy cập trực tiếp repository hoặc bảng của module khác; giao tiếp qua giao diện công khai/facade theo thiết kế dự án. Một số refactor ranh giới facade được ghi nhận là công việc tồn đọng trong AGENTS.md.

## 4.4. Use case và vai trò

Đặc tả dự án có 40 use case liên tục từ UC-01 đến UC-40. Nhóm use case chính gồm định danh (UC-01–08), catalog (UC-09–17), giỏ hàng và đặt hàng (UC-18–27, UC-38), khuyến mãi (UC-28–31), kho (UC-32–35, UC-39), vận chuyển (UC-36, UC-40) và dashboard (UC-37). UC đặt QR và đối soát SePay thuộc giai đoạn 2.

## 4.5. Route/API và sơ đồ sequence

Ứng dụng dùng FastAPI routes cho điều hướng web/HTTP, phần lớn giao diện được render thành HTML phía server. Các route được đăng ký tại `app/main.py`; logic nghiệp vụ nằm trong service; truy cập dữ liệu nằm trong repository. Simulator giao tiếp với route của website qua HTTP và token dùng chung.

Tài liệu dự án có 104 tệp sơ đồ sequence dưới `docs/sequence/`, bao phủ các endpoint và luồng nghiệp vụ. Các luồng đăng ký/đăng nhập, thao tác giỏ hàng, checkout COD, xử lý đơn, nhập kho, khuyến mãi và dashboard được mô tả trong các tệp này. Báo cáo không chép toàn bộ sequence vào nội dung chính để giữ phần phân tích ở mức tổng quan; danh sách đầy đủ có thể tra cứu trong thư mục nguồn.

## 4.6. Giao diện hệ thống

Các khu vực giao diện theo vai trò được mô tả như sau:

- **Khách hàng:** trang chủ, tìm kiếm/danh mục, chi tiết sản phẩm, giỏ, checkout, đơn hàng và hóa đơn.
- **Nhân viên:** trang tổng quan, khách hàng, catalog, khuyến mãi, nhà cung cấp, phiếu nhập, đơn hàng, giao nhận, dashboard và báo cáo.
- **Admin:** danh sách/tạo/sửa tài khoản, phân vai trò, khóa/mở khóa.
- **Shipping Simulator:** danh sách đơn chờ lấy/đang giao và các nút cập nhật trạng thái.

Các hình dưới đây là **mockup thiết kế** lưu trong repo, dùng minh họa định hướng giao diện. Chúng không phải ảnh chụp ứng dụng đang chạy và không được xem là bằng chứng rằng mọi chi tiết trong ảnh đã được triển khai. Nguồn hiện tại chưa cung cấp ảnh chụp runtime đã xác nhận; nếu cần minh họa trạng thái thực tế, nhóm có thể bổ sung ảnh từ môi trường demo sau khi kiểm tra và che dữ liệu cá nhân.

**Hình 4.1. Mockup trang chủ storefront Sobie**

![Mockup trang chủ Sobie](design/home-mockup.webp)

**Hình 4.2. Mockup đăng nhập và các bước đăng ký**

![Mockup đăng nhập và đăng ký](design/auth-mockup-login-register1.webp)

**Hình 4.3. Mockup trang chi tiết sản phẩm**

![Mockup trang chi tiết sản phẩm](design/product-detail-desktop.webp)

**Hình 4.4. Mockup quản lý danh mục ở portal Nhân viên**

![Mockup quản lý danh mục](design/danh-muc-nhan-vien/b-loc-nhanh-thao-tac-hang-loat.png)

## 4.7. Kết chương 4

Thiết kế kết hợp dữ liệu quan hệ theo schema module với kiến trúc ứng dụng một khối chia module nghiệp vụ. Phân tầng giúp tách tiếp nhận request, logic nghiệp vụ và truy cập dữ liệu; transaction bảo vệ các luồng nhạy cảm như đặt hàng và nhập kho. Giao diện SSR giúp cùng một backend phục vụ trang HTML và các tương tác HTMX.

---

# CHƯƠNG 5: HƯỚNG DẪN CÀI ĐẶT VÀ SỬ DỤNG HỆ THỐNG

## 5.1. Môi trường và công nghệ

### 5.1.1. Công nghệ sử dụng

| Thành phần | Công nghệ | Vai trò |
|---|---|---|
| Backend/web | Python 3.11+, FastAPI, Uvicorn | Khởi chạy ứng dụng và xử lý HTTP. |
| Giao diện | Jinja, HTML, HTMX, CSS, JavaScript | Render trang tại server và cập nhật từng phần. |
| Kiểm tra dữ liệu/cấu hình | Pydantic, pydantic-settings | Kiểm tra schema và nạp cấu hình môi trường. |
| ORM/kết nối DB | SQLModel, SQLAlchemy Async, asyncpg | Truy cập PostgreSQL bất đồng bộ. |
| Cơ sở dữ liệu | PostgreSQL 16 | Lưu dữ liệu nghiệp vụ. |
| Cache | Redis 7.4 | Lưu một số dữ liệu catalog và hỗ trợ luồng phiên/đăng ký. |
| OAuth/email | Authlib, SMTP | Đăng nhập Google và gửi thư OTP. |
| Ảnh | Pillow, boto3, Cloudflare R2 (nếu cấu hình) | Xử lý/tải ảnh sản phẩm. |
| Xuất dữ liệu | openpyxl, fpdf2 | Hỗ trợ bảng tính và tài liệu PDF trong các chức năng liên quan. |
| Hạ tầng | Docker Compose | Khởi chạy PostgreSQL và Redis cho môi trường local. |
| Kiểm thử | pytest, pytest-playwright | Kiểm thử nghiệp vụ và giao diện trình duyệt. |

### 5.1.2. Yêu cầu phần mềm/phần cứng

Yêu cầu cài đặt đã xác định được từ cấu hình dự án gồm Python 3.11 trở lên, Poetry, Docker Desktop/Docker Compose, trình duyệt hiện đại, PostgreSQL 16 và Redis 7.4 (hai dịch vụ sau có thể chạy bằng Compose). Mức CPU/RAM tối thiểu chưa được benchmark cho dự án; nếu cần đưa vào báo cáo thì cần đo thực tế trên máy demo hoặc ghi là cấu hình đề xuất [GD].

## 5.2. Cài đặt và chạy hệ thống

Các bước tổng quát tại thư mục gốc dự án:

1. Cài Git, Python 3.11 trở lên, Poetry 2.x và Docker Desktop.
2. Tạo `.env` từ `.env.example`; cập nhật URL database/Redis, secret key và các cấu hình tùy chọn. Không đưa secret thật vào Git.
3. Khởi chạy PostgreSQL và Redis:

```powershell
docker compose -f infra/docker-compose.yml up -d postgres redis
```

4. Cài dependency dự án:

```powershell
poetry install
```

5. Khởi động ứng dụng:

```powershell
poetry run uvicorn app.main:app --reload --port 8000
```

6. Mở `http://127.0.0.1:8000`. Tài liệu API phát triển có thể truy cập tại `/docs` nếu được bật bởi cấu hình ứng dụng.
7. Tài khoản dev/demo có trong README và seed SQL; chỉ dùng ở môi trường local/demo.

Lần khởi tạo PostgreSQL trên volume trống sẽ nạp `init.sql`, `seed.sql` và `inventory-support.sql` theo thứ tự Docker Compose. Dữ liệu seed là dữ liệu demo, không dùng production. Khi cần chạy simulator, chuẩn bị môi trường riêng trong `shipping_mock/`, đặt `SHIPPING_MOCK_TOKEN` giống phía website, rồi khởi chạy theo hướng dẫn README; simulator mặc định dùng cổng 8001.

## 5.3. Hướng dẫn sử dụng

### 5.3.1. Khách hàng

1. Mở trang chủ, duyệt danh mục hoặc tìm kiếm sản phẩm.
2. Mở chi tiết sản phẩm, chọn size còn hàng và thêm vào giỏ.
3. Đăng nhập/đăng ký để tiếp tục checkout; kiểm tra thông tin người nhận và ưu đãi.
4. Chọn COD và xác nhận đặt hàng. QR nếu hiển thị là lựa chọn chưa khả dụng trong giai đoạn 1.
5. Theo dõi trạng thái đơn, hủy đơn nếu trạng thái cho phép và xem hóa đơn sau giao thành công.

### 5.3.2. Nhân viên

1. Đăng nhập vào portal.
2. Quản lý sản phẩm, biến thể, giá, danh mục/bộ sưu tập và khuyến mãi.
3. Quản lý nhà cung cấp; lập phiếu nhập nháp và xác nhận sau khi kiểm tra.
4. Xem đơn mới, xác nhận hoặc hủy theo điều kiện; bàn giao đơn cho vận chuyển.
5. Theo dõi dashboard, tồn kho và báo cáo nhập hàng/doanh thu.

### 5.3.3. Admin

Đăng nhập portal, tìm tài khoản, tạo hoặc cập nhật thông tin, gán vai trò và khóa/mở khóa theo quy tắc hệ thống. Admin không vận hành các chức năng nghiệp vụ cửa hàng thuộc Nhân viên.

## 5.4. Sao lưu và phục hồi cơ sở dữ liệu

Có thể dùng `pg_dump` định dạng custom để sao lưu và `pg_restore` để phục hồi vào một database riêng dùng diễn tập. Lịch sao lưu, thời hạn lưu, nơi lưu bản sao và quy trình phục hồi cần được cửa hàng/nhóm triển khai chốt. Báo cáo không khẳng định đã diễn tập phục hồi nếu chưa có biên bản hoặc kết quả kiểm chứng thực tế.

## 5.5. Kết chương 5

Chương này mô tả các công nghệ và cách khởi chạy môi trường phát triển bằng Docker Compose, Poetry và Uvicorn. Các bước sử dụng được chia theo vai trò. Hướng dẫn triển khai production cần được bổ sung theo môi trường thực tế, đặc biệt cấu hình secret, SMTP/OAuth, lưu ảnh và chính sách sao lưu.

---

# CHƯƠNG 6: TỔNG KẾT VÀ HƯỚNG PHÁT TRIỂN

## 6.1. Kết luận

Đề tài xây dựng website thương mại điện tử Sobie cho hoạt động kinh doanh đồ bơi trực tuyến. Hệ thống được chia thành các module nghiệp vụ gồm định danh, catalog, mua sắm, đơn hàng, khuyến mãi, kho, vận chuyển, báo cáo và notification. Code hiện có ứng dụng FastAPI, giao diện SSR và các cấu hình phục vụ PostgreSQL/Redis.

Về nghiệp vụ, dự án đặc tả và triển khai các luồng duyệt sản phẩm, giỏ hàng, đặt COD, quản lý đơn, nhập kho, áp khuyến mãi, vận chuyển mô phỏng và dashboard. Mô hình dữ liệu và sequence diagram đi kèm giúp thể hiện cấu trúc dữ liệu cũng như cách các luồng được xử lý. Mức độ hoàn thiện cuối cùng cần được xác nhận bằng kết quả chạy ứng dụng và biên bản nghiệm thu của nhóm.

## 6.2. Hạn chế

- Thanh toán QR, VietQR, webhook SePay và tự hủy đơn QR được xếp vào giai đoạn 2.
- Simulator vận chuyển phục vụ minh họa, chưa thay thế kết nối với hãng vận chuyển thật.
- Hệ thống hướng đến một cửa hàng, một kho và một kênh trực tuyến; chưa xử lý đa chi nhánh hoặc POS.
- Chưa có luồng đổi/trả hàng và hoàn tiền đầy đủ.
- Các yêu cầu vận hành production, hiệu năng dưới tải lớn, khôi phục thảm họa và giám sát cần được kiểm chứng thêm.
- Ranh giới facade giữa một số module còn có hạng mục refactor được ghi trong AGENTS.md.

## 6.3. Hướng phát triển

1. Hoàn thiện giai đoạn 2 gồm thanh toán QR, hiển thị VietQR, đối soát SePay và xử lý đơn quá hạn.
2. Tích hợp hãng vận chuyển thật, đồng bộ mã vận đơn và trạng thái từ nhà cung cấp.
3. Bổ sung đánh giá sản phẩm, quên mật khẩu và các chức năng chăm sóc khách hàng.
4. Mở rộng quản lý nhiều kho/chi nhánh và khả năng vận hành đa kênh.
5. Hoàn thiện kiểm thử tải, giám sát, log tập trung và diễn tập sao lưu/phục hồi.
6. Hoàn tất refactor ranh giới facade theo kế hoạch riêng và xác nhận các test hiện có.

---

# TÀI LIỆU THAM KHẢO

1. Đặc tả yêu cầu nghiệp vụ Sobie, `specs/business-requirements/BR-GIAIDOAN1.md`.
2. Danh mục và mô tả Use Case, `specs/use-cases/`.
3. Mô hình dữ liệu Sobie v2, `specs/entity-model/data_model_v2.dbml`.
4. Sơ đồ hoạt động đặt hàng, `specs/diagrams/activity-dat-hang-khach-hang.md`.
5. Mã nguồn và cấu hình dự án, `app/`, `infra/`, `pyproject.toml`, `.env.example`.
6. Tài liệu sequence, `docs/sequence/`.
7. Báo cáo mẫu 09_file_bao_cao (1).pdf do người dùng cung cấp, tham khảo bố cục trình bày sáu chương.

---

# CÂU HỎI MỞ VÀ DỮ LIỆU CẦN BỔ SUNG TRƯỚC KHI NỘP

- [GD] Họ tên, mã sinh viên từng thành viên.
- [GD] Họ tên/chức danh chính xác của giảng viên hướng dẫn.
- [GD] Ngày/tháng/năm ghi trên trang bìa.
- [GD] Xác nhận ảnh chụp giao diện có thể lấy từ môi trường demo nào; nếu dùng screenshot cần tránh lộ dữ liệu cá nhân.
- [GD] Xác nhận kết quả kiểm thử/ nghiệm thu nào được phép nêu như kết quả chính thức; báo cáo hiện chưa đưa tỷ lệ pass hoặc khẳng định toàn bộ chức năng đã nghiệm thu.
- [GD] Cấu hình CPU/RAM đề xuất và kết quả diễn tập backup/restore nếu trường yêu cầu số liệu kiểm chứng.


---

# PHỤ LỤC A: DANH MỤC VÀ TÓM TẮT 40 USE CASE
Phụ lục này tóm lược các đặc tả trong `specs/use-cases/`. Tên trạng thái trong bảng phản ánh trạng thái ghi trong đặc tả tại thời điểm biên soạn; không dùng trạng thái này để kết luận mức nghiệm thu chức năng. Các UC thanh toán QR/SePay được đánh dấu giai đoạn 2 theo `specs/use-cases/README.md`.
Mỗi use case được trình bày theo cùng cấu trúc: module và tác nhân; điều kiện khởi đầu; luồng xử lý chính; nhánh thay thế/ngoại lệ; các tiêu chí chấp nhận tiêu biểu. Chi tiết Given/When/Then đầy đủ vẫn nằm trong file UC gốc tương ứng.

## A.1 UC-01: Đăng ký tài khoản
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách vãng lai

**Điểm khởi phát:** Khách vãng lai bấm "Đăng ký" trên website.

**Điều kiện trước:** Khách vãng lai chưa đăng nhập.

**Luồng chính**

1. Khách vãng lai mở trang đăng ký.
2. Khách nhập email. Hệ thống kiểm tra định dạng và kiểm tra email chưa được tài khoản nào sử dụng trước khi gửi mã.
3. Hệ thống gửi mã OTP đến email đã nhập. Mã có hiệu lực trong 5 phút kể từ lúc gửi.
4. Khách nhập mã nhận được. Hệ thống xác minh mã thuộc email đang đăng ký và còn hiệu lực.
5. Sau khi xác minh OTP thành công, hệ thống chuyển khách đến màn hình tạo mật khẩu. Khách nhập mật khẩu mới và nhập lại mật khẩu để xác nhận.
6. Hệ thống kiểm tra mật khẩu hợp lệ và khớp với ô nhập lại.
7. Hệ thống băm mật khẩu bằng bcrypt và tạo tài khoản Khách hàng ở trạng thái Hoạt động với email đã xác minh và mã `KH-<YYYYMMDD ngày đăng ký>-<4 số>`. Hệ thống cấp mã, tạo tài khoản, giỏ hàng trống và danh sách yêu thích trống trong cùng một transaction.
**Nhánh thay thế tiêu biểu**

- Trên màn hình đăng ký, khách chọn “Đăng nhập với Google”. Sobie chuyển khách đến Google để xác thực qua OpenID Connect (OAuth 2.0).
- Khi khách quay lại từ Google, Sobie kiểm tra phản hồi xác thực và email đã xác minh. Nếu không đạt, xử lý theo E8. Nếu định danh Google (`sub`) đã liên kết với tài khoản Sobie, hệ thống đăng nhập vào tài khoản đó theo E1. Nếu chưa có liên kết nhưng email đã xác minh trùng tài khoản Khách hàng đủ điều kiện, Sobie liên kết định danh Google với tài khoản đó và đăng nhập ngay, không gửi OTP. Nếu chưa có tài khoản, tiếp tục tạo tài khoản ở bước 3.
- Sau khi xác thực thành công với email chưa được sử dụng, khách hoàn tất đăng ký mà không qua màn hình tạo mật khẩu Sobie.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo mật khẩu và hoàn tất đăng ký qua email
- AC-2: Email đã tồn tại trong luồng đăng ký bằng OTP
- AC-4: Email không hợp lệ
- AC-5: Người đã đăng nhập không đăng ký được
- AC-6: Lỗi giữa chừng không để lại dữ liệu dở dang
- AC-7: OTP sai hoặc hết hạn
- AC-8: Từ chối gửi lại OTP trước 5 phút
- AC-11: Gửi lại OTP khi đã đủ 5 phút
- AC-12: Xác minh OTP thành công
- AC-13: Mật khẩu không hợp lệ
- AC-14: Đăng ký thành công bằng Google mà không cần mật khẩu Sobie
- AC-15: Xác thực Google chưa thành công
- AC-16: Dùng Google khi đã có tài khoản Sobie
- AC-17: Khóa OTP sau 5 lần nhập sai
- AC-18: Đếm ngược thời gian gửi lại OTP

**Nguồn đặc tả:** `specs/use-cases/identity/UC-01-register-account.md`.


## A.2 UC-02: Đăng nhập
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng, Nhân viên, Admin

**Điểm khởi phát:** Người dùng bấm "Đăng nhập", hoặc bị yêu cầu đăng nhập khi thực hiện thao tác cần tài khoản (ví dụ đặt hàng).

**Điều kiện trước:** Người dùng chưa đăng nhập. Khi đăng nhập bằng mật khẩu Sobie, tài khoản đã tồn tại (UC-01 hoặc UC-06). Luồng Google ở storefront có thể tạo tài khoản trong lần đăng nhập đầu tiên.

**Luồng chính**

1. Người dùng mở trang đăng nhập: Khách hàng ở storefront, Nhân viên và Admin ở portal quản trị riêng.
2. Người dùng nhập email hoặc số điện thoại, và mật khẩu.
3. Hệ thống tìm account theo email hoặc số điện thoại (lưu trên account) và kiểm tra mật khẩu.
4. Hệ thống kiểm tra vai trò của tài khoản thuộc cổng đang đăng nhập: storefront chỉ nhận Khách hàng; portal chỉ nhận Nhân viên và Admin.
5. Hệ thống kiểm tra tài khoản đang ở trạng thái Hoạt động.
6. Hệ thống tạo phiên đăng nhập (một dòng `identity.session`; hạn 30 phút với Khách hàng, 1 giờ với Nhân viên / Admin, tính từ lần thao tác cuối) và gửi mã phiên trong cookie `HttpOnly`, `Secure`, `SameSite=Lax` của cổng đang đăng nhập. Hai cổng dùng cookie phiên khác tên để một trình duyệt có thể đăng nhập đồng thời vào cả hai cổng.
7. Sau khi xác thực đúng vai trò/cổng và tạo phiên thành công, Khách hàng đăng nhập storefront được quay lại theo `return_url` nội bộ hợp lệ (1a, 1e, 1f). Nếu thiếu hoặc không hợp lệ, bỏ qua `return_url` và áp dụng chuyển hướng mặc định theo vai trò: Khách hàng về trang bán hàng; Nhân viên và Admin về trang đầu của portal quản trị. `return_url` không thay thế kiểm tra vai trò/cổng ở bước 4.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Đăng nhập bằng email
- AC-2: Đăng nhập bằng số điện thoại
- AC-3: Tài khoản nội bộ đăng nhập ở portal quản trị
- AC-4: Sai mật khẩu
- AC-5: Tài khoản không tồn tại
- AC-6: Tài khoản bị khóa
- AC-7: Quay lại trang đặt hàng sau đăng nhập
- AC-8: Tài khoản nội bộ đăng nhập ở storefront
- AC-9: Tài khoản Khách hàng đăng nhập ở portal
- AC-10: Nút quên mật khẩu chưa có hành động
- AC-11: Phiên Khách hàng hết hạn sau 30 phút không thao tác
- AC-12: Phiên được gia hạn khi còn thao tác
- AC-13: Vượt giới hạn đăng nhập bằng mật khẩu
- AC-14: Khách hàng đăng nhập bằng Google mà không cần mật khẩu Sobie
- AC-15: Tài khoản đã liên kết Google bị khóa
- AC-16: Đăng nhập Google không thành công
- AC-17: Đăng nhập Google lần đầu vào tài khoản Sobie hiện có
- AC-18: Tài khoản chỉ dùng Google gửi biểu mẫu mật khẩu
- AC-19: Đăng nhập Google khi bộ đếm mật khẩu đã đạt giới hạn
- AC-20: Đăng nhập hai cổng trên cùng trình duyệt
- AC-23: Quay lại trang chi tiết từ nút tim, không tự thay đổi wishlist
- AC-24: Bỏ qua đích quay lại không an toàn hoặc ngoài phạm vi
- AC-25: Tham số quay lại không vượt ranh giới cổng đăng nhập

**Nguồn đặc tả:** `specs/use-cases/identity/UC-02-login.md`.


## A.3 UC-03: Đăng xuất
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng, Nhân viên, Admin

**Điểm khởi phát:** Người dùng bấm "Đăng xuất".

**Điều kiện trước:** Người dùng đang đăng nhập.

**Luồng chính**

1. Người dùng bấm "Đăng xuất".
2. Hệ thống xóa phiên hiện tại khỏi `identity.session` và xóa cookie phiên của cổng đang dùng.
3. Hệ thống chuyển người dùng về trang chủ.
**Nhánh thay thế tiêu biểu**

- —

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Đăng xuất thành công
- AC-2: Không dùng lại được phiên cũ
- AC-3: Phiên đã hết hiệu lực
- AC-4: Mã phiên cũ không dùng lại được

**Nguồn đặc tả:** `specs/use-cases/identity/UC-03-logout.md`.


## A.4 UC-04: Cập nhật hồ sơ khách hàng
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng cập nhật hồ sơ của chính mình. Admin cập nhật hồ sơ của tài khoản Khách hàng qua UC-07.

**Điểm khởi phát:** Khách hàng mở trang hồ sơ hoặc bấm "Sử dụng thông tin hồ sơ" ở checkout khi hồ sơ chưa đầy đủ. Admin có thể lưu thay đổi cho tài khoản Khách hàng đã chọn trong portal quản trị.

**Điều kiện trước:** Khách hàng đang đăng nhập ở storefront, hoặc Admin đang đăng nhập ở portal quản trị và đã chọn một tài khoản Khách hàng theo UC-07.

**Luồng chính**

1. Khách hàng mở trang hồ sơ.
2. Hệ thống hiển thị thông tin hiện tại của tài khoản gồm mã tài khoản và email (chỉ xem), họ tên, ngày sinh, địa chỉ nhận hàng (số nhà, phường/xã, tỉnh/thành phố) và số điện thoại.
3. Khách hàng sửa họ tên, ngày sinh, địa chỉ hoặc số điện thoại rồi bấm "Lưu".
4. Hệ thống kiểm tra dữ liệu hợp lệ và số điện thoại không trùng với tài khoản khác.
5. Hệ thống lưu họ tên, ngày sinh, địa chỉ và số điện thoại vào tài khoản rồi báo cập nhật thành công. Mã tài khoản `KH-` không đổi.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Cập nhật thành công
- AC-2: Khách hàng không đổi được email
- AC-3: Số điện thoại trùng tài khoản khác
- AC-4: Dữ liệu không hợp lệ
- AC-5: Admin cập nhật hồ sơ Khách hàng
- AC-6: Bổ sung hồ sơ để tự điền trong checkout

**Nguồn đặc tả:** `specs/use-cases/identity/UC-04-update-customer-profile.md`.


## A.5 UC-05: Đổi mật khẩu
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng; Nhân viên và Admin.

**Điểm khởi phát:** Người dùng mở chức năng "Đổi mật khẩu".

**Điều kiện trước:** Người dùng đang đăng nhập. Tài khoản đã có mật khẩu Sobie.

**Luồng chính**

1. Người dùng mở chức năng "Đổi mật khẩu".
2. Người dùng nhập mật khẩu hiện tại, mật khẩu mới và nhập lại mật khẩu mới.
3. Hệ thống kiểm tra mật khẩu hiện tại đúng, mật khẩu mới có ít nhất 6 ký tự và khác mật khẩu hiện tại, đồng thời hai lần nhập mật khẩu mới khớp nhau.
4. Trong cùng một transaction, hệ thống lưu mật khẩu mới và xóa mọi phiên (`identity.session`) của tài khoản.
5. Hệ thống báo đổi mật khẩu thành công. Mọi phiên của tài khoản, gồm cả phiên hiện tại, bị kết thúc và người dùng được chuyển tới trang đăng nhập của cổng tương ứng với vai trò để đăng nhập lại.
**Nhánh thay thế tiêu biểu**

- —

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Đổi mật khẩu thành công
- AC-2: Sai mật khẩu hiện tại
- AC-3: Mật khẩu mới không hợp lệ
- AC-4: Nhập lại không khớp
- AC-5: Tài khoản nội bộ đổi mật khẩu
- AC-6: Đổi mật khẩu đăng xuất mọi thiết bị
- AC-7: Đổi mật khẩu thất bại không đăng xuất

**Nguồn đặc tả:** `specs/use-cases/identity/UC-05-change-password.md`.


## A.6 UC-06: Admin tạo tài khoản
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Admin

**Điểm khởi phát:** Admin bấm "Tạo tài khoản" trong khu vực quản lý tài khoản.

**Điều kiện trước:** Admin đang đăng nhập.

**Luồng chính**

1. Admin mở form tạo tài khoản.
2. Admin nhập họ tên, ngày sinh, địa chỉ, email, số điện thoại và mật khẩu ban đầu. Admin chọn vai trò từ danh sách thả xuống gồm Khách hàng, Nhân viên và Admin. Ngày sinh bắt buộc với Nhân viên và Admin (mã tài khoản dùng ngày sinh).
3. Hệ thống kiểm tra dữ liệu hợp lệ, gồm mật khẩu ban đầu có ít nhất 6 ký tự, vai trò thuộc danh sách cho phép và email, số điện thoại chưa được dùng.
4. Trong cùng một transaction, hệ thống cấp mã tài khoản theo vai trò (`KH-<YYYYMMDD ngày tạo>-<4 số>`, `NV-` / `AD-<HỌ TÊN>-<YYYYMMDD ngày sinh>-<4 số>`) và tạo account gồm email, số điện thoại, mật khẩu đã hash, vai trò đã chọn, trạng thái Hoạt động, họ tên, ngày sinh, địa chỉ. Nếu vai trò là Khách hàng, hệ thống đồng thời tạo giỏ hàng và danh sách yêu thích trống (đã chốt 21/11/2026).
5. Hệ thống báo tạo thành công; tài khoản mới hiện trong danh sách tài khoản (UC-07).
**Nhánh thay thế tiêu biểu**

- —

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo tài khoản Nhân viên
- AC-2: Tạo tài khoản Admin
- AC-3: Email hoặc số điện thoại trùng
- AC-4: Tạo tài khoản Khách hàng
- AC-5: Vai trò khác không tạo được tài khoản
- AC-6: Chọn vai trò khi tạo tài khoản
- AC-7: Tạo tài khoản thất bại giữa chừng
- AC-8: Mật khẩu ban đầu quá ngắn
- AC-9: Tài khoản Admin có sẵn khi khởi tạo

**Nguồn đặc tả:** `specs/use-cases/identity/UC-06-create-account.md`.


## A.7 UC-07: Sửa tài khoản
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Admin xem và sửa tài khoản. Nhân viên xem và sửa hồ sơ Khách hàng; xem hồ sơ Nhân viên ở chế độ chỉ đọc trong portal Nhân viên riêng.

**Điểm khởi phát:** Admin mở khu vực quản lý tài khoản để xem hoặc sửa tài khoản. Nhân viên mở tab Khách hàng để xem hoặc sửa hồ sơ Khách hàng, hoặc tab Nhân viên để xem hồ sơ Nhân viên.

**Điều kiện trước:** Admin hoặc Nhân viên đang đăng nhập ở portal quản trị.

**Luồng chính**

1. Admin mở khu vực quản lý tài khoản.
2. Hệ thống hiển thị danh sách tài khoản có phân trang `[GD]`: họ tên, email, số điện thoại, vai trò, trạng thái.
3. Admin tìm theo họ tên, email hoặc số điện thoại `[GD]` và chọn một tài khoản.
4. Admin sửa họ tên, ngày sinh, địa chỉ, email, số điện thoại. Với tài khoản Nhân viên hoặc Admin, Admin có thể đổi vai trò qua lại giữa Nhân viên và Admin. Tài khoản Khách hàng không có thao tác đổi vai trò.
5. Hệ thống kiểm tra dữ liệu hợp lệ và email, số điện thoại không trùng tài khoản khác.
6. Admin bấm “Lưu” một lần để gửi cả thông tin hồ sơ và vai trò. Hệ thống lưu các thay đổi trong cùng một transaction rồi báo cập nhật thành công. Nếu Admin chỉ đổi vai trò, hồ sơ và mật khẩu hiện có được giữ nguyên.
7. Nếu vai trò được đổi, hệ thống cấp mã tài khoản mới theo vai trò (`NV-...` → `AD-...` hoặc ngược lại; mã cũ không dùng lại) và xóa mọi phiên (`identity.session`) của tài khoản trong cùng transaction ở bước 6, nên mọi phiên đang mở của tài khoản đó kết thúc ngay; vai trò mới có hiệu lực ngay.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Xem danh sách tài khoản
- AC-2: Tìm tài khoản
- AC-3: Không tìm thấy
- AC-4: Sửa thông tin thành công
- AC-5: Đổi vai trò Nhân viên sang Admin
- AC-6: Email trùng
- AC-7: Không đổi vai trò của tài khoản Khách hàng
- AC-8: Không đổi Nhân viên hoặc Admin sang Khách hàng
- AC-9: Giới hạn quyền sửa hồ sơ của Nhân viên
- AC-10: Đổi vai trò đăng xuất tài khoản đang đăng nhập
- AC-11: Admin tự đổi vai trò của mình
- AC-12: Lỗi khi lưu
- AC-13: Không để hệ thống hết Admin đang hoạt động
- AC-14: Nhân viên xem thông tin Khách hàng
- AC-15: Nhân viên không xem được tài khoản Admin hoặc dùng sai nhóm
- AC-16: Danh sách và hồ sơ Nhân viên chỉ đọc
- AC-17: Nhân viên sửa hồ sơ Khách hàng
- AC-18: Kiểm tra dữ liệu khi Nhân viên sửa Khách hàng
- AC-19: Từ chối sửa ngoài phạm vi bằng yêu cầu trực tiếp
- AC-20: Tách giao diện Nhân viên và Admin

**Nguồn đặc tả:** `specs/use-cases/identity/UC-07-edit-account.md`.


## A.8 UC-08: Khóa và mở khóa tài khoản
**Phân loại:** module `identity`; BR-001; trạng thái tài liệu: `draft`.

**Tác nhân:** Admin khóa hoặc mở khóa tài khoản. Nhân viên khóa hoặc mở khóa tài khoản Khách hàng.

**Điểm khởi phát:** Admin bấm nút đổi trạng thái "Khóa tài khoản" hoặc "Mở khóa tài khoản" trên danh sách tài khoản hoặc trong trang sửa thông tin của tài khoản. Nhân viên bấm "Khóa" hoặc "Mở khóa" trên tài khoản Khách hàng trong chức năng "Quản lý khách hàng" (UC-07).

**Điều kiện trước:** Admin hoặc Nhân viên đang đăng nhập ở portal quản trị. Tài khoản cần thao tác tồn tại.

**Luồng chính**

1. Người thao tác chọn một tài khoản đang Hoạt động trong phạm vi được phép và bấm "Khóa". Với Nhân viên, tài khoản được chọn phải có vai trò Khách hàng.
2. Hệ thống yêu cầu xác nhận.
3. Người thao tác xác nhận.
4. Hệ thống kiểm tra quyền thao tác. Trong cùng một transaction, hệ thống kiểm tra ràng buộc còn ít nhất một Admin ở trạng thái Hoạt động (E1), chuyển tài khoản sang Bị khóa và xóa mọi phiên (`identity.session`) của tài khoản đó.
5. Hệ thống báo khóa thành công.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Khóa tài khoản
- AC-2: Khóa kết thúc phiên đang mở
- AC-3: Mở khóa tài khoản
- AC-4: Hủy xác nhận
- AC-5: Admin tự khóa chính mình
- AC-7: Không khóa Admin đang hoạt động cuối cùng
- AC-6: Nhân viên không khóa hoặc mở khóa được tài khoản nội bộ
- AC-8: Nhân viên khóa tài khoản Khách hàng
- AC-9: Nhân viên mở khóa tài khoản Khách hàng
- AC-10: Khóa và đổi vai trò diễn ra đồng thời

**Nguồn đặc tả:** `specs/use-cases/identity/UC-08-lock-unlock-account.md`.


## A.9 UC-09: Xem trang chủ
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Khách vãng lai, Khách hàng

**Điểm khởi phát:** Người dùng truy cập địa chỉ gốc của website (`/`).

**Điều kiện trước:** Website đang hoạt động.

**Luồng chính**

1. Người dùng mở trang chủ website.
2. Hệ thống hiển thị thanh điều hướng (header) gồm logo thương hiệu, menu danh mục sản phẩm (UC-10), ô tìm kiếm (UC-11), liên kết hotline, link Zalo (lấy từ cấu hình cửa hàng), biểu tượng giỏ hàng (UC-18), danh sách yêu thích (UC-38) và khu vực tài khoản người dùng (Khách hàng hiển thị tên tài khoản / Khách vãng lai hiển thị nút Đăng nhập, Đăng ký).
3. Hệ thống tải và hiển thị các khối sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`) và có ít nhất một biến thể với giá bán hợp lệ (`variant_sell_price > 0`). Các sản phẩm cha ACTIVE nhưng không còn biến thể nào có giá > 0 sẽ bị tạm ẩn khỏi các khối hiển thị (lọc bỏ trước khi áp dụng giới hạn số lượng sản phẩm của từng khối để bù suất bằng sản phẩm hợp lệ tiếp theo, không đổi trạng thái sản phẩm trong cơ sở dữ liệu) (đã chốt 23/11/2026):
4. Mỗi sản phẩm trong các khối hiển thị dưới dạng thẻ sản phẩm gồm:
5. Ảnh đại diện của sản phẩm (ảnh có thứ tự `gallery_order_no = 1` trong gallery; nếu sản phẩm chưa có ảnh thì hiển thị ảnh mặc định placeholder).
6. Tên sản phẩm.
7. Giá bán: lấy mức thấp nhất trong các biến thể có `variant_sell_price > 0`, kể cả khi size đó hết hàng.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Hiển thị sản phẩm đang bán
- AC-2: Hiển thị giá khuyến mãi theo sản phẩm
- AC-3: Nhãn hết hàng khi mọi biến thể hết tồn kho
- AC-4: Không hiển thị nhãn hết hàng khi còn ít nhất một biến thể còn hàng
- AC-5: Hotline và link Zalo
- AC-6: Ẩn khối rỗng
- AC-7: Lỗi tải dữ liệu sản phẩm
- AC-8: Khối bán chạy xếp theo tổng số lượng bán trong 168 giờ
- AC-9: Chỉ tính đơn chuyển sang Giao thành công trong 168 giờ gần nhất (UTC)
- AC-10: Tối đa 4 sản phẩm cho khối bán chạy
- AC-11: Sản phẩm ngừng bán biến mất ngay khỏi khối bán chạy mà không chờ tác vụ 10 phút
- AC-12: Trạng thái đơn được tính vào khối bán chạy
- AC-13: Tiêu chí phụ khi hòa số lượng bán trong khối bán chạy (Tie-breaker)
- AC-14: Khối bán chạy hiển thị số lượng thực tế khi còn từ 1 đến 3 sản phẩm
- AC-15: Khối Hàng mới ưu tiên còn hàng trước khi lấy tối đa 8
- AC-16: Hiển thị tối đa 5 banner theo vị trí trang chủ
- AC-17: Thẻ sản phẩm hiển thị giá bán thấp nhất từ các biến thể có giá > 0
- AC-18: Hiển thị ảnh mặc định khi sản phẩm chưa có ảnh
- AC-19: Fallback khi Redis mất dữ liệu hoặc lỗi kết nối cache
- AC-20: Điều hướng xem sản phẩm theo danh mục
- AC-21: Điều hướng tìm kiếm sản phẩm
- AC-22: Điều hướng xem chi tiết sản phẩm
- AC-23: Size chưa có giá còn tồn kho
- AC-24: Tạm ẩn sản phẩm cha ACTIVE không còn biến thể có giá > 0 và bù suất hiển thị
- AC-25: Kiểm tra trạng thái hiện hành từ Database khi render khối Bán chạy và giới hạn Top 15
- AC-26: Bộ sưu tập không được chọn không hiển thị banner
- AC-27: Hiển thị voucher được chọn theo thứ tự
- AC-28: Xem tất cả sản phẩm bán chạy trong tuần
- AC-29: Khối Bán chạy ưu tiên còn hàng trước khi chọn 4 trong top 15

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-09-view-home-page.md`.


## A.10 UC-10: Xem sản phẩm theo danh mục
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Khách vãng lai, Khách hàng

**Điểm khởi phát:** Người dùng chọn danh mục hoặc bộ sưu tập từ menu/trang chủ, hoặc mở trực tiếp trang tìm kiếm với tham số tương ứng, ví dụ `/api/v1/catalog/search?category=<tên>`.

**Điều kiện trước:** Website đang hoạt động.

**Luồng chính**

1. Người dùng mở `GET /api/v1/catalog/search` (UC-11) với `category=<tên>`, `collection=<tên>`. Các tên trong liên kết được mã hóa trên URL. Menu Danh mục tải mọi danh mục từ DB, sắp theo tên. Tất cả mở tìm kiếm không lọc. Ảnh chân vịt liên kết tới danh mục Chân vịt.
2. Hệ thống so khớp tên theo quy tắc chuẩn hóa của cơ sở dữ liệu. Nếu có tên danh mục không tồn tại, xử lý theo E1 và tiếp tục bước 3.
3. Hệ thống truy vấn danh sách sản phẩm ở trạng thái Đang bán (`product_status = ACTIVE`) thỏa các tiêu chí duyệt hợp lệ. Trong danh sách này, nếu có từng sản phẩm không có bất kỳ biến thể có giá bán hợp lệ (> 0) nào thì hệ thống tự động loại trừ (tạm ẩn) sản phẩm đó theo Exception E4. Việc loại trừ này được thực hiện TRƯỚC KHI tính tổng số sản phẩm, tổng số trang và lấy dữ liệu phân trang. Nếu sau khi loại trừ không còn sản phẩm Đang bán hợp lệ nào, chuyển sang Alternative Flow 3a.
4. Trước khi phân trang, hệ thống ưu tiên sản phẩm còn hàng (có biến thể với giá > 0 và tồn kho > 0). Trong mỗi nhóm tồn kho, dùng tiêu chí đã chọn, mặc định là `product_created_at DESC`. Khóa phụ cuối cùng là `product_id ASC`.
5. Hệ thống hiển thị trang 1 với số sản phẩm mỗi trang cố định là 12, kèm điều khiển phân trang (danh sách trang, nút Trước/Sau) và tổng số sản phẩm tìm thấy.
6. Trang "Tìm kiếm nâng cao" hiển thị Giới tính, Danh mục, Bộ sưu tập và khoảng giá. Các checkbox Danh mục và Bộ sưu tập tương ứng với tên hợp lệ trong `category` và `collection` được chọn sẵn.
7. Mỗi sản phẩm trong danh sách được hiển thị dưới dạng thẻ gồm:
**Nhánh thay thế tiêu biểu**

- Điểm xuất phát: Bước 3 trong Main Flow.
- Điều kiện vào: Không có sản phẩm nào ở trạng thái Đang bán hợp lệ theo tiêu chí duyệt (`total_products = 0`, `total_pages = 0`).
- Xử lý: Hệ thống hiển thị thông báo "Không có sản phẩm phù hợp". Không hiển thị danh sách sản phẩm và ẩn thanh phân trang (kể cả khi URL có tham số `page`, không sinh trang 0). Kết thúc luồng tại đây.

**Ngoại lệ cần xử lý**

- Điểm xuất phát: Bước 2 trong Main Flow.
- Điều kiện vào: Một giá trị `category` không khớp tên danh mục trong cơ sở dữ liệu, kể cả liên kết cũ tới danh mục đã xóa theo UC-17.
- Xử lý: Hệ thống bỏ qua giá trị đó. Nếu không còn tên danh mục hợp lệ, bỏ tiêu chí Danh mục và tiếp tục theo từ khóa và các bộ lọc hợp lệ còn lại (UC-11 E3).

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Chỉ hiển thị sản phẩm Đang bán của danh mục
- AC-2: Phân trang cố định 12 sản phẩm mỗi trang
- AC-3: Sắp xếp mặc định theo sản phẩm mới nhất trong cùng nhóm tồn kho
- AC-4: Đổi tiêu chí sắp xếp sang Giá tăng dần căn cứ theo giá sau khuyến mãi
- AC-5: Đổi tiêu chí sắp xếp sang Giá giảm dần
- AC-6: Hiển thị giá thấp nhất theo size và giá khuyến mãi trên thẻ sản phẩm
- AC-7: Hiển thị nhãn Hết hàng trên thẻ sản phẩm
- AC-8: Lọc theo giới tính
- AC-9: Lọc theo size không xét trạng thái tồn kho
- AC-10: Lọc theo bộ sưu tập
- AC-11: Kết hợp nhiều tiêu chí lọc (phép VÀ - AND)
- AC-12: Thay đổi danh mục trong bộ lọc
- AC-13: Bỏ tiêu chí lọc
- AC-14: Không có sản phẩm khớp bộ lọc
- AC-15: Giữ lọc và sắp xếp khi chuyển trang hợp lệ
- AC-16: Danh mục không có sản phẩm Đang bán
- AC-17: Tên danh mục không tồn tại bị bỏ qua
- AC-18: Số trang yêu cầu vượt quá tổng số trang khi có dữ liệu
- AC-19: Số trang yêu cầu nhỏ hơn 1 hoặc không phải số hợp lệ khi có dữ liệu
- AC-20: Có tham số trang nhưng kết quả rỗng (không sinh trang 0)
- AC-21: Giá trị lọc không tồn tại bị bỏ qua
- AC-22: Điều hướng xem chi tiết sản phẩm
- AC-23: Phản hồi HTTP và cache khi duyệt theo danh mục
- AC-24: Giá hiển thị trên thẻ và nhãn tồn kho chỉ tính trên biến thể có giá hợp lệ
- AC-25: Loại trừ từng sản phẩm Đang bán không có biến thể có giá hợp lệ
- AC-26: Phân trang tất định không lặp và không bỏ sót khi có nhiều sản phẩm bằng giá
- AC-27: Phân trang tất định khi nhiều sản phẩm trùng thời điểm tạo
- AC-28: Lọc giá trên thẻ trước phân trang
- AC-29: Kiểm tra giá trị cận tại server
- AC-30: Giá biến thể khác không thay đổi giá dùng để lọc
- AC-31: Sắp xếp tên A–Z và Z–A
- AC-32: Tên trùng sau chuẩn hóa vẫn phân trang ổn định
- AC-33: Duyệt một danh mục bằng tên trên trang tìm kiếm
- AC-34: Menu Danh mục
- AC-35: Sản phẩm còn hàng đứng trước trong danh mục
- AC-36: Lọc sản phẩm theo danh mục duy nhất

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-10-browse-category.md`.


## A.11 UC-11: Tìm kiếm sản phẩm
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Khách vãng lai, Khách hàng

**Điểm khởi phát:** Người dùng gửi yêu cầu từ ô tìm kiếm trên thanh điều hướng (bấm Enter hoặc bấm biểu tượng tìm kiếm), bấm liên kết từ trang chủ (UC-09) hoặc truy cập trực tiếp URL tìm kiếm.

**Điều kiện trước:** Không có.

**Luồng chính**

1. Người dùng gửi yêu cầu tìm kiếm. Ô tìm kiếm cho phép để trống.
2. Hệ thống cắt khoảng trắng ở hai đầu `q` nếu có. Nếu từ khóa sau khi cắt dài hơn 100 ký tự, hệ thống tự động lấy 100 ký tự đầu tiên để tìm kiếm (Q4 đã chốt 22/11/2026).
3. Hệ thống tìm các sản phẩm cha Đang bán (`product_status = 'ACTIVE'`) thỏa các bộ lọc hợp lệ. Khi có từ khóa, tên sản phẩm (`product_name`) hoặc mô tả sản phẩm (`product_description`) phải khớp chuỗi con với từ khóa, không phân biệt chữ hoa, chữ thường và dấu tiếng Việt (tương đương `unaccent` + `ILIKE` với tiếng Việt) (Q1 đã chốt 22/11/2026). Khi thiếu `q` hoặc `q` rỗng sau khi cắt khoảng trắng, hệ thống bỏ điều kiện tìm theo từ khóa.
4. `best_sellers=week` lấy top 15 từ reporting, kiểm tra tính hợp lệ hiện hành và lấy tối đa 10 theo hạng trước khi áp dụng các tiêu chí khác theo AND.
5. Khi Nhân viên xóa danh mục cuối của một sản phẩm theo UC-17, sản phẩm vẫn có thể xuất hiện trong tìm kiếm chung nếu đáp ứng điều kiện ở bước này.
6. Trước khi phân trang, sản phẩm còn hàng (có biến thể với giá > 0 và tồn kho > 0) đứng trước sản phẩm hết hàng. Trong mỗi nhóm, áp dụng tiêu chí sắp xếp đã chọn và khóa phụ `product_id ASC`. Khi thiếu `sort`, dùng thứ hạng tuần trong tập `best_sellers=week` hoặc `product_created_at DESC` cho các kết quả khác.
7. Hệ thống hiển thị trang kết quả tìm kiếm gồm:
**Nhánh thay thế tiêu biểu**

- "Giá tăng dần": sắp xếp theo `effective_min_price ASC, product_id ASC`.
- "Giá giảm dần": sắp xếp theo `effective_min_price DESC, product_id ASC`.
- "Mới nhất": sắp xếp theo `product_created_at DESC, product_id ASC`.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tìm theo tên sản phẩm
- AC-2: Tìm theo mô tả sản phẩm
- AC-3: Không phân biệt chữ hoa, chữ thường và dấu tiếng Việt
- AC-4: Không trả về sản phẩm Ngừng bán và sản phẩm không có biến thể có giá hợp lệ
- AC-5: Sắp xếp mặc định mới nhất trong cùng nhóm tồn kho với khóa phụ product_id ASC
- AC-6: Đổi tiêu chí sắp xếp theo giá tăng dần và giảm dần có phân trang 12 sp/trang và khóa phụ product_id ASC
- AC-7: Kết hợp đồng thời nhiều tiêu chí lọc (AND)
- AC-8: Phân trang kết quả, loại sản phẩm không hợp lệ trước phân trang và giữ tham số
- AC-9: Không có kết quả tìm kiếm và trường hợp toàn bộ sản phẩm bị ẩn
- AC-10: Từ khóa bị thiếu, rỗng hoặc chỉ có khoảng trắng
- AC-11: Cắt tỉa khoảng trắng và giới hạn độ dài từ khóa tối đa 100 ký tự
- AC-12: Số trang yêu cầu vượt quá tổng số trang
- AC-13: Thông tin hiển thị trên thẻ sản phẩm và phân biệt biến thể
- AC-14: Tìm kiếm từ danh sách Redis và giữ HTTP header
- AC-15: Điều hướng xem chi tiết sản phẩm
- AC-16: Giá trị lọc trên URL không tồn tại
- AC-17: Lọc giá trên thẻ trước phân trang
- AC-18: Kiểm tra giá trị cận tại server
- AC-19: Giá biến thể khác không thay đổi giá dùng để lọc
- AC-20: Sắp xếp tên A–Z và Z–A
- AC-21: Tên trùng sau chuẩn hóa vẫn phân trang ổn định
- AC-22: Chọn nhiều danh mục và kết hợp với tiêu chí khác
- AC-23: Bỏ chọn hết danh mục
- AC-24: Chọn nhiều bộ sưu tập và kết hợp với danh mục
- AC-25: Lọc sản phẩm bán chạy trong tuần
- AC-26: Xóa toàn bộ bộ lọc

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-11-search-products.md`.


## A.12 UC-12: Xem chi tiết sản phẩm
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Khách vãng lai, Khách hàng

**Điểm khởi phát:** Người dùng bấm vào một thẻ sản phẩm (từ trang chủ, danh mục, tìm kiếm, yêu thích) hoặc truy cập trực tiếp đường dẫn (URL) sản phẩm.

**Điều kiện trước:** Sản phẩm tồn tại và ở trạng thái Đang bán (`product_status = ACTIVE`).

**Luồng chính**

1. Người dùng mở trang chi tiết sản phẩm.
2. Hệ thống tải thông tin sản phẩm và hiển thị:
3. Tên sản phẩm và mô tả chi tiết lấy từ `product_description`. Nếu mô tả trống, hiển thị “Sản phẩm chưa có mô tả.” [GD]
4. Bộ ảnh (gallery) theo thứ tự hiển thị (`gallery_order_no`), ảnh đầu tiên làm ảnh chính.
5. Hệ thống chọn biên tập và hướng dẫn riêng theo mẫu tên sản phẩm. Kính bơi, nón chống nắng, mặt nạ và ống thở, túi khô và balo không có bảng hoặc liên kết hướng dẫn size. Số đo vòng đầu của nón nằm trong mô tả sản phẩm. Các sản phẩm không khớp mẫu dùng bảng size quần áo theo giới tính.
6. Nút thả tim (yêu thích): hiển thị trạng thái đã chọn nếu Khách hàng đã đăng nhập và đã lưu sản phẩm này vào danh sách yêu thích; ngược lại hiển thị trạng thái chưa chọn.
7. Các lựa chọn kích cỡ (size) của sản phẩm. Ban đầu không chọn sẵn size, kể cả khi chỉ có một size.
**Nhánh thay thế tiêu biểu**

- Nếu người dùng nhập số lượng bằng tay ≤ 0, chuỗi rỗng, chữ cái, hoặc số thập phân thì hệ thống tự động đưa về 1.
- Nếu người dùng nhập số lượng lớn hơn tồn kho khả dụng của biến thể, hệ thống tự động điều chỉnh số lượng về bằng số lượng tồn kho tối đa của biến thể đó và hiển thị thông báo cảnh báo.
- Khi người dùng đổi sang biến thể khác có tồn kho thấp hơn số lượng đang chọn: nếu biến thể mới có tồn kho > 0, hệ thống tự động giảm số lượng về bằng tồn kho của biến thể mới; nếu biến thể mới có tồn kho = 0, hệ thống áp dụng Alternative Flow 5a (vô hiệu hóa ô số lượng và nút thêm giỏ).

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Hiển thị thông tin ban đầu của sản phẩm
- AC-2: Bảng size theo giới tính
- AC-3: Bộ ảnh hiển thị theo thứ tự
- AC-4: (bỏ: không còn thuộc tính màu)
- AC-5: Cập nhật giá theo size
- AC-6: (bỏ: không còn thuộc tính màu)
- AC-7: Hiển thị khoảng giá ban đầu khi có khuyến mãi theo sản phẩm
- AC-8: Hiển thị đơn giá sau khuyến mãi khi chọn size cụ thể
- AC-9: Vô hiệu hóa size INACTIVE
- AC-10: Vô hiệu hóa size chưa có giá
- AC-11: Biến thể còn hàng
- AC-12: Biến thể hết hàng
- AC-13: Nhắc nhở khi chưa chọn size
- AC-14: Giới hạn và tự động điều chỉnh số lượng mua theo tồn kho
- AC-15: Thêm vào giỏ hàng thành công
- AC-16: Module shopping từ chối do vượt tồn kho giỏ hàng
- AC-17: Khách hàng đã thích sản phẩm khi mở trang chi tiết
- AC-18: Khách hàng thả tim và bỏ thả tim từ trang chi tiết
- AC-19: Khách vãng lai bấm nút thả tim và quay lại trang sau khi đăng nhập
- AC-20: Sản phẩm không tồn tại hoặc Ngừng bán
- AC-21: Bỏ chọn size (Toggle unselect)
- AC-22: Tính khoảng giá ban đầu trên tập biến thể có giá hợp lệ
- AC-23: Truy cập URL trực tiếp của sản phẩm cha ACTIVE nhưng không có biến thể hợp lệ

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-12-view-product-detail.md`.


## A.13 UC-13: Xem trang giới thiệu, chính sách, FAQ, bảng size
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Khách vãng lai, Khách hàng

**Điểm khởi phát:** Người dùng bấm vào liên kết Giới thiệu, Chính sách hoặc FAQ ở chân trang, hoặc Bảng size ở header, hoặc truy cập trực tiếp đường dẫn URL tương ứng.

**Điều kiện trước:** Website đang hoạt động.

**Luồng chính**

1. Người dùng bấm "Giới thiệu" (`/api/v1/about`), "Chính sách" (`/api/v1/policy`) hoặc "FAQ" (`/api/v1/faq`) ở chân trang, hoặc "Bảng size" (`/api/v1/size-guide`) ở header.
2. Trình duyệt gửi request HTMX (kèm header `HX-Request: true`) đến endpoint tương ứng của hệ thống.
3. Hệ thống tiếp nhận và render nội dung template HTML tĩnh của trang thông tin được yêu cầu.
4. Hệ thống trả về mảnh HTML nội dung tương ứng kèm HTTP header `Cache-Control: private, no-cache` và `Vary: HX-Request` (không có header `ETag`).
5. Trình duyệt nạp mảnh nội dung vào vùng hiển thị chính (`#main-content`) và cập nhật URL trên thanh địa chỉ theo đường dẫn của trang (`hx-push-url="true"`). Trước khi rời trang, layout chứa nội dung gắn với phiên phải có `hx-history="false"` để HTMX không lưu DOM vào lịch sử `localStorage`, kể cả khi điều hướng từ checkout sang FAQ; `Cache-Control: no-store` không thay thế cơ chế này.
6. Nội dung trang thông tin hiển thị hoàn chỉnh theo đúng loại trang được chọn:
**Nhánh thay thế tiêu biểu**

- 1a1. Người dùng nhập trực tiếp URL `/api/v1/about`, `/api/v1/policy`, `/api/v1/faq` hoặc `/api/v1/size-guide` trên thanh địa chỉ trình duyệt (hoặc mở từ bookmark, chia sẻ liên kết, tải lại trang F5).
- 1a2. Trình duyệt gửi request HTTP thông thường (không có header `HX-Request`).
- 1a3. Hệ thống render toàn bộ trang HTML hoàn chỉnh (bao gồm layout chung: header, thanh menu, giỏ hàng, thông tin phiên người dùng, nội dung trang thông tin tương ứng và footer).

**Ngoại lệ cần xử lý**

- E1.1. Người dùng truy cập một đường dẫn trang thông tin không hợp lệ hoặc không tồn tại (ví dụ: `/info/khong-ton-tai` hoặc gõ sai URL) qua request HTTP thông thường hoặc request HTMX.
- E1.2. Hệ thống xác định trang không tồn tại và trả về mã trạng thái HTTP 404 Not Found.
- E1.3. Hệ thống hiển thị thông báo lỗi "Không tìm thấy trang" kèm liên kết/nút quay về Trang chủ:

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Xem trang Giới thiệu qua liên kết Footer (HTMX)
- AC-2: Xem trang Chính sách qua liên kết Footer (HTMX)
- AC-3: Xem trang FAQ qua liên kết Footer (HTMX)
- AC-4: Truy cập trực tiếp đường dẫn URL của trang thông tin (Full page reload)
- AC-5: Đường dẫn trang không tồn tại qua request thông thường (HTTP 404)
- AC-6: Đường dẫn trang không tồn tại qua request HTMX (HTTP 404)
- AC-7: Kiểm tra HTTP response headers cho trang thông tin
- AC-8: Không thay đổi dữ liệu nghiệp vụ
- AC-9: Back sau đăng xuất không khôi phục DOM của phiên cũ
- AC-10: Trang 404 dùng chung
- AC-11: Xem trang bảng size

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-13-view-info-pages.md`.


## A.14 UC-14: Quản lý sản phẩm
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Nhân viên (Khách hàng và Admin không có quyền truy cập chức năng này).

**Điểm khởi phát:** Nhân viên mở mục Sản phẩm trong portal quản trị.

**Điều kiện trước:** Nhân viên đã đăng nhập thành công vào portal quản trị (UC-02). Hệ thống đã có danh sách Giới tính và danh sách Size cố định theo dữ liệu seed để chọn (không có màn hình quản lý giới tính, size). Sản phẩm thuộc đúng một danh mục và có thể thuộc 0..N bộ sưu tập. Sau khi bất kỳ biến thể nào của sản phẩm thuộc phiếu nhập `CONFIRMED`, Nhân viên vẫn được sửa Mô tả, trạng thái bán, giá bán theo size (UC-16) và danh mục nếu tương thích size. Liên kết bộ sưu tập được quản lý ở UC-17. Các thao tác đổi tên, giới tính, gallery và thêm biến thể bị khóa. Phiếu `DRAFT` hoặc `CANCELLED` chưa kích hoạt khóa chỉnh sửa.

**Luồng chính**

1. Hệ thống hiển thị danh sách sản phẩm có phân trang cố định 20 sản phẩm/trang, sắp xếp theo sản phẩm mới tạo nhất lên đầu (`product_created_at` giảm dần). Màn hình hỗ trợ:
2. Tìm kiếm theo Tên sản phẩm hoặc Mã sản phẩm (`SP-xxxx`).
3. Lọc theo Trạng thái (Tất cả / Đang bán / Ngừng bán), Danh mục (sản phẩm thuộc danh mục đã chọn, qua `catalog.product.product_category_key`), Giới tính.
4. Mỗi dòng hiển thị: Mã sản phẩm, Ảnh đại diện (ảnh vị trí số 1), Tên sản phẩm, Danh mục duy nhất của sản phẩm, Giới tính, Trạng thái (Đang bán / Ngừng bán), Ngày tạo.
5. Nhân viên chọn "Thêm sản phẩm".
6. Nhân viên nhập thông tin sản phẩm:
7. Tên sản phẩm (bắt buộc, tối đa 255 ký tự, không trùng với tên sản phẩm đã có).
**Nhánh thay thế tiêu biểu**

- Điều kiện vào: Nhân viên nhập từ khóa tìm kiếm (theo tên hoặc mã `SP-xxxx`), chọn bộ lọc (trạng thái, danh mục, giới tính) hoặc chuyển trang tại danh sách sản phẩm.
- Xử lý: Hệ thống truy vấn trực tiếp Database (không cache theo quy định portal quản trị), trả về danh sách sản phẩm thỏa mãn điều kiện tìm kiếm/lọc và phân trang tương ứng (20 sản phẩm/trang). Lọc theo danh mục giữ sản phẩm có `product_category_key` bằng khóa danh mục đã chọn.
- Điều kiện vào: Nhân viên chọn sửa một sản phẩm từ danh sách hoặc màn hình chi tiết.

**Ngoại lệ cần xử lý**

- Server kiểm tra lại trong transaction. Request sửa đồng thời Mô tả và trường bị khóa phải rollback toàn bộ, kể cả khi gửi từ form cũ. Tồn kho về 0 không gỡ khóa.
- Thiếu tên sản phẩm hoặc tên chỉ chứa khoảng trắng: hệ thống từ chối lưu và báo "Tên sản phẩm là bắt buộc".
- Tên sản phẩm vượt quá 255 ký tự: hệ thống từ chối lưu và báo "Tên sản phẩm không được vượt quá 255 ký tự".

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Thêm sản phẩm hợp lệ
- AC-2: Thiếu trường bắt buộc
- AC-3: Trùng tên sản phẩm
- AC-3b: Đảm bảo tính duy nhất nguyên tử khi cạnh tranh tạo tên sản phẩm trùng lặp
- AC-4: Tên sản phẩm vượt quá 255 ký tự
- AC-5: Sửa thông tin sản phẩm
- AC-6: Chuyển Đang bán thành công
- AC-6b: Đổi trạng thái sau khi xác nhận phiếu nhập
- AC-7: Mở bán khi chưa có biến thể
- AC-8: Mở bán khi có size chưa có giá
- AC-9: Mở bán khi chưa có ảnh gallery
- AC-10: Ngừng bán sản phẩm
- AC-16: Portal không xóa sản phẩm đã tạo
- AC-17: Quản lý gallery và ảnh đại diện
- AC-18: Chặn xóa ảnh cuối cùng khi sản phẩm đang Đang bán
- AC-19: Tìm kiếm, lọc và phân trang danh sách sản phẩm quản trị
- AC-20: Phân quyền quản lý sản phẩm
- AC-21: Tạo sản phẩm với một danh mục và nhiều size
- AC-22: Ngừng bán sản phẩm giữ lại các biến thể
- AC-23: Đồng bộ chống cạnh tranh giữa chuyển Đang bán và sửa dữ liệu con
- AC-24: (bỏ: biến thể mới luôn có giá, xem UC-15)
- AC-25: Sửa sản phẩm giữ nguyên tên chính nó và cạnh tranh đổi tên sang cùng tên
- AC-26: Xử lý lỗi xóa key Redis sau khi commit DB thành công
- AC-27: Sản phẩm đã nhập kho vẫn được sửa Mô tả
- AC-28: Khóa các trường và thao tác thuộc E10 sau nhập kho, kể cả API và request hỗn hợp
- AC-29: Khóa chỉnh sửa cấu hình chỉ áp dụng sau xác nhận nhập kho
- AC-30: Tuần tự hóa khóa sửa với xác nhận nhập kho
- AC-31: Đổi danh mục khi sửa sản phẩm
- AC-32: Tạo sản phẩm và biến thể nguyên tử
- AC-33: Tải nhiều ảnh khi tạo sản phẩm
- AC-34: Thêm ảnh vào bộ ảnh đã có
- AC-35: Từ chối cả lần lưu khi ảnh hoặc giao dịch bị lỗi
- AC-36: Tải và kiểm tra size theo danh mục
- AC-37: Tạo sản phẩm Free size
- AC-38: Tạo sản phẩm bắt buộc giá theo size

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-14-manage-products.md`.


## A.15 UC-15: Quản lý biến thể theo size
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở mục Quản lý Biến thể của một sản phẩm trong portal quản trị.

**Điều kiện trước:** Nhân viên đã đăng nhập hệ thống với vai trò Nhân viên (UC-02). Sản phẩm đã tồn tại trong hệ thống (UC-14). Hệ thống đã có danh sách Size cố định theo dữ liệu seed (không có màn hình quản lý size). Các biến thể ban đầu được tạo cùng sản phẩm tại UC-14 theo các size Nhân viên chọn; UC-15 dùng để thêm size khi đủ điều kiện. Biến thể đã tạo luôn được giữ và dùng trạng thái bán của sản phẩm cha.

**Luồng chính**

1. Chỉ được thêm biến thể khi sản phẩm chưa có biến thể nào thuộc phiếu nhập `CONFIRMED`. Sau xác nhận nhập kho, Nhân viên vẫn có thể sửa giá của size đã có theo UC-16.
2. Hệ thống hiển thị danh sách biến thể hiện có của sản phẩm, gồm:
3. Mã biến thể tự nhiên SKU (`variant_id`, định dạng `<mã SP>-<SIZE>`).
4. Tên size (`size_name`).
5. Giá bán (`variant_sell_price`): hiển thị số tiền VND hoặc "Chưa có giá".
6. Tồn kho (`variant_quantity`): đọc từ `catalog.variant` của chính module catalog. Tồn kho chỉ hiển thị để xem, không cho chỉnh sửa trực tiếp trên màn hình này.
7. Hệ thống hiển thị khung "Biến thể và giá theo size" với các size thuộc loại size của danh mục sản phẩm. Size đã có biến thể được tick sẵn và khóa checkbox, có nhãn "Đã có" và ô giá điền sẵn giá hiện tại để chỉnh sửa. Dữ liệu cũ chưa có giá hiển thị "Chưa có giá".
**Nhánh thay thế tiêu biểu**

- Điểm rẽ: Bắt đầu từ bước 5 (đánh giá sơ bộ) và được quyết định chính thức tại bước 6 của Main Flow sau khi có khóa sản phẩm cha.
- Điều kiện vào: Danh sách size chọn ở bước 3 có cả size mới và size đã có biến thể trong sản phẩm.
- Xử lý:

**Ngoại lệ cần xử lý**

- Điểm rẽ: Sau khi đối chiếu dữ liệu gửi lên ở bước 6.
- Điều kiện: Nhân viên bấm "Lưu biến thể" khi chưa tick size mới, không đổi giá nào và request không có size đã chọn thuộc luồng 5b.
- Xử lý: Trả 400 và hiển thị "Vui lòng chọn ít nhất một size hoặc sửa giá" tại khối chọn size.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo biến thể theo size và khởi tạo tồn kho
- AC-2: Sinh mã SKU tự nhiên chuẩn hóa
- AC-3: (bỏ: không còn thuộc tính màu)
- AC-4: Biến thể mới có giá đã nhập
- AC-5: Bỏ qua size đã có biến thể và tạo biến thể cho size mới (Flow 5a)
- AC-6: Toàn bộ size đã chọn đều có biến thể (Flow 5b)
- AC-7: Chưa chọn size mới và chưa đổi giá
- AC-8: Tồn kho hiển thị chỉ xem, không cho sửa tay
- AC-14: Portal không xóa biến thể đã tạo
- AC-15: Toàn vẹn Transaction khi tạo biến thể thất bại (Exception E3)
- AC-17: Xử lý lỗi trùng mã SKU hoặc vượt quá độ dài trong lô (Exception E4)
- AC-18: Phân quyền truy cập quản lý biến thể
- AC-19: Thêm size cho sản phẩm Đang bán
- AC-20: (bỏ: không còn thuộc tính màu)
- AC-22: Kiểm soát tương tranh giữa tạo biến thể (UC-15) và cập nhật giá size (UC-16)
- AC-23: Làm mới cache storefront sau khi thay đổi biến thể thành công
- AC-24: Xử lý ngoại lệ kỹ thuật Redis khi làm mới cache
- AC-25: Có phiếu CONFIRMED chặn thêm biến thể của sản phẩm
- AC-26: Chỉ thêm biến thể đúng loại size
- AC-27: Tạo biến thể bắt buộc giá theo size
- AC-28: Ghi đè giá size đã có từ khung biến thể

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-15-manage-variants.md`.


## A.16 UC-16: Quản lý giá bán theo size
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `ready`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở khung "Biến thể và giá theo size" để sửa giá hoặc đặt giá cho biến thể cũ chưa có giá.

**Điều kiện trước:** Nhân viên đã đăng nhập vào portal quản trị (UC-02). Sản phẩm đã tồn tại (UC-14). Sản phẩm đã có biến thể cần sửa giá hoặc đặt giá lần đầu nếu dữ liệu cũ còn `NULL`. Biến thể tạo mới trong UC-14 và UC-15 luôn có giá.

**Luồng chính**

1. Nhân viên có thể sửa giá đã lưu và đặt giá lần đầu cho biến thể cũ còn `NULL` trong khung "Biến thể và giá theo size" của UC-15. Cả hai thao tác áp dụng khi sản phẩm Đang bán hoặc Ngừng bán, kể cả sau xác nhận nhập kho. Giá bán được quản lý độc lập với đơn giá trên phiếu nhập và giá vốn bình quân.
2. Trong khung "Biến thể và giá theo size", hệ thống hiển thị ô giá bán hiện tại (số nguyên VND) bên cạnh mỗi size đã có biến thể.
3. Nhân viên nhập hoặc chỉnh sửa giá bán, sau đó bấm "Lưu biến thể" (`POST /products/{product_key}/variants`). Có thể lưu riêng thay đổi giá hoặc lưu cùng các size mới đã tick theo UC-15.
4. Hệ thống kiểm tra dữ liệu giá của tất cả các size được sửa: mỗi giá bán phải là số nguyên VND lớn hơn 0 và không vượt giới hạn lưu trữ kiểu `numeric(12,0)` (< 10^12 VND); không cho phép để trống nếu size đó đã có giá trước đó.
5. Trong một transaction, khóa dòng sản phẩm cha bằng FOR UPDATE rồi đọc các biến thể và giá bán hiện tại. Xử lý ô trống theo luồng 1a/E1. Bỏ qua giá gửi cho size chưa có biến thể nếu size đó không được tick. Ghi các giá đã thay đổi vào `variant_sell_price`, giữ khóa đến commit/rollback. Cập nhật cả lô, bao gồm biến thể mới nếu có, hoặc rollback toàn bộ theo E4. Thao tác dùng chung khóa sản phẩm với UC-14, UC-15, UC-19 và UC-34.
6. Sau khi commit Database Transaction thành công, hệ thống gửi `DEL catalog:products` tới Redis (theo quy tắc cache BR-002 / Constraints chung). Nếu làm mới Redis thành công, giá mới hiển thị ngay lập tức trên storefront và giỏ hàng; nếu Redis gặp lỗi kết nối hoặc timeout thì chuyển sang nhánh E5. Hệ thống thông báo cập nhật giá thành công.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Đặt giá cho biến thể chưa có giá
- AC-2: (bỏ: không còn thuộc tính màu)
- AC-3: Đặt giá cho biến thể của size được chọn trong transaction
- AC-4: Giá không hợp lệ (nhỏ hơn hoặc bằng 0, số thập phân, chuỗi ký tự, vượt giới hạn lưu trữ)
- AC-5: Chặn xóa trắng giá của size đã có giá
- AC-6: Đổi giá sản phẩm đang bán (ACTIVE) khi Redis hoạt động bình thường
- AC-7: Đổi giá bán và bảo toàn đơn đã tạo
- AC-8: Giỏ đọc giá mới và checkout xác nhận lại báo giá
- AC-9: Phân quyền truy cập (RBAC)
- AC-10: (bỏ: không còn khung bảng giá riêng)
- AC-11: Lưu một size có giá và giữ nguyên size chưa định giá
- AC-12: Lưu theo lô all-or-nothing khi có một size bị lỗi validation
- AC-13: Rollback toàn bộ khi lỗi ghi database giữa chừng
- AC-14: Hủy thao tác giữ nguyên giá cũ
- AC-15: Đổi giá thành công nhưng lỗi làm mới cache Redis (E5)
- AC-16: Kiểm soát tương tranh khi đổi giá và tạo biến thể mới diễn ra đồng thời (Shared Parent Product Lock)
- AC-17: Đặt và sửa giá bán sau xác nhận nhập kho

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-16-manage-size-prices.md`.


## A.17 UC-17: Quản lý danh mục và bộ sưu tập
**Phân loại:** module `catalog`; BR-002; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở mục Danh mục hoặc Bộ sưu tập (nằm ngay dưới mục Sản phẩm, nhóm "Bán hàng") trên sidebar của portal nhân viên.

**Điều kiện trước:** Nhân viên đã đăng nhập vào portal quản trị với vai trò Nhân viên (UC-02).

**Luồng chính**

1. Nhân viên chọn loại cần quản lý: Danh mục hoặc Bộ sưu tập.
2. Hai tab hiển thị danh sách mục ở khung trái và sản phẩm của mục đang chọn ở khung phải (luồng 2c). Tổng số sản phẩm liên kết tính cả Đang bán và Ngừng bán. Tab Bộ sưu tập hiển thị khối "Hiển thị trên trang chủ (n/5)" ở trên cùng, trước danh sách hai khung. Dòng bộ sưu tập có ảnh banner thu nhỏ và nhãn "Trang chủ #n" nếu bộ đang hiển thị ở vị trí n.
3. Nhân viên chọn thêm mới và nhập tên mục.
4. Hai tab có nút "Thêm danh mục" hoặc "Thêm bộ sưu tập" mở popup: ô tên ở trên, bên dưới là danh sách sản phẩm để tick chọn, có tìm theo tên/mã sản phẩm và lọc theo danh mục hiện tại. Danh sách gồm cả Đang bán và Ngừng bán; lựa chọn được giữ khi thay đổi bộ lọc. Có thể không chọn sản phẩm để tạo mục rỗng như trước.
5. Bộ lọc "Bộ sưu tập" chỉ hiển thị các sản phẩm thuộc bộ đã chọn, kết hợp với từ khóa và bộ lọc danh mục hiện tại. Mặc định "Tất cả bộ sưu tập". Nhân viên tự tick từng sản phẩm; đổi bộ lọc không tự tick hay bỏ tick sản phẩm. Bộ rỗng hiển thị "Không tìm thấy sản phẩm phù hợp." Khi lưu, gắn tất cả sản phẩm đang được tick, kể cả sản phẩm đang bị bộ lọc ẩn.
6. Bộ lọc Bộ sưu tập có lựa chọn "Chưa thuộc bộ sưu tập nào". Lọc danh mục theo danh mục hiện tại của sản phẩm.
7. Khi thêm danh mục, phải chọn loại size APPAREL, SHOES hoặc FREE. Sản phẩm được chọn sẽ chuyển từ danh mục cũ.
**Nhánh thay thế tiêu biểu**

- Tại danh sách của loại đang chọn, Nhân viên nhập từ khóa vào ô "Tìm theo tên" và bấm Tìm kiếm.
- Hệ thống chuẩn hóa từ khóa như bước 4 và chỉ hiển thị các mục có tên chứa từ khóa, không phân biệt hoa/thường. [GD-2] Từ khóa rỗng hiển thị toàn bộ danh sách.
- Không có mục nào khớp: hệ thống hiển thị "Không tìm thấy mục phù hợp" và nút Bỏ lọc.

**Ngoại lệ cần xử lý**

- Tên để trống sau khi chuẩn hóa: hệ thống báo lỗi "Tên không được để trống".
- Tên từ 256 ký tự trở lên: hệ thống báo lỗi "Tên vượt quá độ dài cho phép".
- Tên trùng (so sánh không phân biệt hoa/thường trên chuỗi đã chuẩn hóa, được đảm bảo nguyên tử khi ghi kể cả khi có thao tác đồng thời): hệ thống không lưu và báo lỗi "Tên đã tồn tại".

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo danh mục với loại size
- AC-2: Chặn thêm trùng tên (không phân biệt hoa/thường)
- AC-3: Chuẩn hóa khoảng trắng đầu/cuối và gom khoảng trắng nội bộ
- AC-4: Chặn tên để trống
- AC-5: Thêm bộ sưu tập thành công
- AC-6: (bỏ: không còn thuộc tính màu)
- AC-7: (bỏ: không còn quản lý Giới tính, 06/12/2026)
- AC-8: (bỏ: không còn quản lý Size, 06/12/2026)
- AC-9: Sửa tên danh mục thành công
- AC-10: Chặn sửa tên trùng với mục khác cùng loại
- AC-11: (bỏ: không còn quản lý Size, 06/12/2026)
- AC-12: Chặn xóa danh mục đang có sản phẩm
- AC-13: Xóa bộ sưu tập đang có sản phẩm
- AC-14: (bỏ: không còn quản lý Giới tính, 06/12/2026)
- AC-15: (bỏ: không còn thuộc tính màu)
- AC-16: (bỏ: không còn quản lý Size, 06/12/2026)
- AC-17: Xóa mục chưa được sử dụng
- AC-18: Phân quyền - Chặn Admin truy cập
- AC-19: Phân quyền - Chặn người dùng chưa đăng nhập hoặc Khách hàng
- AC-20: Xóa cache storefront sau commit cập nhật phân loại
- AC-21: Chặn tên Danh mục/Bộ sưu tập vượt quá 255 ký tự
- AC-22: (bỏ: không còn quản lý Giới tính/Size, 06/12/2026)
- AC-23: Chuyển hoặc thêm sản phẩm đồng thời với xóa mục
- AC-24: Xử lý lỗi Redis sau khi cơ sở dữ liệu đã commit thành công
- AC-25: (bỏ: đổi tên danh mục không còn bị chặn theo phiếu nhập, 06/12/2026)
- AC-26: (bỏ: không còn quản lý Size, 06/12/2026)
- AC-27: (bỏ: đổi tên không còn kiểm tra phiếu nhập, 06/12/2026)
- AC-28: (bỏ: không còn quản lý Size, 06/12/2026)
- AC-29: Tạo, thay và giữ ảnh banner bộ sưu tập
- AC-30: Đổi tên bộ sưu tập đang được sử dụng
- AC-31: Chặn thêm bộ sưu tập thiếu ảnh banner
- AC-32: Lưu danh sách và thứ tự bộ sưu tập trên trang chủ
- AC-33: Từ chối danh sách trang chủ không hợp lệ
- AC-34: Hoán đổi bộ sưu tập khi đủ 5
- AC-35: Tìm danh mục theo tên
- AC-36: Tìm bộ sưu tập theo tên
- AC-37: Chuyển nhiều sản phẩm vào danh mục
- AC-38: Thêm và gỡ sản phẩm đã nhập kho
- AC-39: Không thể gỡ sản phẩm khỏi danh mục
- AC-40: Gỡ nhiều sản phẩm khỏi bộ sưu tập
- AC-41: Thêm sản phẩm đã có trong mục
- AC-42: Thêm sản phẩm vào mục vừa bị xóa
- AC-43: Sắp xếp tên danh mục và bộ sưu tập
- AC-44: Sắp xếp theo số sản phẩm liên kết
- AC-45: Kết hợp tìm kiếm và sắp xếp
- AC-46: Đổi sắp xếp tự cập nhật danh sách
- AC-47: Bỏ lọc và khôi phục sắp xếp mặc định
- AC-48: Popup thêm danh mục có tìm kiếm và bộ lọc sản phẩm
- AC-49: Tạo danh mục cùng các sản phẩm đã chọn
- AC-50: Rollback toàn bộ khi sản phẩm hoặc liên kết không hợp lệ
- AC-51: Giữ dữ liệu khi popup tạo danh mục báo lỗi
- AC-52: Lọc sản phẩm theo bộ sưu tập trong popup thêm danh mục
- AC-53: Lọc sản phẩm chưa thuộc bộ sưu tập
- AC-54: Popup thêm bộ sưu tập có banner và bộ lọc sản phẩm
- AC-55: Tạo bộ sưu tập cùng các sản phẩm đã chọn
- AC-56: Xử lý lỗi popup tạo bộ sưu tập
- AC-57: Xem trước ảnh banner ngay trong ô chọn tệp
- AC-58: Danh mục mở mặc định theo số sản phẩm giảm dần
- AC-59: Lọc hai khung Danh mục độc lập
- AC-60: Phân trang sản phẩm trong danh mục
- AC-61: (Thay bằng AC-39 từ 10/12/2026)
- AC-62: Lọc và sắp xếp danh sách bộ sưu tập
- AC-63: Lọc độc lập và phân trang hai khung Bộ sưu tập
- AC-64: Chuyển hướng liên kết chi tiết Bộ sưu tập cũ
- AC-65: Chọn và gỡ nhiều sản phẩm trong bộ sưu tập
- AC-66: Mở bộ sưu tập hợp lệ sau khi ghi
- AC-67: Giữ trạng thái hai khung khi lưu Trang chủ và giải phóng vị trí khi xóa bộ
- AC-68: Chặn đổi loại size không tương thích
- AC-69: Từ chối chuyển lô có size ngoài loại danh mục đích

**Nguồn đặc tả:** `specs/use-cases/catalog/UC-17-manage-taxonomy.md`.


## A.18 UC-18: Quản lý giỏ hàng
**Phân loại:** module `shopping`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách vãng lai, Khách hàng

**Điểm khởi phát:** Khách bấm "Thêm vào giỏ" trên trang chi tiết sản phẩm, thêm nhanh từ thẻ sản phẩm, hoặc mở trang giỏ hàng.

**Điều kiện trước:** Biến thể theo size tồn tại trong hệ thống.

**Luồng chính**

1. Khách chọn size và số lượng trên trang chi tiết sản phẩm và bấm "Thêm vào giỏ".
2. Hệ thống đọc trạng thái sản phẩm cha, giá và tồn của size trực tiếp từ DB qua facade Catalog. Sản phẩm phải `ACTIVE` và size phải có giá dương. Nếu dòng không mua được thì áp dụng E7. Nếu số lượng mới vượt tồn hiện hành thì áp dụng E1. Chỉ thêm hoặc cập nhật dòng khi yêu cầu hợp lệ.
3. Khách mở trang giỏ hàng.
4. Hệ thống hiển thị từng dòng: ảnh, tên sản phẩm, size, đơn giá hiện tại (đã áp khuyến mãi theo sản phẩm), số lượng, thành tiền và tạm tính của giỏ.
5. Khách đổi số lượng hoặc xóa dòng; hệ thống cập nhật lại thành tiền và tạm tính.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Thêm biến thể còn hàng vào giỏ
- AC-2: Thêm biến thể đã có trong giỏ
- AC-3: Vượt tồn kho
- AC-4: Xóa dòng
- AC-5: Khách vãng lai dùng giỏ
- AC-6: Gộp giỏ khi đăng nhập
- AC-7: Biến thể hết hàng trong giỏ
- AC-8: Giỏ của Khách hàng lưu trên tài khoản
- AC-9: Gộp giỏ khi tồn kho thay đổi
- AC-10: Mất phản hồi sau khi lưu giỏ
- AC-11: Gửi đồng thời cùng yêu cầu gộp
- AC-12: Chặn thêm mọi size từ giao diện cũ sau khi sản phẩm ngừng bán
- AC-13: Kiểm tra tồn kho hiện hành khi thêm từ giao diện cũ
- AC-14: Chặn khách vãng lai thêm giỏ khi sản phẩm đã ngừng bán
- AC-15: Số trên biểu tượng giỏ hàng đúng ở mọi trang
- AC-16: Khách vãng lai chuyển trang
- AC-17: Quay lại trang trước bằng nút Back
- AC-18: Khung thêm nhanh hiển thị size theo thứ tự và khóa size hết hàng
- AC-19: Một biến thể bán được hiển thị một nút thêm vào giỏ hàng
- AC-20: Thẻ hết hàng không hiển thị khung thêm nhanh
- AC-21: Thẻ yêu thích và thẻ sản phẩm liên quan dùng chung khung thêm nhanh

**Nguồn đặc tả:** `specs/use-cases/shopping/UC-18-manage-cart.md`.


## A.19 UC-19: Đặt hàng thanh toán COD
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng

**Điểm khởi phát:** Khách bấm "Đặt hàng" trên trang giỏ hàng.

**Điều kiện trước:** Khách đã đăng nhập. Giỏ có ít nhất một dòng để mở checkout. Chỉ được xác nhận đặt hàng khi mọi dòng còn bán và đủ tồn cho số lượng đã chọn.

**Luồng chính**

1. Hệ thống mở biểu mẫu với các trường tên người nhận, số điện thoại nhận hàng, và địa chỉ nhận hàng gồm số nhà và đường, phường/xã, tỉnh/thành phố. Khách có thể nhập tay ngay.
2. Khách nhập thông tin nhận hàng hoặc bấm "Sử dụng thông tin hồ sơ". Nếu hồ sơ có đủ họ tên, ngày sinh, số điện thoại và địa chỉ hợp lệ, hệ thống sao chép tên, số điện thoại và địa chỉ vào biểu mẫu. Nếu hồ sơ chưa đầy đủ, áp dụng 2a. Khách vẫn có thể sửa các trường nhận hàng trước khi xác nhận. Đơn lưu thông tin nhận hàng cuối cùng trên biểu mẫu.
3. Khách xác nhận phương thức "Thanh toán khi nhận hàng (COD)" và có thể nhập mã voucher. Ở giai đoạn 1, COD là phương thức duy nhất có thể chọn. Lựa chọn chuyển khoản QR hiển thị mờ, bị vô hiệu hóa và có nhãn "Sắp ra mắt".
4. Hệ thống tính và hiển thị: tạm tính trước khuyến mãi sản phẩm, giảm theo sản phẩm, mức giảm do UC-31 chọn (tối đa 1 khuyến mãi: theo hóa đơn hoặc voucher), phí vận chuyển cố định, tổng thanh toán. Mọi mức giảm tính theo phần trăm, tiền làm tròn `ROUND_HALF_UP` về số nguyên VND.
5. Khách bấm "Xác nhận đặt hàng".
6. Trong cùng một transaction, hệ thống gọi Service công khai của `catalog` để khóa các dòng sản phẩm cha theo thứ tự `product_key` tăng dần, dùng chung giao thức `FOR UPDATE` với UC-14/15, rồi kiểm tra trực tiếp từ DB rằng sản phẩm cha có `product_status = ACTIVE` và size có giá hợp lệ (không dùng cache storefront); giữ khóa từ trước kiểm tra đến commit/rollback. Nếu dòng không còn mua được thì áp dụng E7. Sau đó, hệ thống kiểm tra lại tồn kho từng dòng (`catalog.variant.variant_quantity`) qua Service công khai catalog, giá hiện tại, điều kiện và lượt còn lại của khuyến mãi được chọn; trừ tồn kho, tăng lượt đã dùng của khuyến mãi được chọn (voucher hoặc khuyến mãi theo hóa đơn) `[GD]`, tạo đơn ở trạng thái "Chưa xử lý" với phương thức COD, lưu lịch sử trạng thái đơn và xóa các dòng đã đặt khỏi giỏ `[GD]`.
7. Sau khi transaction thành công, hệ thống hiển thị trang đặt hàng thành công kèm mã đơn.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Đặt hàng COD thành công
- AC-2: Tổng thanh toán đúng công thức
- AC-3: Làm tròn tiền giảm
- AC-4: Đơn chỉ gắn 1 khuyến mãi
- AC-5: Hết hàng lúc xác nhận
- AC-6: Chưa đăng nhập
- AC-7: Thiếu thông tin nhận hàng
- AC-8: Hai khách tranh nhau sản phẩm cuối
- AC-9: Kiểm tra lại giá và khuyến mãi
- AC-10: Lỗi cập nhật giỏ khi tạo đơn
- AC-11: Lượt giảm nhưng khuyến mãi vẫn hợp lệ
- AC-12: Chặn đặt COD khi size không có giá hợp lệ
- AC-13: Đọc lại trạng thái sau khi chờ khóa sản phẩm cha
- AC-14: Chặn đặt COD từ báo giá cũ khi sản phẩm cha ngừng bán
- AC-15: Sao chép thông tin nhận hàng từ hồ sơ khi khách yêu cầu
- AC-16: Dùng thông tin nhận hàng khác với hồ sơ
- AC-17: Hồ sơ chưa đầy đủ vẫn đặt hàng bằng cách nhập tay
- AC-18: Mở biểu mẫu hồ sơ và tự điền sau khi lưu
- AC-19: Quay lại nhập tay khi chưa cập nhật hồ sơ
- AC-20: Checkout giai đoạn 1 chỉ cho đặt đơn COD

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-19-place-order-cod.md`.


## A.20 UC-20: Đặt hàng thanh toán chuyển khoản QR
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng

**Điểm khởi phát:** Khách chọn phương thức "Chuyển khoản qua mã QR" trên trang thanh toán và bấm "Xác nhận đặt hàng".

**Điều kiện trước:** Khách đã đăng nhập. Giỏ có ít nhất một dòng để mở checkout. Chỉ được xác nhận đặt hàng khi mọi dòng còn bán và đủ tồn cho số lượng đã chọn.

**Luồng chính**

1. Khách thực hiện bước 1–4 và luồng 2a của UC-19 để nhập tay hoặc bấm "Sử dụng thông tin hồ sơ". Khi hồ sơ chưa đầy đủ, khách có thể lưu thông tin còn thiếu ngay tại checkout để tự điền. Khách chọn phương thức "Chuyển khoản qua mã QR".
2. Khách bấm "Xác nhận đặt hàng".
3. Trong cùng một transaction, hệ thống gọi Service công khai của `catalog` để khóa sản phẩm cha `FOR UPDATE` dùng chung với UC-14/15 như bước 6 UC-19 (khóa theo `product_key` tăng dần, giữ từ trước kiểm tra đến commit/rollback), rồi kiểm tra trực tiếp từ DB rằng sản phẩm cha có `product_status = ACTIVE` và size có giá hợp lệ; không dùng cache storefront. Nếu dòng không còn mua được thì áp dụng E6. Sau đó, hệ thống kiểm tra lại tồn kho (`catalog.variant.variant_quantity`) qua Service công khai catalog, giá hiện tại, điều kiện và lượt còn lại của khuyến mãi được chọn; trừ tồn kho, tăng lượt đã dùng của khuyến mãi được chọn (voucher hoặc khuyến mãi theo hóa đơn) `[GD]`, sinh mã đơn 8 ký tự Crockford Base32 không trùng, tạo đơn trạng thái "Chưa xử lý", thanh toán "Chưa thanh toán", hạn thanh toán = thời điểm đặt + 24 giờ, lưu lịch sử trạng thái đơn và xóa các dòng đã đặt khỏi giỏ `[GD]`.
4. Sau khi transaction thành công, hệ thống hiển thị mã VietQR gồm: tài khoản nhận chuyển khoản (hard-code), số tiền = tổng thanh toán, nội dung chuyển khoản = `SOBIE` + mã đơn; kèm số tài khoản, nội dung chuyển khoản dạng chữ để khách chuyển tay, và hạn thanh toán.
5. Khách chuyển khoản; SePay báo giao dịch qua webhook và hệ thống tự đối soát (UC-25), không cần ai bấm xác nhận.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Đặt hàng QR thành công
- AC-2: Nội dung mã QR
- AC-3: Mã đơn đúng định dạng và không trùng
- AC-4: Xem lại mã QR
- AC-5: Không hiện QR khi đơn đã thanh toán
- AC-6: Hết hàng lúc xác nhận
- AC-7: Đơn QR chỉ gắn 1 khuyến mãi, tiền giảm theo phần trăm
- AC-8: Kiểm tra lại giá và khuyến mãi
- AC-9: Không hiện QR khi đơn đã hủy nhưng còn hạn
- AC-10: Lượt giảm nhưng khuyến mãi vẫn hợp lệ
- AC-11: Chặn đặt QR khi size không có giá hợp lệ
- AC-12: Đọc lại trạng thái sau khi chờ khóa sản phẩm cha
- AC-13: Chặn đặt QR từ báo giá cũ khi sản phẩm cha ngừng bán

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-20-place-order-qr.md`.


## A.21 UC-21: Theo dõi đơn hàng
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng

**Điểm khởi phát:** Khách mở trang "Đơn hàng của tôi".

**Điều kiện trước:** Khách đã đăng nhập.

**Luồng chính**

1. Hệ thống hiển thị danh sách đơn của khách, mới nhất trước, 10 đơn/trang: mã đơn, ngày đặt, tổng thanh toán, phương thức thanh toán, trạng thái đơn, trạng thái thanh toán. Tab “Giao thất bại” hiển thị số đơn ở trạng thái `DELIVERY_FAILED`; phân trang giữ tab đang chọn. Số trang thiếu hoặc không hợp lệ về trang 1; số trang vượt giới hạn về trang cuối.
2. Khách chọn một đơn.
3. Hệ thống hiển thị chi tiết: các dòng hàng (tên, size, số lượng, đơn giá), tạm tính, mức giảm, phí vận chuyển, tổng thanh toán, thông tin nhận hàng, trạng thái đơn hiện tại.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Danh sách đơn của khách
- AC-2: Chi tiết đơn
- AC-3: Trạng thái cập nhật khi giao hàng
- AC-4: Không xem được đơn của người khác
- AC-5: Nút hủy chỉ hiện khi "Chưa xử lý"

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-21-track-order.md`.


## A.22 UC-22: Hủy đơn hàng
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng (hủy đơn của mình) Nhân viên (hủy đơn trong khu vực quản trị)

**Điểm khởi phát:** Khách bấm "Hủy đơn" trong chi tiết đơn của mình; hoặc Nhân viên bấm "Hủy đơn" trong chi tiết đơn ở trang quản lý đơn hàng.

**Điều kiện trước:** Người thao tác đã đăng nhập. Khách hàng: đơn thuộc khách và đang "Chưa xử lý". Nhân viên: đơn đang "Chưa xử lý", "Đã xác nhận" hoặc "Chờ lấy hàng" (đơn vị vận chuyển chưa nhận hàng).

**Luồng chính**

1. Hệ thống chỉ hiển thị nút "Hủy đơn" cho Khách hàng trên đơn của mình ở trạng thái "Chưa xử lý"; cho Nhân viên trên đơn "Chưa xử lý", "Đã xác nhận" hoặc "Chờ lấy hàng". Người thao tác bấm nút này; yêu cầu gửi trực tiếp vẫn phải được kiểm tra quyền và trạng thái ở bước 4.
2. Hệ thống hiển thị popup xác nhận hủy:
3. Khách hàng: chỉ hỏi xác nhận.
4. Nhân viên: bắt buộc nhập lý do hủy, tối đa 500 ký tự `[GD]`.
5. Người thao tác bấm xác nhận.
6. Trong cùng một transaction, hệ thống: khóa và kiểm tra lại trạng thái đơn còn được phép hủy theo vai trò, chuyển đơn sang "Đã hủy", cộng lại tồn kho các dòng hàng, hoàn lượt của voucher hoặc khuyến mãi theo hóa đơn đã áp cho đơn, và lưu lịch sử trạng thái đơn (kèm lý do nếu Nhân viên hủy). Sau khi commit thành công, gửi `DEL catalog:products` nếu biến thể chuyển tồn từ 0 lên dương. [GD] Gửi `DEL catalog:home_vouchers` nếu hoàn lượt làm voucher từ hết lượt thành còn lượt. Nếu Redis lỗi, ghi log cảnh báo và giữ kết quả đã lưu.
7. Hệ thống báo hủy thành công. Nếu đơn đang "Chờ lấy hàng", đơn biến mất khỏi Trang giả lập vận chuyển.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Khách hủy đơn chưa xử lý
- AC-2: Hoàn lượt voucher
- AC-3: Hoàn lượt khuyến mãi theo hóa đơn
- AC-4: Lưu lịch sử khi khách hủy
- AC-5: Khách không hủy được đơn đã xác nhận
- AC-6: Đơn QR đã thanh toán (giai đoạn 2)
- AC-7: Tranh chấp với Nhân viên
- AC-8: Nhân viên hủy đơn kèm lý do
- AC-9: Bắt buộc nhập lý do
- AC-10: Nhân viên hủy đơn "Chờ lấy hàng"
- AC-11: Không hủy được sau khi vận chuyển đã nhận hàng
- AC-12: Khách không thấy lý do hủy
- AC-13: Hủy thất bại phải rollback
- AC-14: Hủy lặp không hoàn dữ liệu lần hai

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-22-cancel-order.md`.


## A.23 UC-23: Xác nhận đơn hàng
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở trang quản lý đơn hàng trong khu vực quản trị.

**Điều kiện trước:** Nhân viên đã đăng nhập.

**Luồng chính**

1. Giai đoạn 1 nghiệm thu quy trình xác nhận và bộ lọc với đơn COD. Các yêu cầu riêng về QR được đánh dấu giai đoạn 2.
2. Màn hình "Quản lý đơn hàng" dạng **main–sub** trên cùng một trang: bộ lọc nằm trên cùng, phủ cả hai khung; bên trái (~40%) là danh sách đơn, bên phải (~60%) là chi tiết đơn đang chọn. Màn hình hẹp thì xếp dọc: danh sách trên, chi tiết dưới.
3. (A) Đầu: "Chi tiết đơn hàng #MÃ", badge trạng thái đơn, ngày giờ đặt đầy đủ, mã hóa đơn (liên kết sang trang hóa đơn UC-27 với hóa đơn đó được chọn) hoặc "Chưa có"; các nút **Xác nhận** / **Hủy đơn** / **Bàn giao vận chuyển** theo đúng quyền và điều kiện hiện hành.
4. (B) Sản phẩm và tổng tiền: bảng Sản phẩm (ảnh nhỏ, tên, SKU, phân loại) | SL | Đơn giá | Giảm giá | Thành tiền, cột tiền căn phải, không giảm giá thì hiện "—"; dưới bảng là Tạm tính, Giảm giá đơn, Phí vận chuyển và Tổng thanh toán (màu teal). Dùng lại quy tắc tính tiền hiện có, không trừ giảm giá hai lần.
5. (C) Thanh toán: phương thức và badge trạng thái thanh toán riêng.
6. (D) Khách hàng & giao hàng: khách hàng, SĐT, email, người nhận, địa chỉ giao hàng; desktop chia 2 cột.
7. (E) Lịch sử trạng thái dạng timeline dọc, mới nhất ở trên: thời gian, người thực hiện, ghi chú/lý do hủy; bước thường màu teal, Đã hủy / Giao không thành công màu cảnh báo.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Xác nhận đơn COD
- AC-2: Không có nút "Từ chối"
- AC-3: Không xác nhận đơn QR chưa thanh toán (giai đoạn 2)
- AC-4: Xác nhận đơn QR đã thanh toán (giai đoạn 2)
- AC-5: Đơn đã bị khách hủy
- AC-6: Lọc danh sách theo trạng thái
- AC-7: Không trừ tồn kho lần hai
- AC-8: Xác nhận thất bại phải rollback
- AC-9: Partial match mã đơn, không phân biệt hoa thường, hỗ trợ `#`
- AC-10: Tìm theo tên khách hoặc SĐT (OR)
- AC-11: AND giữa tìm kiếm, trạng thái và thời gian
- AC-12: Lọc thời gian theo Asia/Ho_Chi_Minh, gồm cả ngày kết thúc
- AC-13: Reset trang 1 khi đổi bộ lọc
- AC-14: Không có kết quả
- AC-15: Sắp xếp mặc định theo created_at giảm dần
- AC-16: Không phân biệt dấu tiếng Việt trên tên khách
- AC-17: Lọc theo tổng thanh toán đơn
- AC-18: Vùng tùy chỉnh ẩn mặc định và độc lập
- AC-19: Validation khoảng ngày tùy chỉnh
- AC-20: Validation và hiển thị khoảng giá trị tùy chỉnh
- AC-21: Đặt lại bộ lọc danh sách đơn
- AC-22: Dropdown Phương thức TT — lọc COD và QR (giai đoạn 2)
- AC-23: Phương thức TT AND với lọc khác; bỏ qua payment_status trên URL
- AC-24: Màn hình main–sub — danh sách 5 cột và chi tiết đơn đang chọn

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-23-confirm-order.md`.


## A.24 UC-24: Tự hủy đơn chuyển khoản quá hạn
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Hệ thống (tác vụ chạy định kỳ)

**Điểm khởi phát:** Tác vụ định kỳ chạy, mỗi 5 phút một lần `[GD]`.

**Điều kiện trước:** Có đơn QR ở trạng thái "Chưa xử lý", "Chưa thanh toán", thời điểm hiện tại ≥ thời điểm đặt + 24 giờ.

**Luồng chính**

1. Hệ thống tìm các đơn QR "Chưa xử lý", "Chưa thanh toán" đã quá 24 giờ kể từ lúc đặt.
2. Với từng đơn, trong một transaction: kiểm tra lại đơn vẫn "Chưa xử lý" và "Chưa thanh toán", chuyển sang "Đã hủy" với lý do "Quá hạn thanh toán", cộng lại tồn kho, hoàn lượt của voucher hoặc khuyến mãi theo hóa đơn `[GD]` đã áp cho đơn, và lưu lịch sử trạng thái đơn với nguồn là Hệ thống. Sau khi commit thành công, gửi `DEL catalog:products` nếu biến thể chuyển tồn từ 0 lên dương. [GD] Gửi `DEL catalog:home_vouchers` nếu hoàn lượt làm voucher từ hết lượt thành còn lượt. Nếu Redis lỗi, ghi log cảnh báo và giữ kết quả đã lưu.
3. Khách thấy đơn ở "Đã hủy" trong UC-21; mã QR không còn hiển thị.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Hủy đơn quá 24 giờ
- AC-2: Chưa đủ 24 giờ thì không hủy
- AC-3: Đơn đã thanh toán không bị hủy
- AC-4: Đơn COD không bị ảnh hưởng
- AC-5: Hoàn lượt voucher
- AC-6: Hoàn lượt khuyến mãi theo hóa đơn
- AC-7: Lưu lịch sử trạng thái

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-24-auto-cancel-overdue-qr-order.md`.


## A.25 UC-25: Tự đối soát chuyển khoản qua webhook SePay
**Phân loại:** module `payment`; BR-006, BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** SePay (dịch vụ theo dõi biến động số dư, gửi webhook về website). Không có người bấm xác nhận.

**Điểm khởi phát:** Tài khoản ngân hàng của cửa hàng nhận một khoản tiền; SePay gửi webhook về địa chỉ nhận webhook của website.

**Điều kiện trước:** Tài khoản ngân hàng của cửa hàng đã liên kết với SePay; SePay đã cấu hình URL webhook trỏ về website (giai đoạn demo: địa chỉ ngrok) và API key. Cấu hình nhận diện mã thanh toán trên SePay dùng tiền tố `SOBIE` và phần mã 8 ký tự. API key webhook được nạp từ biến môi trường của website.

**Luồng chính**

1. SePay gửi webhook gồm: mã giao dịch của SePay, ngân hàng, số tài khoản nhận, số tiền vào, nội dung chuyển khoản, mã tham chiếu, thời điểm giao dịch.
2. Hệ thống kiểm tra API key trong request khớp với API key cấu hình.
3. Hệ thống kiểm tra mã giao dịch SePay chưa từng được xử lý.
4. Hệ thống tìm trong nội dung chuyển khoản chuỗi `SOBIE` + 8 ký tự Crockford Base32 và lấy ra mã đơn `[GD]`.
5. Trong cùng một database transaction, hệ thống:
6. Tìm đơn có mã đơn đó, khóa dòng đơn để chống cập nhật song song.
7. Kiểm tra đơn là đơn chuyển khoản QR, đang "Chưa xử lý", "Chưa thanh toán", chưa quá hạn 24 giờ, và số tiền vào ≥ tổng thanh toán của đơn.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Chuyển khoản đúng
- AC-2: Chuyển thừa
- AC-3: Chuyển thiếu
- AC-4: Không cộng dồn, chuyển lại đúng thì tự cập nhật
- AC-5: Nội dung không có mã đơn
- AC-6: Đơn đã hủy hoặc quá hạn
- AC-7: Webhook gửi trùng
- AC-8: Sai API key
- AC-9: Demo với sản phẩm 2.000đ

**Nguồn đặc tả:** `specs/use-cases/payment/UC-25-confirm-bank-transfer.md`.


## A.26 UC-26: Tự xuất hóa đơn
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Hệ thống

**Điểm khởi phát:** Đơn chuyển sang trạng thái "Giao thành công" (do Trang giả lập vận chuyển cập nhật ở UC-36).

**Điều kiện trước:** Đơn ở trạng thái "Giao thành công" và chưa có hóa đơn.

**Luồng chính**

1. Sau khi UC-36 ghi nhận đơn "Giao thành công", hệ thống nhận sự kiện; với đơn COD, ghi nhận "Đã thanh toán" theo giả định hiện có, không ghi lịch sử cho thay đổi thanh toán. Việc ghi nhận này độc lập với kết quả xuất hóa đơn.
2. Hệ thống tạo hóa đơn cho đơn gồm mã hóa đơn, mã đơn, thời điểm xuất và snapshot tại thời điểm xuất: tên sản phẩm, URL ảnh sản phẩm (nếu có), đơn giá gốc, đơn giá sau giảm, số lượng, tiền giảm, phí vận chuyển, tổng thanh toán, địa chỉ, người đặt, số điện thoại, email, phương thức thanh toán, trạng thái thanh toán.
3. Trước khi tạo hoặc thử xuất lại, hệ thống kiểm tra hóa đơn hiện có và bảo đảm mỗi đơn chỉ có một hóa đơn.
4. Hóa đơn ở chế độ chỉ đọc, không sửa và không xóa; mỗi đơn có tối đa một hóa đơn kể cả khi sự kiện được gửi lại.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Xuất hóa đơn khi giao thành công
- AC-2: Không xuất hóa đơn khi giao không thành công
- AC-3: Không tạo trùng
- AC-4: Hóa đơn không đổi khi dữ liệu gốc thay đổi
- AC-5: Đơn COD được ghi nhận đã thanh toán
- AC-6: Hai tác vụ xuất hóa đơn đồng thời
- AC-7: Thử lại sau lỗi tạo hóa đơn

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-26-issue-invoice.md`.


## A.27 UC-27: Xem hóa đơn
**Phân loại:** module `ordering`; BR-003; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng, Nhân viên

**Điểm khởi phát:** Khách hàng bấm "Xem hóa đơn" trong chi tiết đơn đã giao thành công. Nhân viên mở danh sách hóa đơn tại `/admin/invoices` hoặc bấm mã hóa đơn trong chi tiết đơn.

**Điều kiện trước:** Người xem đã đăng nhập. Đơn đã có hóa đơn (UC-26).

**Luồng chính**

1. Người xem mở hóa đơn.
2. Hệ thống kiểm tra quyền xem: Khách hàng chỉ xem hóa đơn của đơn mình; Nhân viên xem mọi hóa đơn.
3. Hệ thống hiển thị hóa đơn: mã hóa đơn, mã đơn, thời điểm xuất (giờ Asia/Ho_Chi_Minh), thông tin khách và nhận hàng, các dòng hàng (tên, phân loại/size, ảnh nếu snapshot có, số lượng, đơn giá, giảm giá, thành tiền), tạm tính, mức giảm, phí vận chuyển, tổng thanh toán, phương thức thanh toán, trạng thái thanh toán.
4. Hóa đơn chỉ đọc; không có thao tác sửa hoặc xóa.
**Nhánh thay thế tiêu biểu**

- Khi lọc, sắp xếp hoặc đổi trang, giữ hóa đơn đang xem nếu còn trên trang kết quả. Nếu không, chọn hóa đơn đầu trang. Nếu trang rỗng, để trống khung chi tiết. Liên kết trực tiếp có `selected` và không có `page` mở trang chứa hóa đơn, bỏ bộ lọc đang che hóa đơn nếu cần.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Khách xem hóa đơn của mình
- AC-2: Khách không xem được hóa đơn của người khác
- AC-3: Nhân viên xem mọi hóa đơn
- AC-4: Không có thao tác sửa
- AC-5: Đơn chưa giao thành công
- AC-6: Tìm kiếm danh sách hóa đơn theo nhiều trường
- AC-7: Lọc danh sách hóa đơn theo PTTT, thời gian xuất và tổng snapshot
- AC-8: Vùng tùy chỉnh danh sách hóa đơn ẩn mặc định và độc lập
- AC-9: Validation khoảng ngày và giá trị tùy chỉnh trên danh sách hóa đơn
- AC-10: Đặt lại bộ lọc danh sách hóa đơn

**Nguồn đặc tả:** `specs/use-cases/ordering/UC-27-view-invoice.md`.


## A.28 UC-28: Quản lý khuyến mãi theo sản phẩm
**Phân loại:** module `promotion`; BR-004; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở màn hình quản lý khuyến mãi theo sản phẩm để tạo hoặc kết thúc (ngừng) một chương trình khuyến mãi.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02). Sản phẩm cần áp khuyến mãi đã tồn tại (UC-14).

**Luồng chính**

1. Nhân viên chọn "Tạo khuyến mãi theo sản phẩm".
2. Nhân viên nhập phần trăm giảm và chọn **một** sản phẩm được áp dụng. Không có ngày bắt đầu, ngày kết thúc.
3. Hệ thống kiểm tra dữ liệu hợp lệ và sản phẩm được chọn chưa thuộc khuyến mãi theo sản phẩm nào khác chưa kết thúc.
4. Hệ thống hiển thị popup xác nhận tóm tắt khuyến mãi: phần trăm giảm, sản phẩm, kèm lưu ý "Khuyến mãi có hiệu lực ngay khi xác nhận; đã tạo thì không thể sửa, chỉ có thể kết thúc".
5. Nhân viên bấm "Xác nhận".
6. Hệ thống lưu khuyến mãi với loại PRODUCT, trạng thái bật và commit. Sau commit, gửi `DEL catalog:products`. Khuyến mãi có hiệu lực ngay. Không lưu thời điểm tạo hay kết thúc.
7. Từ lúc tạo cho đến khi Nhân viên kết thúc chương trình, giá sau giảm = giá bán theo size × (100% − phần trăm giảm), làm tròn `ROUND_HALF_UP` về số nguyên VND; giá này được hiển thị trên trang chi tiết sản phẩm (UC-12) và dùng khi tính tiền đơn (UC-31).

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo khuyến mãi hợp lệ
- AC-2: Popup xác nhận trước khi lưu
- AC-3: Hủy tại popup xác nhận
- AC-4: Có hiệu lực ngay khi tạo
- AC-5: Thiếu hoặc sai dữ liệu
- AC-6: Sản phẩm đã thuộc khuyến mãi khác
- AC-7: Không có thao tác sửa
- AC-8: Kết thúc chương trình
- AC-9: Không giới hạn số lượng áp dụng
- AC-10: Làm tròn giá sau giảm

**Nguồn đặc tả:** `specs/use-cases/promotion/UC-28-manage-product-promotion.md`.


## A.29 UC-29: Quản lý khuyến mãi theo giá trị hóa đơn
**Phân loại:** module `promotion`; BR-004; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở màn hình quản lý khuyến mãi theo giá trị hóa đơn để tạo hoặc ngừng một khuyến mãi.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02).

**Luồng chính**

1. Nhân viên chọn "Tạo khuyến mãi theo hóa đơn".
2. Nhân viên nhập giá trị đơn tối thiểu, phần trăm giảm, số lượng được áp dụng, ngày bắt đầu và ngày kết thúc.
3. Hệ thống kiểm tra dữ liệu hợp lệ.
4. Hệ thống hiển thị popup xác nhận tóm tắt khuyến mãi: giá trị đơn tối thiểu, phần trăm giảm, số lượng được áp dụng, thời gian hiệu lực, kèm lưu ý "Khuyến mãi đã tạo không thể sửa, chỉ có thể ngừng".
5. Nhân viên bấm "Xác nhận".
6. Hệ thống lưu khuyến mãi với loại ORDER, số lượng đã dùng = 0, rồi commit.
7. Trong thời gian hiệu lực và khi số lượng đã dùng còn nhỏ hơn số lượng được áp dụng, khuyến mãi được xét khi tính mức giảm cho đơn (UC-31). Mỗi đơn được tạo với khuyến mãi này làm số lượng đã dùng tăng 1.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo khuyến mãi hợp lệ
- AC-2: Popup xác nhận trước khi lưu
- AC-3: Hủy tại popup xác nhận
- AC-4: Dữ liệu không hợp lệ
- AC-5: Không có thao tác sửa
- AC-6: Ngừng khuyến mãi
- AC-7: Hết lượt áp dụng
- AC-8: Tăng số lượng đã dùng
- AC-9: Lọc theo khoảng thời gian
- AC-10: Trạng thái hiển thị
- AC-11: Hết hiệu lực đúng mốc hết ngày kết thúc

**Nguồn đặc tả:** `specs/use-cases/promotion/UC-29-manage-order-promotion.md`.


## A.30 UC-30: Quản lý voucher
**Phân loại:** module `promotion`; BR-004; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở màn hình quản lý voucher để tạo hoặc ngừng một voucher.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02).

**Luồng chính**

1. Nhân viên chọn "Tạo voucher".
2. Nhân viên nhập mã voucher, phần trăm giảm, giá trị đơn tối thiểu, tổng lượt dùng (số lượng được áp dụng), ngày bắt đầu và ngày kết thúc. "Thứ tự trên trang chủ" nhận số nguyên dương hoặc để trống để ẩn.
3. Hệ thống kiểm tra dữ liệu hợp lệ và mã chưa tồn tại.
4. Hệ thống hiển thị popup xác nhận tóm tắt voucher: mã, phần trăm giảm, giá trị đơn tối thiểu, tổng lượt dùng, thời gian hiệu lực và thứ tự trên trang chủ nếu có. Điều kiện áp dụng được cố định sau khi tạo.
5. Nhân viên bấm "Xác nhận".
6. Hệ thống lưu voucher loại CODE với số lượt đã dùng = 0. Sau khi commit, gửi `DEL catalog:home_vouchers`.
7. Khách nhập mã voucher khi đặt hàng; voucher được xét trong UC-31 khi tạm tính ≥ giá trị đơn tối thiểu và còn lượt.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tạo voucher hợp lệ
- AC-2: Popup xác nhận trước khi lưu
- AC-3: Hủy tại popup xác nhận
- AC-4 [GD]: Trùng mã không phân biệt hoa thường
- AC-5: Dữ liệu không hợp lệ
- AC-6: Điều kiện của voucher đã tạo được cố định
- AC-7: Ngừng voucher
- AC-8: Một khách dùng nhiều lần
- AC-9: Lọc theo khoảng thời gian
- AC-10: Trạng thái hiển thị
- AC-11: Hết hiệu lực đúng mốc hết ngày kết thúc
- AC-12: Đặt và gỡ thứ tự voucher trên trang chủ

**Nguồn đặc tả:** `specs/use-cases/promotion/UC-30-manage-vouchers.md`.


## A.31 UC-31: Tính mức giảm cho đơn hàng
**Phân loại:** module `promotion`; BR-004; trạng thái tài liệu: `draft`.

**Tác nhân:** Hệ thống (tính mức giảm) Khách hàng (nhập mã voucher ở bước đặt hàng)

**Điểm khởi phát:** Khách hàng mở bước đặt hàng, nhập hoặc bỏ mã voucher, hoặc xác nhận đặt hàng (UC-19 và UC-20 ở giai đoạn 2).

**Điều kiện trước:** Khách hàng đã đăng nhập và giỏ hàng có ít nhất một sản phẩm.

**Luồng chính**

1. Hệ thống tính giá từng dòng: nếu sản phẩm thuộc khuyến mãi theo sản phẩm đang hiệu lực (UC-28) thì dùng giá sau giảm = giá bán theo size × (100% − phần trăm giảm), làm tròn `ROUND_HALF_UP`; ngược lại dùng giá bán theo size. Khuyến mãi theo sản phẩm được ghi theo từng dòng đơn.
2. Hệ thống tính tạm tính = tổng (giá dòng × số lượng).
3. Hệ thống tìm các khuyến mãi theo hóa đơn (UC-29) đang hiệu lực, còn lượt, và tạm tính ≥ giá trị đơn tối thiểu; mức giảm = tạm tính × phần trăm giảm, làm tròn `ROUND_HALF_UP`; lấy mức giảm lớn nhất `[GD]`.
4. Nếu khách đã nhập mã voucher, hệ thống kiểm tra voucher (UC-30): tồn tại, đang hiệu lực, còn lượt, tạm tính ≥ giá trị đơn tối thiểu; mức giảm = tạm tính × phần trăm giảm, làm tròn `ROUND_HALF_UP`.
5. Hệ thống chọn **một** trong hai: khuyến mãi theo hóa đơn hoặc voucher, cái nào giảm nhiều hơn cho khách. Mỗi đơn áp tối đa một khuyến mãi loại này.
6. Hệ thống hiển thị: tạm tính (đã gồm khuyến mãi theo sản phẩm), mức giảm được chọn và nguồn của nó, phí vận chuyển cố định, tổng thanh toán.
7. Khi khách xác nhận đặt hàng, hệ thống tính lại toàn bộ bước 1–5; khuyến mãi được chọn (khuyến mãi theo hóa đơn hoặc voucher) tăng số lượng đã dùng thêm 1, trong cùng transaction với việc tạo đơn.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Khuyến mãi theo sản phẩm được tính vào tạm tính
- AC-2: Chọn voucher khi voucher giảm nhiều hơn
- AC-3: Chọn khuyến mãi theo hóa đơn khi có lợi hơn
- AC-4: Hai mức giảm bằng nhau
- AC-5: Khuyến mãi theo sản phẩm cộng với mức giảm được chọn
- AC-6: Voucher hết lượt
- AC-7: Voucher không hợp lệ hoặc hết hạn
- AC-8: Chưa đạt giá trị đơn tối thiểu của voucher
- AC-9: Trừ lượt khi đặt hàng
- AC-10: Hết lượt ngay lúc xác nhận
- AC-11: Hoàn lượt khi đơn bị hủy
- AC-12: Khuyến mãi theo hóa đơn hết lượt không được xét

**Nguồn đặc tả:** `specs/use-cases/promotion/UC-31-calculate-order-discount.md`.


## A.32 UC-32: Quản lý nhà cung cấp
**Phân loại:** module `inventory`; BR-005; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở màn hình quản lý nhà cung cấp để xem, thêm, sửa, xóa hoặc ngừng hợp tác với một nhà cung cấp.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02).

**Luồng chính**

1. Nhân viên xem danh sách nhà cung cấp có phân trang và tìm theo tên chứa từ khóa; khi tìm kiếm, bỏ khoảng trắng đầu/cuối của tên và từ khóa, không phân biệt hoa/thường nhưng phân biệt dấu tiếng Việt.
2. Nhân viên chọn "Thêm nhà cung cấp".
3. Nhân viên nhập tên, số điện thoại, email, địa chỉ.
4. Nhân viên chọn "Lưu".
5. Hệ thống kiểm tra dữ liệu hợp lệ theo E1; tên bắt buộc và không trùng với nhà cung cấp khác, kể cả nhà cung cấp "Ngừng hợp tác". Khi so sánh tên, bỏ khoảng trắng đầu/cuối, không phân biệt hoa/thường nhưng phân biệt dấu tiếng Việt. Nếu trùng tên, xử lý theo E2.
6. Hệ thống lưu nhà cung cấp ở trạng thái "Đang hợp tác".
7. Hệ thống hiển thị danh sách có nhà cung cấp vừa thêm.
**Nhánh thay thế tiêu biểu**

- Nhân viên nhập từ khóa tên nhà cung cấp và chọn "Tìm kiếm".
- Hệ thống hiển thị các nhà cung cấp có tên chứa từ khóa theo quy tắc ở bước 1; nếu không có tên phù hợp thì danh sách kết quả trống.
- Nếu kết quả có nhiều trang, Nhân viên chuyển trang theo flow 1b.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Thêm nhà cung cấp hợp lệ
- AC-2: Thiếu hoặc sai dữ liệu
- AC-3: Trùng tên
- AC-4: Ngừng hợp tác
- AC-5: Không xóa được nhà cung cấp đã có phiếu nhập
- AC-6: Sửa nhà cung cấp hợp lệ
- AC-7: Sửa không báo trùng với chính nhà cung cấp
- AC-8: Xóa nhà cung cấp chưa có phiếu nhập
- AC-9: Phân biệt dấu tiếng Việt khi kiểm tra trùng tên
- AC-10: Phân trang danh sách và kết quả tìm kiếm
- AC-11: Tìm tên chứa từ khóa theo quy tắc đã chốt
- AC-12: Tìm kiếm không có kết quả

**Nguồn đặc tả:** `specs/use-cases/inventory/UC-32-manage-suppliers.md`.


## A.33 UC-33: Lập phiếu nhập
**Phân loại:** module `inventory`; BR-005; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên chọn "Lập phiếu nhập" khi cửa hàng nhập hàng từ nhà cung cấp, hoặc mở danh sách phiếu nhập để tra cứu, sửa hay hủy phiếu nháp.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02). Khi lập phiếu hoặc lưu sửa: nhà cung cấp được lưu trên phiếu phải "Đang hợp tác" (UC-32), các biến thể cần nhập đã tồn tại (UC-15). Tra cứu hoặc hủy phiếu cũ không yêu cầu còn nhà cung cấp "Đang hợp tác". Khi sửa/hủy, trạng thái `DRAFT` được kiểm tra lại sau khi lấy khóa dòng phiếu theo luồng 4a/4b.

**Luồng chính**

1. Nhân viên chọn nhà cung cấp.
2. Nhân viên thêm các dòng: chọn biến thể (sản phẩm × size), nhập số lượng và đơn giá nhập thực tế.
3. Hệ thống tính thành tiền từng dòng = số lượng × đơn giá nhập thực tế, và tổng tiền phiếu = tổng thành tiền các dòng.
4. Nhân viên lưu phiếu.
5. Hệ thống lưu phiếu ở trạng thái "Nháp", kèm nhà cung cấp, Nhân viên lập phiếu, ngày tạo và tổng tiền. Tồn kho và giá vốn chưa thay đổi.
**Nhánh thay thế tiêu biểu**

- Khi Nhân viên lưu sửa, hệ thống mở database transaction, khóa dòng phiếu trong `inventory.goods_receipt` bằng `SELECT ... FOR UPDATE`.
- Sau khi lấy được khóa, hệ thống kiểm tra lại trạng thái `DRAFT`; nếu không còn `DRAFT`, xử lý E5. Không dùng trạng thái đã đọc trước khi lấy khóa để cho phép sửa.
- Hệ thống kiểm tra dữ liệu và trạng thái nhà cung cấp tại thời điểm lưu sửa theo E1–E4. Nhà cung cấp của phiếu phải đang hợp tác; nếu đã ngừng hợp tác thì từ chối lưu sửa với nhà cung cấp đó, kể cả khi giữ nguyên nhà cung cấp của phiếu nháp cũ.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Lập phiếu nhập hợp lệ
- AC-2: Phiếu không có dòng
- AC-3: Số lượng hoặc giá nhập không hợp lệ
- AC-4: Trùng biến thể
- AC-5: Không sửa phiếu đã xác nhận
- AC-6: Chỉ chọn nhà cung cấp đang hợp tác
- AC-7: Nhà cung cấp ngừng hợp tác trước khi lưu sửa
- AC-8: Sửa hoặc hủy đồng thời với xác nhận
- AC-9: Lỗi lưu sửa rollback toàn bộ phiếu và chi tiết
- AC-10: Sửa phiếu nháp thành công và tính lại tổng tiền
- AC-11: Hủy phiếu nháp thành công khi không còn nhà cung cấp đang hợp tác
- AC-12: Không sửa hoặc hủy phiếu không còn nháp
- AC-13: Lỗi hủy phiếu rollback trạng thái
- AC-14: Tra cứu phiếu cũ khi không còn nhà cung cấp đang hợp tác

**Nguồn đặc tả:** `specs/use-cases/inventory/UC-33-create-goods-receipt.md`.


## A.34 UC-34: Xác nhận phiếu nhập
**Phân loại:** module `inventory`; BR-005; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Hàng đã về kho; Nhân viên chọn "Xác nhận" trên một phiếu nhập ở trạng thái "Nháp".

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02). Phiếu nhập ở trạng thái "Nháp" và có ít nhất một dòng hợp lệ (UC-33).

**Luồng chính**

1. Nhân viên mở phiếu nhập và chọn "Xác nhận".
2. Hệ thống mở một transaction:
3. Khóa dòng phiếu trong `inventory.goods_receipt` bằng `SELECT ... FOR UPDATE`, rồi kiểm tra lại trạng thái `DRAFT` sau khi lấy được khóa. Nếu không còn `DRAFT`, xử lý E1.
4. Đọc lại các dòng chi tiết đã lưu của phiếu sau khi khóa phiếu. Mọi thao tác sửa chi tiết hoặc hủy phiếu ở UC-33 phải khóa cùng dòng phiếu và kiểm tra lại `DRAFT` trước khi ghi.
5. Gọi Service công khai Catalog trong cùng session/transaction khóa toàn bộ sản phẩm cha theo `product_key ASC`, rồi khóa biến thể theo `variant_key ASC`. Giữ khóa đến commit/rollback, không gọi trực tiếp Repository/bảng Catalog từ inventory và không lấy thêm khóa taxonomy sau khóa sản phẩm. Sau chờ phải đọc lại dữ liệu hiện hành.
6. Khóa dòng biến thể ở bước 2.3 (`catalog.variant` `FOR UPDATE` theo `variant_key ASC`) đồng thời là khóa tồn kho và giá vốn của biến thể (`variant_quantity`, `variant_cost_price`); không còn khóa dòng tồn kho riêng. Giữ các khóa đến khi transaction kết thúc. Các phiếu khác nhau cùng nhập một biến thể phải chờ khóa dòng biến thể đó; sau khi lấy khóa, bước 3 dùng tồn và giá vốn đã được transaction trước commit.
7. Với mỗi dòng (biến thể, số lượng nhập, đơn giá nhập thực tế), hệ thống:

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Tính giá vốn bình quân gia quyền
- AC-2: Tồn hiện tại bằng 0
- AC-3: Làm tròn ROUND_HALF_UP
- AC-4: Phiếu nhiều dòng
- AC-5: Không xác nhận lại phiếu đã xác nhận
- AC-6: Lỗi database rollback toàn bộ việc xác nhận
- AC-7: Xác nhận phiếu cũ khi nhà cung cấp đã ngừng hợp tác
- AC-8: Hai yêu cầu cùng xác nhận một phiếu nháp
- AC-9: Không xác nhận phiếu đã hủy
- AC-10: Giá nhập bằng 0 khi còn tồn kho
- AC-11: Giá nhập bằng 0 khi tồn kho bằng 0
- AC-12: Xóa cache sau khi xác nhận thành công
- AC-13: Xác nhận đồng thời với sửa hoặc hủy phiếu
- AC-14: Lỗi cache sau commit vẫn xác nhận thành công
- AC-15: Hai phiếu khác nhau cùng nhập một biến thể đồng thời
- AC-16: Xác nhận nhập và sửa Catalog tuân thủ cùng khóa sản phẩm
- AC-17: Hai phiếu nhập nhiều sản phẩm không đảo thứ tự khóa
- AC-18: Xác nhận nhập và lưu giá bán độc lập

**Nguồn đặc tả:** `specs/use-cases/inventory/UC-34-confirm-goods-receipt.md`.


## A.35 UC-35: Tự cộng lại tồn kho khi giao không thành công
**Phân loại:** module `inventory`; BR-005; trạng thái tài liệu: `draft`.

**Tác nhân:** Hệ thống

**Điểm khởi phát:** Trang giả lập vận chuyển gửi yêu cầu cập nhật đơn sang "Giao không thành công" (nhánh 3c của UC-36).

**Điều kiện trước:** Đơn tồn tại, đang ở trạng thái "Đang giao" (`SHIPPING`); tồn kho đã được trừ khi đặt hàng. Các dòng hàng của đơn xác định biến thể và số lượng cần cộng lại từ `ordering.order_detail`.

**Luồng chính**

1. Service shipping nhận yêu cầu từ UC-36 và gọi service công khai của ordering để chuyển đơn sang "Giao không thành công".
2. Service ordering mở transaction, khóa đơn và kiểm tra lại trạng thái hiện tại là `SHIPPING`. Nếu có yêu cầu đồng thời, chỉ yêu cầu còn thỏa điều kiện này được tiếp tục.
3. Service ordering đọc các dòng hàng đã lưu của đơn và gọi service công khai của inventory, truyền cùng database session và danh sách biến thể, số lượng; không lấy số lượng cộng tồn từ request của Trang giả lập.
4. Service inventory gọi service công khai (facade) của catalog với cùng database session để cộng `order_detail_quantity` vào `catalog.variant.variant_quantity` của từng biến thể bằng phép cập nhật tăng tại Database, tránh ghi đè thay đổi tồn kho đồng thời. Giữ nguyên `variant_cost_price` hiện tại; không lấy giá vốn lúc bán để ghi lại giá vốn tồn kho.
5. Trong cùng transaction, service ordering chuyển đơn từ `SHIPPING` sang `DELIVERY_FAILED` và thêm đúng một dòng vào `ordering.order_status_history`: trạng thái cũ `SHIPPING`, trạng thái mới `DELIVERY_FAILED`, nguồn `SHIPPING_SIMULATOR`, người thay đổi `NULL`, thời điểm UTC.
6. Hệ thống commit transaction sau khi tất cả dòng hàng, trạng thái đơn và lịch sử được cập nhật thành công. Chỉ coi commit thành công khi đã nhận xác nhận từ Database; nếu mất kết nối và chưa xác định được kết quả, áp dụng E6.
7. Sau khi xác nhận commit thành công, nếu có biến thể chuyển tồn từ 0 lên dương, hệ thống gọi `catalog.facade.invalidate_product_list()` để `DEL catalog:products`. Nếu Redis lỗi, áp dụng E5.

**Ngoại lệ cần xử lý**

- Đơn ở `DELIVERY_FAILED`: xác nhận nghiệp vụ đã lưu, không cộng tồn hoặc thêm lịch sử. Sau khi kết thúc transaction kiểm tra, tiếp tục bước 7 dựa vào thay đổi tồn của lần ghi đã được xác nhận rồi trả kết quả cho UC-36.
- Đơn vẫn ở `SHIPPING` sau khi transaction cũ đã kết thúc: xác nhận lần cập nhật chưa được lưu; thông báo chưa cập nhật và cho phép gửi lại từ bước 2 với kiểm tra / khóa trạng thái như bình thường.
- Đơn ở trạng thái khác: áp dụng E1; đơn không tồn tại thì áp dụng E3.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Cộng lại tồn kho khi giao không thành công
- AC-2: Không cộng hai lần
- AC-3: Đơn nhiều dòng
- AC-4: Lỗi giữa chừng rollback toàn bộ
- AC-5: Hai yêu cầu đồng thời chỉ cộng tồn một lần
- AC-6: Hàng ngừng bán vẫn được cộng tồn
- AC-7: Gửi lại sau rollback có thể thành công
- AC-8: Từ chối trạng thái không hợp lệ
- AC-9: Không tìm thấy đơn
- AC-10: (bỏ: trường hợp không xảy ra do khóa ngoại `RESTRICT`, dev chốt 06/12/2026)
- AC-11: Xóa cache sau khi cộng tồn từ 0 lên dương
- AC-12: Không ghi đè tồn kho khi hai đơn cùng hoàn một biến thể
- AC-13: Lỗi ghi lịch sử không để lại tồn kho đã cộng
- AC-14: Lỗi cache sau commit không làm thất bại nghiệp vụ
- AC-15: Mất kết nối lúc commit nhưng Database đã lưu thành công
- AC-16: Mất kết nối lúc commit và transaction không được lưu
- AC-17: Chưa thể kiểm tra kết quả commit
- AC-18: Mất phản hồi rồi gửi lại không cộng tồn hai lần

**Nguồn đặc tả:** `specs/use-cases/inventory/UC-35-restock-failed-delivery.md`.


## A.36 UC-36: Cập nhật trạng thái giao hàng (trang giả lập)
**Phân loại:** module `shipping`; BR-006; trạng thái tài liệu: `draft`.

**Tác nhân:** Người demo thao tác trên website giả lập vận chuyển riêng, không cần đăng nhập

**Điểm khởi phát:** Người demo mở website giả lập vận chuyển riêng để xem các đơn đang giao và cập nhật trạng thái giao hàng.

**Điều kiện trước:** Đơn đã được Nhân viên bàn giao cho vận chuyển (UC-40). Các thao tác cập nhật áp dụng cho đơn "Chờ lấy hàng" hoặc "Đang giao".

**Luồng chính**

1. Người demo mở trang giả lập vận chuyển; trang không yêu cầu đăng nhập.
2. Trang hiển thị mã đơn và trạng thái của các đơn "Chờ lấy hàng", "Đang giao" và "Giao hàng thất bại". Có thể lọc theo mã đơn và trạng thái. Chọn "Tất cả đơn đang giao nhận" và để trống mã đơn sẽ hiển thị toàn bộ danh sách vận chuyển. Không hiển thị thông tin cá nhân hoặc số tiền của khách trên website giả lập công khai. Nút theo trạng thái:
3. Đơn "Chờ lấy hàng": nút "Đã nhận hàng" (đơn vị vận chuyển đã lấy được hàng từ cửa hàng).
4. Đơn "Đang giao": nút "Đã giao" và "Giao không thành công".
5. Đơn "Giao hàng thất bại": chỉ hiển thị trạng thái.
6. Người demo bấm một nút cho một đơn.
7. Hệ thống kiểm tra đơn vẫn ở trạng thái tương ứng với nút, cập nhật đơn trên website sang trạng thái mới và lưu lịch sử trạng thái đơn.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Trang không cần đăng nhập
- AC-2: Chỉ hiển thị đơn đã bàn giao, nút theo trạng thái
- AC-3: Đã nhận hàng
- AC-4: Đã giao
- AC-5: Giao không thành công
- AC-6: Bấm lại cho đơn đã cập nhật
- AC-7: Không giao khi chưa nhận hàng
- AC-8: Đơn đã bị Nhân viên hủy
- AC-9: Lọc đơn giao thất bại và xem toàn bộ danh sách

**Nguồn đặc tả:** `specs/use-cases/shipping/UC-36-update-shipment-status.md`.


## A.37 UC-37: Xem dashboard
**Phân loại:** module `reporting`; BR-007; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở trang dashboard trong khu vực quản trị.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02).

**Luồng chính**

1. Nhân viên mở dashboard; kỳ báo cáo mặc định là tháng hiện tại.
2. Nhân viên có thể nhập khoảng thời gian (từ ngày – đến ngày) hoặc chọn nhanh **Hôm nay**, **Hôm qua**, **7 ngày trước** [GD], **Tháng trước** hay **Quý trước** theo lịch Việt Nam.
3. Hệ thống tính và hiển thị các chỉ số trong kỳ:
4. Ngày giao thành công dùng để xác định kỳ báo cáo và thời gian hiển thị đều theo múi giờ `Asia/Ho_Chi_Minh`.
5. Tổng quan hiển thị biểu đồ đơn theo trạng thái. Các tab **Sản phẩm bán chạy**, **Tồn kho thấp** và **Tiền nhập hàng** hiển thị bảng chi tiết. Tab **Tồn kho thấp** mở trực tiếp bảng tồn tại thời điểm xem.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Doanh thu và lợi nhuận gộp
- AC-2: Số đơn theo trạng thái
- AC-3: Sản phẩm bán chạy
- AC-4: Tồn kho thấp
- AC-5: Tiền nhập hàng theo nhà cung cấp
- AC-6: Kỳ không có dữ liệu
- AC-7: Khoảng thời gian không hợp lệ
- AC-8: Vai trò không được phép
- AC-9: Ghi nhận theo ngày giao thành công
- AC-10: Xác nhận muộn làm tăng tiền nhập của kỳ tạo phiếu
- AC-11: Chọn nhanh kỳ báo cáo
- AC-12: Thống kê doanh thu ròng theo sản phẩm
- AC-13: So sánh lợi nhuận âm, dương và bằng 0
- AC-14: Kiểm tra giới hạn năm thống kê
- AC-15: Top 5 sản phẩm theo từng quý
- AC-16: Xuất Excel bảng Thống kê
- AC-17: Tooltip số tiền chính xác

**Nguồn đặc tả:** `specs/use-cases/reporting/UC-37-view-dashboard.md`.


## A.38 UC-38: Quản lý danh sách yêu thích
**Phân loại:** module `shopping`; BR-002; trạng thái tài liệu: `draft`.

**Tác nhân:** Khách hàng

**Điểm khởi phát:** Khách hàng bấm nút thả tim trên thẻ sản phẩm hoặc trang chi tiết sản phẩm, hoặc mở trang "Danh sách yêu thích".

**Điều kiện trước:** Khách hàng đang đăng nhập (UC-02).

**Luồng chính**

1. Khách hàng bấm nút thả tim trên một sản phẩm chưa có trong danh sách yêu thích (trên thẻ sản phẩm `[GD]` hoặc trang chi tiết UC-12).
2. Hệ thống lưu sản phẩm với thời điểm thêm `wishlist_item_added_at` do DB cấp và hiển thị nút tim ở trạng thái đã chọn.
3. Khách hàng mở trang "Danh sách yêu thích".
4. Hệ thống hiển thị các sản phẩm trong danh sách, mới thêm nhất trước, 12 sản phẩm mỗi trang: ảnh, tên, giá bán thấp nhất theo size, giá sau khuyến mãi theo sản phẩm (nếu có).
5. Khách hàng bấm một sản phẩm để xem chi tiết (UC-12).

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Thả tim sản phẩm
- AC-2: Bỏ tim sản phẩm
- AC-3: Xem danh sách yêu thích
- AC-4: Không trùng sản phẩm
- AC-5: Khách vãng lai bấm tim
- AC-6: Danh sách rỗng
- AC-7: Sản phẩm ngừng bán trong danh sách
- AC-8: Danh sách riêng theo tài khoản
- AC-9: Bảo toàn sản phẩm đã thích trước khi đăng nhập trở lại
- AC-10: Số trên biểu tượng yêu thích đúng ở mọi trang
- AC-11: Sản phẩm hết hàng trong danh sách

**Nguồn đặc tả:** `specs/use-cases/shopping/UC-38-manage-wishlist.md`.


## A.39 UC-39: Xem tồn kho
**Phân loại:** module `inventory`; BR-005; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên mở màn hình tồn kho trong khu vực quản trị.

**Điều kiện trước:** Nhân viên đã đăng nhập (UC-02).

**Luồng chính**

1. Nhân viên mở màn hình tồn kho.
2. Hệ thống kiểm tra phiên đăng nhập còn hiệu lực và vai trò Nhân viên ở mỗi request xem danh sách, kể cả tìm kiếm, lọc và chuyển trang.
3. Hệ thống đọc từ Database tồn kho hiện tại theo biến thể (`catalog.variant.variant_quantity`) cùng tên sản phẩm, size và các danh mục của sản phẩm (0..N) qua service công khai (facade) của catalog. Danh sách bao gồm cả biến thể thuộc sản phẩm ngừng bán và biến thể tồn 0.
4. Hệ thống sắp xếp theo lựa chọn: tên sản phẩm A–Z (mặc định), Z–A, số lượng tồn cao–thấp hoặc thấp–cao. Khi trùng tên thì theo SKU (`catalog.variant.variant_id`) tăng dần; khi trùng số lượng thì theo tên sản phẩm rồi SKU tăng dần. Sắp xếp trước khi phân trang 20 biến thể/trang.
5. Hệ thống hiển thị trang đầu với tên sản phẩm, size, số lượng tồn; đánh dấu các biến thể tồn ≤ 5 (bao gồm tồn 0), không hiển thị giá vốn và không có thao tác sửa tay tồn kho. Response trả `Cache-Control: no-store`.

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Xem danh sách tồn kho
- AC-2: Tìm theo tên sản phẩm
- AC-3: Lọc theo danh mục
- AC-4: Đánh dấu tồn kho thấp
- AC-5: Không tìm thấy
- AC-6: Vai trò không được phép
- AC-7: Tồn kho cập nhật sau khi xác nhận phiếu nhập
- AC-8: Phân trang và sắp xếp
- AC-9: Kết hợp tìm kiếm và lọc danh mục
- AC-10: Không hiển thị giá vốn
- AC-11: Hiển thị hàng ngừng bán
- AC-12: Tìm nguyên từ, không phân biệt dấu
- AC-13: Phân trang khi tên sản phẩm trùng nhau
- AC-14: Giữ điều kiện tìm kiếm và lọc khi chuyển trang
- AC-15: Không cho sửa tay tồn kho
- AC-16: Hiển thị tồn mới sau đặt hàng
- AC-17: Hiển thị tồn mới sau hủy đơn
- AC-18: Hiển thị tồn mới sau giao không thành công
- AC-19: Chưa đăng nhập hoặc phiên hết hạn
- AC-20: Không cache danh sách tồn kho
- AC-21: Tìm theo mã sản phẩm
- AC-22: Chọn thứ tự sắp xếp tồn kho
- AC-23: Kết hợp tìm kiếm, danh mục, sắp xếp và phân trang
- AC-24: Chỉ xem tồn kho thấp

**Nguồn đặc tả:** `specs/use-cases/inventory/UC-39-view-stock.md`.


## A.40 UC-40: Bàn giao đơn cho vận chuyển
**Phân loại:** module `shipping`; BR-006; trạng thái tài liệu: `draft`.

**Tác nhân:** Nhân viên

**Điểm khởi phát:** Nhân viên chọn một đơn "Đã xác nhận" trong trang quản lý đơn hàng và bấm "Bàn giao vận chuyển".

**Điều kiện trước:** Nhân viên đã đăng nhập. Đơn ở trạng thái "Đã xác nhận" (UC-23).

**Luồng chính**

1. Nhân viên mở trang quản lý đơn hàng và lọc các đơn "Đã xác nhận".
2. Nhân viên chọn một đơn và bấm "Bàn giao vận chuyển".
3. Hệ thống kiểm tra đơn vẫn ở "Đã xác nhận".
4. Hệ thống chuyển đơn sang "Chờ lấy hàng" và lưu lịch sử trạng thái đơn.
5. Đơn xuất hiện trên Trang giả lập vận chuyển (UC-36) với nút "Đã nhận hàng"; khách thấy trạng thái "Chờ lấy hàng" khi theo dõi đơn (UC-21).
6. Khi đơn vị vận chuyển bấm "Đã nhận hàng" trên trang giả lập, đơn chuyển sang "Đang giao" (UC-36).

**Tiêu chí chấp nhận trong đặc tả**

- AC-1: Bàn giao đơn thành công
- AC-2: Đơn chưa xác nhận
- AC-3: Đơn đã bàn giao
- AC-4: Khách thấy trạng thái mới

**Nguồn đặc tả:** `specs/use-cases/shipping/UC-40-hand-over-to-shipping.md`.

