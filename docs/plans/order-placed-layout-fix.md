# Plan — Sửa bố cục trang "Đặt hàng thành công" và footer storefront (lượt H)

Ngày 04/12/2026. Trạng thái: **dev đã duyệt theo đề xuất (04/12/2026)**: GD-1 áp cho mọi trang storefront, GD-2 sửa chung `.co-empty`.

## Dev báo (ảnh chụp `/api/v1/ordering/orders/G9M5DBCM/placed`)

1. Footer không nằm ở đáy màn hình: trang ngắn thì phía dưới footer còn một khoảng trắng lớn.
2. Chữ trong thẻ "Đặt hàng thành công" dính vào nhau: các dòng sát nhau, hai nút sát dòng tổng tiền, dấu tích rất nhỏ.

## Nguyên nhân

### Footer
- `base.html` bọc mọi nội dung trong `<main>`. `storefront.html` đặt header, `#main-content` và footer lần lượt trong đó.
- `storefront.css` không đặt chiều cao tối thiểu cho khung trang (`body`, `main`, `#main-content`). Nội dung ngắn hơn màn hình thì footer dừng ngay sau nội dung, phần còn lại của màn hình là nền trắng của `body`.
- Lỗi này có ở **mọi trang storefront nội dung ngắn**, ví dụ giỏ trống ở checkout, "Chưa có đơn hàng", trang 404, chứ không riêng trang thành công.

### Chữ dính nhau
- `storefront.css` dòng 27 đặt `h1, h2, h3, p { margin: 0; }`.
- `.co-empty` (`ordering-shop.css` dòng 365) chỉ có `padding` và `text-align: center`, không có khoảng cách giữa các phần tử con. Vì vậy tiêu đề, 3 dòng thông tin và 2 nút xếp sát nhau. Hai nút chỉ cách nhau một khoảng trắng của HTML.
- Icon dùng `.co-card__ico .order-ico` cỡ `1.1rem`, vốn dùng cho icon cạnh tiêu đề thẻ, nên trông rất nhỏ khi đứng một mình giữa thẻ.
- Tiêu đề `h1` không có style riêng, nên to và đậm theo mặc định trình duyệt, không giống tiêu đề khu đơn hàng (`.co-head h1`).
- `.co-empty` cũng được dùng ở 2 chỗ khác ("Giỏ hàng trống." trong `checkout.html` dòng 36, "Chưa có đơn hàng." trong `orders.html` dòng 145). Hai chỗ đó cũng có chữ dính nút, chỉ ít lộ hơn vì có 1 dòng.

## Thiết kế

### 1. Footer luôn ở đáy (`app/static/css/storefront.css`)

`storefront.css` chỉ được nạp ở trang storefront, nên không ảnh hưởng portal nhân viên/admin.

```css
body > main {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
}

#main-content { flex: 1 0 auto; }
```

- Ngăn giỏ và ngăn yêu thích dùng `position: fixed` nên không bị ảnh hưởng khi `main` thành flex.
- Header đang là `position: relative`, không đổi.
- [GD-1] Áp cho mọi trang storefront (đề xuất), không chỉ trang thành công.

### 2. Khoảng cách trong `.co-empty` (`app/static/css/ordering-shop.css`)

```css
.co-empty {
  display: grid;
  justify-items: center;
  gap: .75rem;
  padding: 1.25rem .5rem;
  text-align: center;
}
```

Giỏ trống và "Chưa có đơn hàng" cũng được giãn dòng theo. [GD-2] Đề xuất sửa chung lớp này thay vì tạo lớp riêng.

### 3. Thẻ trang thành công (`order_placed.html` + `ordering-shop.css`)

Thêm modifier `co-empty--placed` và vài lớp con, dùng biến màu và font sẵn có (`--store-navy`, `--store-display`, `.co-head h1`):

- **Icon:** vòng tròn khoảng 3rem, nền nhạt, dấu tích khoảng 1.5rem, màu `--store-navy`.
- **Tiêu đề:** `font: 800 clamp(1.45rem, 2.6vw, 1.85rem)/1.1 var(--store-display); text-transform: uppercase`, giống tiêu đề trang Thanh toán / Đơn hàng.
- **Thông tin đơn:** gom 3 dòng (mã đơn, phương thức, tổng tiền) thành một khối, mỗi dòng cách nhau khoảng .35rem, màu chữ phụ (`.muted`) cho nhãn và đậm cho giá trị.
- **Hai nút:** đặt trong một hàng `display: flex; flex-wrap: wrap; gap: .75rem; justify-content: center; margin-top: .5rem`. Màn hình hẹp thì xuống dòng. Thứ tự giữ nguyên: "Tiếp tục mua sắm" (ghost) và "Chi tiết đơn hàng" (primary).
- **Thẻ:** độ rộng tối đa khoảng 560px, canh giữa, padding rộng hơn (khoảng 2rem), để không trải hết chiều ngang 1100px.

Nội dung, route và 2 nút không đổi. Chỉ đổi markup bọc và CSS.

## Kiểm tra

- Chụp màn hình trang `/orders/{mã}/placed` ở desktop (1440×900) và mobile (375×812). Footer nằm sát đáy, các dòng có khoảng cách, 2 nút tách nhau.
- Chụp lại trang checkout khi giỏ trống, trang "Đơn hàng của tôi" khi chưa có đơn, trang chủ và trang sản phẩm. Không có vỡ bố cục, footer vẫn ở đáy.
- Không có test AC mới (không đổi hành vi). Chạy lại `poetry run pytest -q tests` để chắc không hỏng gì.
- Không cần sequence hay contract mới (không đổi endpoint).

## Thực hiện

Thay đổi nhỏ (2 file CSS, 1 template). Đề xuất Codex làm theo plan như các lượt trước, Claude kiểm bằng ảnh chụp. Hoặc Claude làm trực tiếp nếu dev muốn nhanh hơn.

## Ràng buộc cho Codex

- Không dùng skill superpowers và gitnexus (kể cả MCP gitnexus). Không commit, push hay đổi nhánh.
- Không reset DB/Docker. Không thêm thư viện.
- Dùng lại biến CSS và lớp sẵn có. Không đổi màu hay font của trang khác. Giữ kiểu xuống dòng hiện có của từng file.

## Câu hỏi mở

- Chưa có. GD-1, GD-2 đã chốt theo đề xuất.
